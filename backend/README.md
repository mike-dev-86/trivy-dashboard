# Trivy Dashboard — Backend

以 FastAPI 建立的後端服務，負責接收 SBOM 掃描結果、解析弱點清單與套件組成，
並提供 REST API 供前端查詢與管理。

---

## 技術棧

| 項目      | 選擇                     |
|---------|------------------------|
| 語言      | Python 3.12            |
| 框架      | FastAPI                |
| 資料庫     | PostgreSQL             |
| ORM     | SQLAlchemy 2.0 (async) |
| 認證      | GitLab OAuth2 + JWT    |
| 弱點嚴重程度  | NIST NVD REST API v2.0 |
| Excel 匯出 | openpyxl              |

---

## 專案結構

```
backend/
├── app/
│   ├── api/
│   │   ├── auth.py            # 本地帳號登入、GitLab OAuth2 流程
│   │   ├── projects.py        # 專案管理（建立、成員）
│   │   ├── scans.py           # SBOM 上傳、掃描紀錄、元件、匯出
│   │   ├── vulnerabilities.py # 弱點狀態更新、備註
│   │   └── admin.py           # 帳號管理（admin only）
│   ├── core/
│   │   ├── config.py          # 環境變數設定（pydantic-settings）
│   │   └── security.py        # JWT 簽發驗證、API Key 驗證、bcrypt
│   ├── db/
│   │   └── session.py         # 非同步 SQLAlchemy session
│   ├── models/
│   │   └── models.py          # 資料表定義
│   ├── schemas/
│   │   ├── scan.py            # ScanOut、ComponentOut
│   │   ├── vulnerability.py   # VulnerabilityOut、VulnerabilityGlobalOut
│   │   ├── project.py         # ProjectOut、ProjectCreate
│   │   └── ...
│   ├── services/
│   │   ├── sbom_parser.py     # CycloneDX / SPDX 解析、套件過濾、供應商提取
│   │   ├── nvd.py             # NIST NVD CVE 嚴重程度查詢（含快取與限速）
│   │   └── vuln_inherit.py    # 弱點狀態繼承邏輯
│   └── main.py
├── requirements.txt
└── .env.example
```

---

## 資料模型

| 資料表              | 說明                                        |
|------------------|-------------------------------------------|
| `users`          | 使用者帳號（本地 + GitLab）                        |
| `projects`       | 專案（含 API Key）                             |
| `project_members`| 專案成員關聯                                    |
| `scan_results`   | 掃描紀錄（含 sbom_format、nvd_enriched）          |
| `vulnerabilities`| 弱點（CVE、套件、版本、severity、status）            |
| `sbom_components`| SBOM 套件清單（name、version、supplier、purl、type）|
| `vuln_comments`  | 弱點備註                                      |

---

## 本機開發環境設定

### 前置需求

- Python 3.12
- PostgreSQL 16+

### 安裝步驟

**1. 建立虛擬環境**

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux / macOS
source venv/bin/activate
```

**2. 安裝依賴**

```bash
pip install -r requirements.txt
```

**3. 設定環境變數**

```bash
cp .env.example .env
```

`.env` 主要欄位說明：

```env
JWT_SECRET_KEY=          # python -c "import secrets; print(secrets.token_hex(32))"
DATABASE_URL=postgresql+asyncpg://postgres:yourpassword@localhost:5432/trivy_dashboard
POSTGRES_USER=postgres
POSTGRES_PASSWORD=
POSTGRES_DB=trivy_dashboard
GITLAB_URL=https://gitlab.example.com
GITLAB_CLIENT_ID=
GITLAB_CLIENT_SECRET=
GITLAB_REDIRECT_URI=http://localhost:8000/auth/callback
FRONTEND_URL=http://localhost:5173
ADMIN_DEFAULT_PASSWORD=
```

**4. 啟動服務**

```bash
uvicorn app.main:app --reload
```

- API：`http://localhost:8000`
- Swagger UI：`http://localhost:8000/docs`
- Health check：`http://localhost:8000/health`

---

## API 端點

### 認證

| Method | Path               | 說明                     | 驗證   |
|--------|--------------------|------------------------|------|
| POST   | `/auth/login`      | 本地帳號登入，回傳 JWT          | 無    |
| GET    | `/auth/gitlab`     | 導向 GitLab OAuth2 授權頁面  | 無    |
| GET    | `/auth/callback`   | GitLab 回呼，發 JWT        | 無    |
| GET    | `/auth/me`         | 取得目前登入的使用者資訊           | JWT  |
| POST   | `/auth/change-password` | 修改密碼                | JWT  |

