# Trivy Dashboard — Frontend

以 Vue 3 建立的單頁應用程式，支援本地帳號與 GitLab OAuth2 兩種登入方式，
提供 SBOM 上傳、弱點查閱與狀態管理、SBOM 套件清單瀏覽及 Excel 匯出功能。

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
│   │   └── index.ts               # Axios 實例、JWT 自動注入、401 攔截、所有 API 函式與型別
│   ├── assets/
│   │   └── main.css               # 全域 Reset CSS（深色背景底色）
│   ├── components/
│   │   └── AppNavbar.vue          # 共用導覽列元件（品牌、頁面連結、登出）
│   ├── router/
│   │   └── index.ts               # 路由定義與 Navigation Guard
│   ├── stores/
│   │   └── auth.ts                # Pinia：token、role、mustChangePassword
│   ├── views/
│   │   ├── LoginView.vue          # 登入頁（本地帳號 + GitLab OAuth2）
│   │   ├── AuthCallbackView.vue   # GitLab OAuth2 回呼處理
│   │   ├── ChangePasswordView.vue # 首次登入強制修改密碼
│   │   ├── HomeView.vue           # 專案列表（新增 / 進入專案）
│   │   ├── ProjectDetailView.vue  # 專案詳情（掃描紀錄、上傳 SBOM）
│   │   ├── ScanDetailView.vue     # 掃描詳情（弱點清單 + SBOM 套件清單 + 匯出）
│   │   ├── VulnerabilitiesView.vue# 全局弱點清單（跨專案篩選）
│   │   ├── AdminView.vue          # 帳號管理（僅 admin）
│   │   └── NotFoundView.vue       # 404 頁面
│   └── App.vue
├── .env
└── vite.config.ts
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

`.env` 已包含預設值，本機若需覆蓋，建立 `.env.local`：

```env
VITE_API_BASE_URL=http://localhost:8000
```

**3. 啟動服務**

```bash
npm run dev
```

- 前端：`http://localhost:5173`
- Vue DevTools：`http://localhost:5173/__devtools__/`

---

## 頁面與路由

| 路徑                            | 元件                      | 需登入 | 需 admin | 說明                       |
|-------------------------------|-------------------------|-----|---------|--------------------------|
| `/login`                      | `LoginView`             | 否   | 否       | 本地帳號 / GitLab OAuth2 登入  |
| `/auth/callback`              | `AuthCallbackView`      | 否   | 否       | 接收後端 JWT，導向首頁            |
| `/change-password`            | `ChangePasswordView`    | 是   | 否       | 首次登入強制修改密碼               |
| `/`                           | `HomeView`              | 是   | 否       | 專案列表                     |
| `/projects/:id`               | `ProjectDetailView`     | 是   | 否       | 專案詳情、掃描紀錄、上傳 SBOM        |
| `/projects/:id/scans/:scanId` | `ScanDetailView`        | 是   | 否       | 掃描詳情（弱點 + SBOM + Excel 匯出）|
| `/vulnerabilities`            | `VulnerabilitiesView`   | 是   | 否       | 跨專案全局弱點清單                |
| `/admin`                      | `AdminView`             | 是   | 是       | 帳號管理                     |
| `/:pathMatch(.*)*`            | `NotFoundView`          | 否   | 否       | 404 頁面                   |

**Navigation Guard 規則：**
- 未登入 → 自動導向 `/login`
- 已登入但 `must_change_password=true` → 強制導向 `/change-password`
- 已登入存取 `/login` → 自動導向 `/`
- 非 admin 存取 `/admin` → 導向 `/`
- API 回傳 404 → 導向 `/404`

---

## 主要功能說明

### SBOM 上傳

- 支援 `.json` 檔案拖曳或點擊選擇
- 格式選擇：自動偵測 / CycloneDX / SPDX
- 選填欄位：Branch、Commit SHA（格式驗證：7–40 位十六進位）
- 上傳成功後立刻導向掃描詳情頁，防止重複送出

