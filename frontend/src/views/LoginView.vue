<template>
  <div class="login-page">
    <div class="login-card">
      <div class="logo">
        <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none"
          stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
          <path d="m9 12 2 2 4-4" />
        </svg>
      </div>
      <h1>Trivy Dashboard</h1>
      <p class="subtitle">容器映像弱點管理平台</p>

      <!-- 本地帳號登入 -->
      <form class="local-form" @submit.prevent="handleLocalLogin">
        <div class="field">
          <label>帳號</label>
          <input v-model="form.username" type="text" placeholder="輸入帳號" autocomplete="username" required />
        </div>
        <div class="field">
          <label>密碼</label>
          <input v-model="form.password" type="password" placeholder="輸入密碼" autocomplete="current-password" required />
        </div>
        <p v-if="error" class="error-msg">{{ error }}</p>
        <button type="submit" class="login-btn-local" :disabled="loading">
          {{ loading ? '登入中⋯' : '登入' }}
        </button>
      </form>

      <div class="divider"><span>或</span></div>

      <!-- GitLab OAuth 登入 -->
      <a :href="gitlabLoginUrl" class="login-btn-gitlab">
        <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
          <path d="M22.65 14.39L12 22.13 1.35 14.39a.84.84 0 0 1-.3-.94l1.22-3.78 2.44-7.51A.42.42 0 0 1 4.82 2a.43.43 0 0 1 .11.18l2.44 7.49h8.26l2.44-7.49a.42.42 0 0 1 .11-.18.43.43 0 0 1 .11.18L20.73 9.67l1.22 3.78a.84.84 0 0 1-.3.94z" />
        </svg>
        使用 GitLab 登入
      </a>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import api from '@/api'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

const gitlabLoginUrl = `${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}/auth/gitlab`

const form = ref({ username: '', password: '' })
const error = ref('')
const loading = ref(false)

async function handleLocalLogin() {
  error.value = ''
  loading.value = true
  try {
    const { data } = await api.post<{ access_token: string; must_change_password: boolean }>(
      '/auth/login',
      form.value,
    )
    auth.setToken(data.access_token)
    router.push(data.must_change_password ? { name: 'change-password' } : { name: 'home' })
  } catch {
    error.value = '帳號或密碼錯誤'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #0f172a;
}

.login-card {
  background: #1e293b;
  border: 1px solid #334155;
  border-radius: 16px;
  padding: 40px 36px;
  width: 100%;
  max-width: 400px;
  text-align: center;
  box-shadow: 0 25px 50px rgba(0, 0, 0, 0.4);
}

.logo { color: #38bdf8; margin-bottom: 12px; }
h1 { color: #f1f5f9; font-size: 1.6rem; font-weight: 700; margin: 0 0 6px; }
.subtitle { color: #94a3b8; font-size: 0.875rem; margin: 0 0 28px; }

.local-form { text-align: left; }

.field { margin-bottom: 14px; }
.field label { display: block; color: #94a3b8; font-size: 0.8rem; margin-bottom: 6px; }
.field input {
  width: 100%;
  background: #0f172a;
  border: 1px solid #334155;
  border-radius: 8px;
  padding: 10px 12px;
  color: #f1f5f9;
  font-size: 0.9rem;
  outline: none;
  box-sizing: border-box;
  transition: border-color 0.2s;
}
.field input:focus { border-color: #38bdf8; }

.error-msg { color: #f87171; font-size: 0.82rem; margin: 0 0 12px; }

.login-btn-local {
  width: 100%;
  background: #38bdf8;
  color: #0f172a;
  border: none;
  border-radius: 8px;
  padding: 11px;
  font-size: 0.95rem;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.2s;
}
.login-btn-local:hover:not(:disabled) { background: #7dd3fc; }
.login-btn-local:disabled { opacity: 0.6; cursor: not-allowed; }

.divider {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 20px 0;
  color: #475569;
  font-size: 0.8rem;
}
.divider::before, .divider::after {
  content: '';
  flex: 1;
  height: 1px;
  background: #334155;
}

.login-btn-gitlab {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 100%;
  background: #e24329;
  color: #fff;
  text-decoration: none;
  padding: 11px;
  border-radius: 8px;
  font-size: 0.9rem;
  font-weight: 600;
  box-sizing: border-box;
  transition: background 0.2s;
}
.login-btn-gitlab:hover { background: #c0392b; }
</style>
