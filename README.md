# Trivy Dashboard

以 GitLab CI 為基礎的容器映像弱點管理平台。
自動接收 Trivy 掃描產出的 CycloneDX SBOM，解析弱點清單並提供 Web 介面供團隊查閱、處置與追蹤。

---

## 技術棧

| 層級  | 技術                              |
|-----|---------------------------------|
| 前端  | Vue 3 + TypeScript + Vite 5     |
| 後端  | Python 3.12 + FastAPI           |
| 資料庫 | PostgreSQL 16                   |
| ORM | SQLAlchemy 2.0 (async)          |
| 認證  | GitLab OAuth2 / 本地帳號 + JWT     |
| 容器  | Docker Compose                  |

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
│   │   ├── services/      # SBOM 解析、弱點狀態繼承
│   │   └── main.py        # 應用程式進入點
│   ├── migrations/        # Alembic migration
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
├── frontend/              # Vue 3 前端
│   ├── src/
│   │   ├── api/           # Axios 實例
│   │   ├── router/        # Vue Router + Navigation Guard
│   │   ├── stores/        # Pinia（認證狀態）
│   │   └── views/         # 各頁面元件
│   ├── Dockerfile
│   └── .env
├── docker-compose.yml
└── .env                   # Docker Compose 環境變數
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
JWT_SECRET_KEY=          # 產生方式：python -c "import secrets; print(secrets.token_hex(32))"
POSTGRES_PASSWORD=       # 自訂資料庫密碼
GITLAB_URL=              # GitLab 伺服器網址，例如 https://gitlab.example.com
GITLAB_CLIENT_ID=        # GitLab OAuth2 Application Client ID
GITLAB_CLIENT_SECRET=    # GitLab OAuth2 Application Client Secret
ADMIN_DEFAULT_PASSWORD=  # 預設管理員密碼（首次登入後強制修改）
```

**2. 啟動所有服務**

```bash
docker compose up --build
```

**3. 開啟瀏覽器**

| 服務        | URL                          |
|-----------|------------------------------|
| 前端        | http://localhost:5173        |
| 後端 API    | http://localhost:8000        |
| Swagger UI | http://localhost:8000/docs   |
| Health     | http://localhost:8000/health |

---

## 帳號與權限

### 預設管理員

首次啟動時，若資料庫中沒有任何管理員帳號，系統會自動建立：

| 帳號    | 密碼                          |
|-------|-------------------------------|
| admin | `.env` 中 `ADMIN_DEFAULT_PASSWORD` 的值 |

首次登入後會強制進入修改密碼頁面。

### 角色

| 角色     | 說明                              |
|--------|---------------------------------|
| admin  | 可管理所有帳號、存取所有專案                  |
| member | 只能查看自己建立或被加入的專案                 |

### 登入方式

| 方式            | 說明                              |
|---------------|----------------------------------|
| 本地帳號          | 管理員透過後台建立帳號，使用帳號密碼登入            |
| GitLab OAuth2 | 使用 GitLab 帳號授權登入，自動建立 member 帳號 |

---

## 專案權限

- 建立專案的使用者自動成為該專案的 **owner**
- Owner 可新增 / 移除其他成員
- 成員（member）可查閱該專案的掃描結果與弱點清單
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

`DASHBOARD_API_KEY` 從 Dashboard 新增專案後取得，存入 GitLab CI Variables（標記為 masked）。

---

## 弱點狀態

| 狀態               | 說明              |
|------------------|-----------------|
| `open`           | 尚未處理（預設）        |
| `accepted`       | 已知風險，刻意接受       |
| `false_positive` | 確認為誤報           |
| `resolved`       | 已修補             |

同一專案的同一筆弱點（`cve_id` + `package_name`），若上次掃描已標記為 `accepted` 或 `false_positive`，新一次掃描會自動繼承該狀態。

---

## 本機開發（不使用 Docker）

各子專案有獨立的開發說明：

- 後端：[backend/README.md](./backend/README.md)
- 前端：[frontend/README.md](./frontend/README.md)

---

## 重置資料庫

```bash
docker compose down -v   # 停止服務並刪除資料 volume
docker compose up --build
```
