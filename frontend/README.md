# Trivy Dashboard — Frontend

以 Vue 3 建立的單頁應用程式，支援本地帳號與 GitLab OAuth2 兩種登入方式，
提供容器映像弱點的查詢與狀態管理介面。

---

## 技術棧

| 項目   | 選擇                      |
|------|-------------------------|
| 語言   | TypeScript              |
| 框架   | Vue 3 (Composition API) |
| 建置工具 | Vite 5                  |
| 路由   | Vue Router 4            |
| 狀態管理 | Pinia                   |
| HTTP | Axios                   |

---

## 專案結構

```
frontend/
├── src/
│   ├── api/
│   │   └── index.ts             # Axios 實例，JWT 自動注入與 401 處理
│   ├── assets/
│   │   └── main.css             # 全域 Reset CSS
│   ├── router/
│   │   └── index.ts             # 路由定義與 Navigation Guard
│   ├── stores/
│   │   └── auth.ts              # Pinia：token、role、mustChangePassword
│   ├── views/
│   │   ├── LoginView.vue        # 登入頁（本地帳號 + GitLab OAuth2）
│   │   ├── AuthCallbackView.vue # GitLab OAuth2 回呼處理
│   │   ├── ChangePasswordView.vue # 首次登入強制修改密碼
│   │   ├── HomeView.vue         # 首頁（需登入）
│   │   └── AdminView.vue        # 帳號管理（僅 admin）
│   └── App.vue                  # 根元件
├── .env                         # 環境變數（公開設定，可 commit）
├── .env.local                   # 本機覆蓋（不 commit）
└── vite.config.ts               # Vite 設定
```

---

## 本機開發環境設定

### 前置需求

- Node.js 20+

### 安裝步驟

**1. 安裝依賴**

```bash
npm install
```

**2. 設定環境變數**

`.env` 已包含預設值，本機若需覆蓋設定，建立 `.env.local`：

```bash
cp .env .env.local
```

`.env` 內容說明：

```env
# 後端 API 網址
VITE_API_BASE_URL=http://localhost:8000
```

**3. 啟動服務**

```bash
npm run dev
```

服務啟動後：

- 前端：`http://localhost:5173`
- Vue DevTools：`http://localhost:5173/__devtools__/`

---

## 頁面與路由

| 路徑                | 元件                    | 需登入 | 需 admin | 說明                          |
|-------------------|-----------------------|-----|---------|-------------------------------|
| `/login`          | `LoginView`           | 否   | 否       | 登入頁（本地帳號 / GitLab OAuth2）    |
| `/auth/callback`  | `AuthCallbackView`    | 否   | 否       | 接收後端導回的 JWT，存入狀態後導向首頁        |
| `/change-password`| `ChangePasswordView`  | 是   | 否       | 首次登入強制修改密碼                    |
| `/`               | `HomeView`            | 是   | 否       | 首頁                           |
| `/admin`          | `AdminView`           | 是   | 是       | 帳號管理，僅管理員可存取                  |

**Navigation Guard 規則：**
- 未登入 → 自動導向 `/login`
- 已登入但 `must_change_password=true` → 強制導向 `/change-password`
- 已登入存取 `/login` → 自動導向 `/`
- 非 admin 存取 `/admin` → 導向 `/`

---

## 登入流程

### 本地帳號

```
輸入帳號密碼 → POST /auth/login
  → 回傳 JWT + must_change_password
  → must_change_password=true → /change-password（設定新密碼，取得新 JWT）
  → must_change_password=false → /
```

### GitLab OAuth2

```
點「使用 GitLab 登入」
  → GET /auth/gitlab（後端）
  → GitLab OAuth2 授權頁面
  → 授權完成，GitLab 導回後端 /auth/callback
  → 後端發 JWT，導回前端 /auth/callback?token=<JWT>
  → AuthCallbackView 取出 token，存入 localStorage
  → 依 must_change_password 導向 /change-password 或 /
```

---

## 狀態管理

`stores/auth.ts` 使用 Pinia 管理認證狀態，JWT payload 在客戶端直接解析，無需額外 API 請求：

| 狀態 / 方法            | 說明                                        |
|--------------------|-------------------------------------------|
| `token`            | JWT 字串，頁面重載後從 localStorage 還原              |
| `payload`          | 解析後的 JWT payload                          |
| `username`         | 目前登入的使用者名稱（computed）                      |
| `role`             | 使用者角色：`admin` \| `member`（computed）       |
| `isAdmin`          | 是否為管理員（computed）                          |
| `mustChangePassword` | 是否需要強制修改密碼（computed）                    |
| `setToken()`       | 儲存 token，並同步解析 payload 至 state           |
| `logout()`         | 清除 token 與 payload                        |
| `fetchUser()`      | 呼叫 `GET /auth/me` 向後端驗證並更新 payload       |

---

## API 模組

`api/index.ts` 建立統一的 Axios 實例：

- **Request interceptor**：自動從 localStorage 取出 token，加入 `Authorization: Bearer <token>` header
- **Response interceptor**：收到 401 時，清除 token 並重新導向 `/login`
