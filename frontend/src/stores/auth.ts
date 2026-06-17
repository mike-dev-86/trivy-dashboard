import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import api from '@/api'

interface JwtPayload {
  sub: string
  username: string
  role: string
  must_change_password: boolean
}

function parseJwt(token: string): JwtPayload | null {
  try {
    return JSON.parse(atob(token.split('.')[1]))
  } catch {
    return null
  }
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(localStorage.getItem('token'))
  const payload = ref<JwtPayload | null>(token.value ? parseJwt(token.value) : null)

  const username = computed(() => payload.value?.username ?? null)
  const role = computed(() => payload.value?.role ?? null)
  const mustChangePassword = computed(() => payload.value?.must_change_password ?? false)
  const isAdmin = computed(() => payload.value?.role === 'admin')

  function setToken(newToken: string) {
    token.value = newToken
    payload.value = parseJwt(newToken)
    localStorage.setItem('token', newToken)
  }

  function logout() {
    token.value = null
    payload.value = null
    localStorage.removeItem('token')
  }

  // 向後端確認 token 有效性並更新 payload（可選，用於確保最新狀態）
  async function fetchUser() {
    const { data } = await api.get<JwtPayload>('/auth/me')
    payload.value = data
  }

  return { token, payload, username, role, mustChangePassword, isAdmin, setToken, logout, fetchUser }
})
