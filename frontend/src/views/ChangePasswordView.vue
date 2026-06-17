<template>
  <div class="page">
    <div class="card">
      <h2>修改密碼</h2>
      <p class="hint">這是您首次登入，請先設定新密碼（至少 8 個字元）。</p>

      <form @submit.prevent="handleSubmit">
        <div class="field">
          <label>新密碼</label>
          <input v-model="form.newPassword" type="password" placeholder="輸入新密碼" required />
        </div>
        <div class="field">
          <label>確認新密碼</label>
          <input v-model="form.confirm" type="password" placeholder="再次輸入新密碼" required />
        </div>
        <p v-if="error" class="error-msg">{{ error }}</p>
        <button type="submit" :disabled="loading">
          {{ loading ? '儲存中⋯' : '儲存並繼續' }}
        </button>
      </form>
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

const form = ref({ newPassword: '', confirm: '' })
const error = ref('')
const loading = ref(false)

async function handleSubmit() {
  error.value = ''
  if (form.value.newPassword.length < 8) {
    error.value = '密碼至少需要 8 個字元'
    return
  }
  if (form.value.newPassword !== form.value.confirm) {
    error.value = '兩次輸入的密碼不一致'
    return
  }

  loading.value = true
  try {
    const { data } = await api.post<{ access_token: string }>('/auth/change-password', {
      new_password: form.value.newPassword,
    })
    auth.setToken(data.access_token)
    router.replace({ name: 'home' })
  } catch {
    error.value = '儲存失敗，請稍後再試'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #0f172a;
}

.card {
  background: #1e293b;
  border: 1px solid #334155;
  border-radius: 16px;
  padding: 40px 36px;
  width: 100%;
  max-width: 400px;
  box-shadow: 0 25px 50px rgba(0, 0, 0, 0.4);
}

h2 { color: #f1f5f9; font-size: 1.4rem; margin: 0 0 8px; }
.hint { color: #94a3b8; font-size: 0.85rem; margin: 0 0 28px; }

.field { margin-bottom: 16px; }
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

button {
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
button:hover:not(:disabled) { background: #7dd3fc; }
button:disabled { opacity: 0.6; cursor: not-allowed; }
</style>