### 掃描詳情（ScanDetailView）

- **弱點清單**：嚴重程度統計（CRITICAL / HIGH / MEDIUM / LOW）、CVE 連結、狀態下拉修改
- **NVD 補全**：若 `nvd_enriched=false`，每 5 秒輪詢後端直到補全完成（最多 2 分鐘），顯示進度指示
- **SBOM 套件清單**：套件名稱、版本、供應商、類型、PURL，支援關鍵字搜尋
- **Excel 匯出**：下載包含弱點清單與 SBOM 套件清單的 `.xlsx` 檔案

### 全局弱點清單（VulnerabilitiesView）

- 跨所有有權限專案的弱點清單
- 支援嚴重程度篩選、狀態篩選、關鍵字搜尋（CVE / 套件名稱 / 專案名稱）
- 可直接修改狀態，點擊專案名稱可跳轉至對應掃描詳情

### 表格顯示

- 使用 `table-layout: fixed` + `<colgroup>` 固定欄寬，避免長內容撐開表格
- 一般欄位（版本、CVE、套件名稱等）允許換行顯示完整內容
- PURL 欄位因格式極長，使用 ellipsis 截斷並以 `title` 提供完整內容

---

## 共用元件

### AppNavbar

`src/components/AppNavbar.vue` — 所有需要導覽的頁面共用同一個 Navbar，包含：

- 品牌 Logo（Trivy 盾牌圖示）
- 頁面連結：專案 / 弱點清單 / 帳號管理（admin 才顯示）
- 目前登入使用者名稱 + 登出按鈕

---

## 登入流程

### 本地帳號

```
輸入帳號密碼 → POST /auth/login
  → 回傳 JWT + must_change_password
  → must_change_password=true → /change-password
  → must_change_password=false → /
```

### GitLab OAuth2

```
點「使用 GitLab 登入」
  → GET /auth/gitlab（後端重導至 GitLab）
  → GitLab 授權完成，回到後端 /auth/callback
  → 後端發 JWT，導回前端 /auth/callback?token=<JWT>
  → AuthCallbackView 存入 localStorage
  → 依 must_change_password 導向 /change-password 或 /
```

---

## 狀態管理（auth store）

`stores/auth.ts` 使用 Pinia，JWT payload 在客戶端直接解析：

| 狀態 / 方法              | 說明                                  |
|----------------------|-------------------------------------|
| `token`              | JWT 字串，頁面重載後從 localStorage 還原       |
| `username`           | 使用者名稱（computed）                     |
| `role`               | `admin` \| `member`（computed）        |
| `isAdmin`            | 是否為管理員（computed）                    |
| `mustChangePassword` | 是否需強制修改密碼（computed）                 |
| `setToken()`         | 儲存 token 並解析 payload                |
| `logout()`           | 清除 token 與 payload                  |

---

## API 模組（api/index.ts）

統一的 Axios 實例：

- **Request interceptor**：自動加入 `Authorization: Bearer <token>` header
- **Response interceptor**：非 auth 端點的 401 → 清除 token 並導向 `/login`（登入端點本身的 401 不重導，保留錯誤訊息）

主要 API 函式：

| 函式                        | 說明                  |
|---------------------------|---------------------|
| `getProjects()`           | 列出所有有權限的專案          |
| `createProject()`         | 建立新專案               |
| `getProject(id)`          | 取得單一專案              |
| `getScans(projectId)`     | 取得專案的掃描列表           |
| `getScan(scanId)`         | 取得單一掃描詳情            |
| `uploadSbom()`            | 上傳 SBOM             |
| `getVulnerabilities()`    | 取得掃描的弱點清單           |
| `getComponents()`         | 取得掃描的 SBOM 套件清單    |
| `getAllVulnerabilities()`  | 取得跨專案全局弱點清單（支援篩選）  |
| `updateVulnStatus()`      | 更新弱點狀態              |
| `exportScanExcel()`       | 下載掃描結果 Excel        |