### 專案管理

| Method | Path                          | 說明              | 驗證  |
|--------|-------------------------------|-----------------|-----|
| GET    | `/api/projects`               | 列出有權限的專案        | JWT |
| POST   | `/api/projects`               | 建立專案，回傳 API Key | JWT |
| GET    | `/api/projects/{id}`          | 取得單一專案          | JWT |
| GET    | `/api/projects/{id}/members`  | 列出成員            | JWT |
| POST   | `/api/projects/{id}/members`  | 新增成員            | JWT |
| DELETE | `/api/projects/{id}/members/{user_id}` | 移除成員   | JWT |

### 掃描與 SBOM

| Method | Path                                    | 說明                       | 驗證           |
|--------|-----------------------------------------|--------------------------|--------------|
| POST   | `/api/scans/upload`                     | GitLab CI 上傳 SBOM         | X-Api-Key    |
| POST   | `/api/projects/{id}/scans/upload`       | Web 介面上傳 SBOM            | JWT          |
| GET    | `/api/projects/{id}/scans`             | 歷史掃描列表                   | JWT          |
| GET    | `/api/scans/{id}`                       | 取得掃描詳情                   | JWT          |
| GET    | `/api/scans/{id}/vulnerabilities`       | 掃描的弱點清單                  | JWT          |
| GET    | `/api/scans/{id}/components`            | 掃描的 SBOM 套件清單            | JWT          |
| GET    | `/api/scans/{id}/export/excel`          | 匯出 Excel（弱點 + SBOM 雙工作表）| JWT          |

### 弱點管理

| Method | Path                                   | 說明              | 驗證  |
|--------|----------------------------------------|-----------------|-----|
| GET    | `/api/vulnerabilities`                 | 跨專案全局弱點清單（支援篩選） | JWT |
| PATCH  | `/api/vulnerabilities/{id}`            | 更新弱點狀態          | JWT |
| GET    | `/api/vulnerabilities/{id}/comments`   | 查詢備註            | JWT |
| POST   | `/api/vulnerabilities/{id}/comments`   | 新增備註            | JWT |

---

## SBOM 格式支援

| 格式         | 說明                              |
|------------|---------------------------------|
| CycloneDX  | `bomFormat: "CycloneDX"`，自動偵測   |
| SPDX       | `spdxVersion: "SPDX-X.X"`，自動偵測 |

上傳時可在 form-data 加入 `format=cyclonedx` 或 `format=spdx` 強制指定，
或省略讓後端自動判斷（`format=auto`）。

---

## NVD 嚴重程度補全

上傳完成後，後端觸發 **FastAPI BackgroundTasks**，
對 `severity` 為 `null` 的弱點逐一向 NIST NVD API 查詢 CVSS 等級。

- 查詢優先順序：CVSS v4.0 → v3.1 → v3.0 → v2
- 程序內快取：同一 CVE ID 只查一次
- 速率控制：asyncio.Semaphore + sleep(1.0)（符合免 API Key 的 5 req/30s 限制）
- 補全完成後標記 `scan_results.nvd_enriched = true`，前端停止輪詢

---

## 弱點狀態繼承機制

同一個專案的同一筆弱點（相同 `cve_id` + `package_name`），
若上一次掃描已被標記為 `accepted` 或 `false_positive`，
新一次掃描寫入時會自動繼承該狀態，不需重複人工處理。

`open` 和 `resolved` 不繼承，每次掃描重新判斷。

---

## 弱點狀態

| 狀態               | 說明        |
|------------------|-----------|
| `open`           | 尚未處理（預設）  |
| `accepted`       | 已知風險，刻意接受 |
| `false_positive` | 確認為誤報     |
| `resolved`       | 已修補       |

---

## GitLab CI 串接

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

---

## 資料庫遷移注意事項

本專案使用 `create_all` 自動建表，不使用 Alembic。
從舊版升級時，需手動執行：

```sql
ALTER TABLE scan_results ADD COLUMN IF NOT EXISTS sbom_format VARCHAR(20);
ALTER TABLE scan_results ADD COLUMN IF NOT EXISTS nvd_enriched BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE sbom_components ADD COLUMN IF NOT EXISTS supplier VARCHAR(255);
```
