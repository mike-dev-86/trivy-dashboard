<template>
  <div class="layout">
    <header class="navbar">
      <div class="brand">
        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none"
          stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
          <path d="m9 12 2 2 4-4" />
        </svg>
        Trivy Dashboard
      </div>
      <nav>
        <RouterLink to="/">專案</RouterLink>
        <RouterLink to="/admin">帳號管理</RouterLink>
      </nav>
      <div class="user-area">
        <span class="username">{{ auth.username }}</span>
        <button class="logout-btn" @click="handleLogout">登出</button>
      </div>
    </header>

    <main class="content">
      <div class="section-header">
        <h2>帳號管理</h2>
        <button class="btn-primary" @click="showForm = !showForm">
          {{ showForm ? '取消' : '+ 新增帳號' }}
        </button>
      </div>

      <!-- 新增帳號表單 -->
      <div v-if="showForm" class="form-card">
        <h3>新增帳號</h3>
        <form @submit.prevent="handleCreateUser">
          <div class="form-row">
            <div class="field">
              <label>帳號</label>
              <input v-model="newUser.username" type="text" placeholder="輸入帳號" required />
            </div>
            <div class="field">
              <label>初始密碼</label>
              <input v-model="newUser.password" type="password" placeholder="輸入密碼" required />
            </div>
            <div class="field">
              <label>角色</label>
              <select v-model="newUser.role">
                <option value="member">一般使用者</option>
                <option value="admin">管理員</option>
              </select>
            </div>
          </div>
          <p v-if="formError" class="error-msg">{{ formError }}</p>
          <button type="submit" class="btn-primary" :disabled="formLoading">
            {{ formLoading ? '建立中⋯' : '建立帳號' }}
          </button>
        </form>
      </div>

      <!-- 使用者列表 -->
      <div class="table-card">
        <p v-if="loadingUsers" class="hint">載入中⋯</p>
        <table v-else>
          <thead>
            <tr>
              <th>帳號</th>
              <th>Email</th>
              <th>角色</th>
              <th>須改密碼</th>
              <th>建立時間</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="u in users" :key="u.id">
              <td>{{ u.username }}</td>
              <td>{{ u.email ?? '—' }}</td>
              <td>
                <span :class="['badge', u.role === 'admin' ? 'badge-admin' : 'badge-member']">
                  {{ u.role === 'admin' ? '管理員' : '一般使用者' }}
                </span>
              </td>
              <td>{{ u.must_change_password ? '是' : '—' }}</td>
              <td>{{ formatDate(u.created_at) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </main>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import api from '@/api'
import { useAuthStore } from '@/stores/auth'

interface UserOut {
  id: number
  username: string
  email: string | null
  role: string
  must_change_password: boolean
  created_at: string
}

const auth = useAuthStore()
const router = useRouter()

const users = ref<UserOut[]>([])
const loadingUsers = ref(false)
const showForm = ref(false)
const formError = ref('')
const formLoading = ref(false)
const newUser = ref({ username: '', password: '', role: 'member' })

onMounted(fetchUsers)

async function fetchUsers() {
  loadingUsers.value = true
  try {
    const { data } = await api.get<UserOut[]>('/api/admin/users')
    users.value = data
  } finally {
    loadingUsers.value = false
  }
}

async function handleCreateUser() {
  formError.value = ''
  if (newUser.value.password.length < 8) {
    formError.value = '密碼至少需要 8 個字元'
    return
  }
  formLoading.value = true
  try {
    await api.post('/api/admin/users', newUser.value)
    newUser.value = { username: '', password: '', role: 'member' }
    showForm.value = false
    await fetchUsers()
  } catch (e: any) {
    formError.value = e?.response?.data?.detail ?? '建立失敗'
  } finally {
    formLoading.value = false
  }
}

function handleLogout() {
  auth.logout()
  router.push({ name: 'login' })
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString('zh-TW', {
    year: 'numeric', month: '2-digit', day: '2-digit',
  })
}
</script>

<style scoped>
.layout { min-height: 100vh; background: #0f172a; color: #f1f5f9; }

.navbar {
  display: flex;
  align-items: center;
  gap: 24px;
  padding: 0 24px;
  height: 56px;
  background: #1e293b;
  border-bottom: 1px solid #334155;
}
.brand {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 700;
  color: #38bdf8;
  white-space: nowrap;
}
nav { display: flex; gap: 4px; flex: 1; }
nav a {
  color: #94a3b8;
  text-decoration: none;
  padding: 6px 12px;
  border-radius: 6px;
  font-size: 0.9rem;
  transition: all 0.2s;
}
nav a:hover, nav a.router-link-active { color: #f1f5f9; background: #334155; }

.user-area { display: flex; align-items: center; gap: 12px; }
.username { color: #64748b; font-size: 0.85rem; }
.logout-btn {
  background: transparent;
  border: 1px solid #475569;
  color: #94a3b8;
  padding: 5px 12px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 0.82rem;
  transition: all 0.2s;
}
.logout-btn:hover { border-color: #ef4444; color: #ef4444; }

.content { max-width: 1000px; margin: 36px auto; padding: 0 24px; }

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
}
.section-header h2 { font-size: 1.25rem; font-weight: 700; color: #f1f5f9; }

.btn-primary {
  background: #38bdf8;
  color: #0f172a;
  border: none;
  border-radius: 7px;
  padding: 8px 18px;
  font-size: 0.875rem;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.2s;
}
.btn-primary:hover:not(:disabled) { background: #7dd3fc; }
.btn-primary:disabled { opacity: 0.6; cursor: not-allowed; }

.form-card {
  background: #1e293b;
  border: 1px solid #334155;
  border-radius: 12px;
  padding: 24px;
  margin-bottom: 20px;
}
.form-card h3 { font-size: 1rem; color: #f1f5f9; margin: 0 0 16px; }

.form-row { display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 16px; }
.form-row .field { flex: 1; min-width: 160px; }

.field label { display: block; color: #94a3b8; font-size: 0.78rem; margin-bottom: 6px; }
.field input, .field select {
  width: 100%;
  background: #0f172a;
  border: 1px solid #334155;
  border-radius: 7px;
  padding: 9px 11px;
  color: #f1f5f9;
  font-size: 0.875rem;
  outline: none;
  box-sizing: border-box;
  transition: border-color 0.2s;
}
.field input:focus, .field select:focus { border-color: #38bdf8; }

.error-msg { color: #f87171; font-size: 0.82rem; margin: 0 0 12px; }

.table-card {
  background: #1e293b;
  border: 1px solid #334155;
  border-radius: 12px;
  overflow: hidden;
}
table { width: 100%; border-collapse: collapse; }
th {
  background: #0f172a;
  color: #64748b;
  font-size: 0.78rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  padding: 12px 16px;
  text-align: left;
}
td { padding: 12px 16px; color: #cbd5e1; font-size: 0.875rem; border-top: 1px solid #334155; }

.badge {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 20px;
  font-size: 0.75rem;
  font-weight: 600;
}
.badge-admin { background: #1e3a5f; color: #38bdf8; }
.badge-member { background: #1e293b; color: #94a3b8; border: 1px solid #334155; }

.hint { color: #475569; padding: 20px; }
</style>
