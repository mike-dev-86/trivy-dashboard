<template>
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
      <RouterLink to="/vulnerabilities">弱點清單</RouterLink>
      <RouterLink v-if="auth.isAdmin" to="/admin">帳號管理</RouterLink>
    </nav>
    <div class="user-area">
      <span class="username">{{ auth.username }}</span>
      <button class="logout-btn" @click="handleLogout">登出</button>
    </div>
  </header>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

function handleLogout() {
  auth.logout()
  router.push({ name: 'login' })
}
</script>

<style scoped>
.navbar {
  display: flex;
  align-items: center;
  gap: 24px;
  padding: 0 24px;
  height: 56px;
  background: #1e293b;
  border-bottom: 1px solid #334155;
  /* 防止 navbar 內容被擠縮 */
  flex-shrink: 0;
}

.brand {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 700;
  color: #38bdf8;
  white-space: nowrap;
  flex-shrink: 0;
}

nav {
  display: flex;
  gap: 4px;
  flex: 1;
  min-width: 0;
}

nav a {
  color: #94a3b8;
  text-decoration: none;
  padding: 6px 12px;
  border-radius: 6px;
  font-size: 0.9rem;
  transition: all 0.2s;
  white-space: nowrap;
}

nav a:hover,
nav a.router-link-active {
  color: #f1f5f9;
  background: #334155;
}

.user-area {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.username {
  color: #64748b;
  font-size: 0.85rem;
  max-width: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.logout-btn {
  background: transparent;
  border: 1px solid #475569;
  color: #94a3b8;
  padding: 5px 12px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 0.82rem;
  transition: all 0.2s;
  white-space: nowrap;
}

.logout-btn:hover {
  border-color: #ef4444;
  color: #ef4444;
}
</style>
