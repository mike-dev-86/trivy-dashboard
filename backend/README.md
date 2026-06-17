# Trivy Dashboard — Backend

以 FastAPI 建立的後端服務，負責接收 GitLab CI 上傳的 SBOM 掃描結果，
解析弱點清單並提供 REST API 給前端查詢。

---

## 技術棧

| 項目  | 選擇                     |
|-----|------------------------|
| 語言  | Python 3.12            |
| 框架  | FastAPI                |
| 資料庫 | PostgreSQL             |
| ORM | SQLAlchemy 2.0 (async) |
| 認證  | GitLab OAuth2 + JWT    |

---

## 專案結構

```
backend/
├── app/
│   ├── api/
│   │   ├── auth.py            # GitLab OAuth2 登入流程
│   │   ├── projects.py        # 專案管理
│   │   ├── scans.py           # SBOM 上傳與掃描紀錄
│   │   └── vulnerabilities.py # 弱點狀態管理
│   ├── core/
│   │   ├── config.py          # 環境變數設定
│   │   └── security.py        # JWT 與 API Key 驗證
│   ├── db/
│   │   └── session.py         # 資料庫連線
│   ├── models/
│   │   └── models.py          # SQLAlchemy 資料表定義
│   ├── services/
│   │   ├── sbom_parser.py     # CycloneDX JSON 解析
│   │   └── vuln_inherit.py    # 弱點狀態繼承邏輯
│   └── main.py                # FastAPI 應用程式進入點
├── requirements.txt
└── .env.example
```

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

複製 `.env.example` 並填入實際值：

```bash
cp .env.example .env
```

`.env` 內容說明：

```env
# JWT 簽名用的 secret
# 產生方式：python -c "import secrets; print(secrets.token_hex(32))"
JWT_SECRET_KEY=

# 資料庫連線字串（asyncpg driver）
DATABASE_URL=postgresql+asyncpg://postgres:yourpassword@localhost:5432/trivy_dashboard

# PostgreSQL 帳密，Docker Compose 啟動 DB 容器時使用
POSTGRES_USER=postgres
POSTGRES_PASSWORD=
POSTGRES_DB=trivy_dashboard

# GitLab 自架伺服器網址
GITLAB_URL=https://gitlab.example.com

# GitLab OAuth2 Application 設定
# 在 GitLab Admin > Applications 建立，Redirect URI 填 /auth/callback
GITLAB_CLIENT_ID=
GITLAB_CLIENT_SECRET=
GITLAB_REDIRECT_URI=http://localhost:8000/auth/callback

# 前端網址（CORS 用）
FRONTEND_URL=http://localhost:5173
```

**4. 啟動服務**

```bash
uvicorn app.main:app --reload
```

服務啟動後：

- API：`http://localhost:8000`
- Swagger UI：`http://localhost:8000/docs`
- Health check：`http://localhost:8000/health`

---

## API 說明

### 認證

| Method | Path             | 說明                    |
|--------|------------------|-----------------------|
| GET    | `/auth/gitlab`   | 導向 GitLab OAuth2 授權頁面 |
| GET    | `/auth/callback` | GitLab 回呼，發 JWT       |
| GET    | `/auth/me`       | 取得目前登入的使用者資訊          |

### 專案管理

需要在 `Authorization` header 帶 `Bearer <token>`。

| Method | Path                 | 說明              |
|--------|----------------------|-----------------|
| GET    | `/api/projects`      | 列出所有專案          |
| POST   | `/api/projects`      | 新增專案，回傳 API Key |
| GET    | `/api/projects/{id}` | 取得單一專案          |

### 掃描紀錄

| Method | Path                              | 說明      | 驗證方式               |
|--------|-----------------------------------|---------|--------------------|
| POST   | `/api/scans/upload`               | 上傳 SBOM | `X-Api-Key` header |
| GET    | `/api/projects/{id}/scans`        | 歷史掃描列表  | JWT                |
| GET    | `/api/scans/{id}/vulnerabilities` | 掃描的弱點清單 | JWT                |

### 弱點管理

| Method | Path                                 | 說明     |
|--------|--------------------------------------|--------|
| PATCH  | `/api/vulnerabilities/{id}`          | 更新弱點狀態 |
| POST   | `/api/vulnerabilities/{id}/comments` | 新增備註   |
| GET    | `/api/vulnerabilities/{id}/comments` | 查詢備註   |

#### 弱點狀態說明

| 狀態               | 說明        |
|------------------|-----------|
| `open`           | 尚未處理（預設）  |
| `accepted`       | 已知風險，刻意接受 |
| `false_positive` | 確認為誤報     |
| `resolved`       | 已修補       |

---

## GitLab CI 串接

在各專案的 `.gitlab-ci.yml` 加入以下 stage：

```yaml
trivy-scan:
  stage: security
  image:
    name: aquasec/trivy:latest
    entrypoint: [ "" ]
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

## 弱點狀態繼承機制

同一個專案的同一筆弱點（相同 `cve_id` + `package_name`），
若上一次掃描已被標記為 `accepted` 或 `false_positive`，
新一次掃描寫入時會自動繼承該狀態，不需要重複人工處理。

`open` 和 `resolved` 不繼承，每次掃描重新判斷。