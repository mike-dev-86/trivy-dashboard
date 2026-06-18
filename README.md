# Trivy Dashboard

容器映像弱點管理平台。
支援 GitLab CI 自動上傳，或透過 Web 介面手動上傳 Trivy 掃描產出的 SBOM（CycloneDX / SPDX），
解析弱點清單與套件組成，並提供跨專案的查閱、處置與追蹤功能。

---

## 技術棧

| 層級     | 技術                          |
|--------|-----------------------------|
| 前端     | Vue 3 + TypeScript + Vite 5 |
| 後端     | Python 3.12 + FastAPI       |
| 資料庫    | PostgreSQL 16               |
| ORM    | SQLAlchemy 2.0 (async)      |
| 認證     | GitLab OAuth2 / 本地帳號 + JWT  |
| 弱點等級   | NIST NVD REST API v2.0      |
| Excel 匯出 | openpyxl                  |
| 容器     | Docker Compose              |

---

## 專案結構

```
trivy-dashboard/
├── backend/               # FastAPI 後端
│   ├── app/
│   │   ├── api/           # 路由：auth、projects、scans、vulnerabilities、admin
│   │   ├── core/          # JWT、bcrypt、設定
│   │   ├── db/            # 資料庫 session
│   │   ├── models/        # SQLAlchemy 資料表
│   │   ├── schemas/       # Pydantic schema
│   │   ├── services/      # SBOM 解析、NVD 查詢、弱點狀態繼承
│   │   └── main.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/              # Vue 3 前端
│   ├── src/
│   │   ├── api/           # Axios 實例與 API 函式
│   │   ├── components/    # 共用元件（AppNavbar）
│   │   ├── router/        # Vue Router + Navigation Guard
│   │   ├── stores/        # Pinia（認證狀態）
│   │   └── views/         # 各頁面元件
│   └── .env
├── docker-compose.yml
└── .env
```

---

## 快速啟動（Docker Compose）

### 前置需求

- Docker Desktop

### 步驟

**1. 複製並填寫環境變數**

```bash
cp backend/.env.example .env
```

至少填入以下欄位：

```env
JWT_SECRET_KEY=          # python -c "import secrets; print(secrets.token_hex(32))"
POSTGRES_PASSWORD=
GITLAB_URL=              # 例如 https://gitlab.example.com
GITLAB_CLIENT_ID=
GITLAB_CLIENT_SECRET=
ADMIN_DEFAULT_PASSWORD=  # 預設管理員密碼（首次登入後強制修改）
```

**2. 啟動所有服務**

```bash
docker compose up --build
```

**3. 開啟瀏覽器**

| 服務         | URL                          |
|------------|------------------------------|
| 前端         | http://localhost:5173        |
| 後端 API     | http://localhost:8000        |
| Swagger UI | http://localhost:8000/docs   |
| Health     | http://localhost:8000/health |

---

## 主要功能

### SBOM 上傳與解析

- 支援 **CycloneDX** 與 **SPDX** JSON 格式，自動偵測或手動指定
- 透過 GitLab CI（`X-Api-Key`）或 Web 介面（JWT）上傳
- 解析弱點清單（CVE、套件、版本、修復版本）
- 解析套件組成（SBOM 清單，含套件名稱、版本、供應商、PURL、類型）
- 自動過濾非套件項目（requirements.txt、go.mod 等檔案名稱）

### NVD 嚴重程度補全

上傳後自動在背景向 [NIST NVD](https://nvd.nist.gov/) 查詢 SBOM 中缺少 CVSS 等級的 CVE，
查詢完成後前端自動更新顯示。支援 CVSS v4.0 / v3.1 / v3.0 / v2，以最新版本為主。

### 弱點管理

- 弱點清單支援嚴重程度分類（CRITICAL / HIGH / MEDIUM / LOW）
- 每筆弱點可手動標記狀態：`open` / `accepted` / `false_positive` / `resolved`
- 同一專案的同一弱點（CVE + 套件），`accepted` / `false_positive` 狀態會自動繼承至下次掃描
- 支援跨所有專案的全局弱點清單，依嚴重程度 / 狀態篩選
- 支援匯出 Excel（弱點清單 + SBOM 套件清單雙工作表）

---

## 帳號與權限

### 預設管理員

首次啟動時若資料庫中無管理員，系統自動建立：

| 帳號    | 密碼                                   |
|-------|--------------------------------------|
| admin | `.env` 中 `ADMIN_DEFAULT_PASSWORD` 的值 |

首次登入後強制進入修改密碼頁面。

### 角色

| 角色     | 說明              |
|--------|-----------------|
| admin  | 可管理所有帳號、存取所有專案  |
| member | 只能查看自己建立或被加入的專案 |

### 登入方式

| 方式            | 說明                              |
|---------------|---------------------------------|
| 本地帳號          | 管理員透過後台建立帳號，使用帳號密碼登入            |
| GitLab OAuth2 | 使用 GitLab 帳號授權登入，自動建立 member 帳號 |

---

## 專案權限

- 建立專案的使用者自動成為該專案的 **owner**
- Owner 可新增 / 移除其他成員
- 成員可查閱該專案的掃描結果、弱點清單與 SBOM 套件清單
- 非成員無法看到該專案

---

## GitLab CI 串接

在各專案的 `.gitlab-ci.yml` 加入以下 stage：

```yaml
trivy-scan:
  stage: security
  image:
    name: aquasec/trivy:latest
    entrypoint: [""]
  script:
    - trivy image $CI_REGISTRY_IMAGE:$CI_COMMIT_SHA
        --format cyclonedx
        --output sbom.json
    - curl -X POST https://your-dashboard/api/scans/upload
        -H "X-Api-Key: $DASHBOARD_API_KEY"
        -F "commit=$CI_COMMIT_SHA"
        -F "branch=$CI_COMMIT_REF_NAME"
        -F "bom=@sbom.json"
  only:
    - main
    - develop
```

若使用 SPDX 格式，將 `--format cyclonedx` 改為 `--format spdx-json`，上傳時加 `-F "format=spdx"`（或讓後端自動偵測）。

`DASHBOARD_API_KEY` 從 Dashboard 新增專案後取得，存入 GitLab CI Variables（標記為 masked）。

---

## 弱點狀態

| 狀態               | 說明        |
|------------------|-----------|
| `open`           | 尚未處理（預設）  |
| `accepted`       | 已知風險，刻意接受 |
| `false_positive` | 確認為誤報     |
| `resolved`       | 已修補       |

---

## 資料庫遷移注意事項

本專案使用 `create_all` 自動建表，**不使用 Alembic**。
若從舊版本升級，現有資料庫需手動執行以下 SQL：

```sql
ALTER TABLE scan_results ADD COLUMN IF NOT EXISTS sbom_format VARCHAR(20);
ALTER TABLE scan_results ADD COLUMN IF NOT EXISTS nvd_enriched BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE sbom_components ADD COLUMN IF NOT EXISTS supplier VARCHAR(255);
```

---

## 本機開發

各子專案有獨立的開發說明：

- 後端：[backend/README.md](./backend/README.md)
- 前端：[frontend/README.md](./frontend/README.md)

---

## 重置資料庫

```bash
docker compose down -v   # 停止服務並刪除資料 volume
docker compose up --build
```
