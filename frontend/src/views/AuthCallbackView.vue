<template>
  <div class="callback-page">
    <div v-if="error" class="error-card">
      <p>登入失敗：{{ error }}</p>
      <RouterLink to="/login">返回登入頁</RouterLink>
    </div>
    <div v-else class="loading">
      <div class="spinner"></div>
      <p>正在登入，請稍候⋯</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()
const error = ref('')

onMounted(async () => {
  const params = new URLSearchParams(window.location.search)
  const token = params.get('token')

  if (!token) {
    error.value = '未收到 token，請重新登入'
    return
  }

  try {
    auth.setToken(token)
    // setToken 已從 JWT 解析出 must_change_password
    router.replace(auth.mustChangePassword ? { name: 'change-password' } : { name: 'home' })
  } catch {
    auth.logout()
    error.value = '驗證失敗，請重新登入'
  }
})
</script>

<style scoped>
.callback-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #0f172a;
  color: #f1f5f9;
}
.loading { text-align: center; }
.spinner {
  width: 40px;
  height: 40px;
  border: 3px solid #334155;
  border-top-color: #38bdf8;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
  margin: 0 auto 16px;
}
@keyframes spin { to { transform: rotate(360deg); } }
.error-card {
  background: #1e293b;
  border: 1px solid #ef4444;
  border-radius: 12px;
  padding: 32px;
  text-align: center;
}
.error-card a { color: #38bdf8; text-decoration: none; font-size: 0.9rem; }
</style>
