<template>
  <div class="layout">
    <AppNavbar />
    <main class="center">
      <div class="code">404</div>
      <h1>找不到頁面</h1>
      <p>您要求的頁面不存在或已被移除</p>
      <RouterLink to="/" class="btn-home">← 回到首頁</RouterLink>
    </main>
  </div>
</template>

<script setup lang="ts">
import AppNavbar from '@/components/AppNavbar.vue'
</script>

<style scoped>
.layout {
  min-height: 100vh;
  background: #0f172a;
  color: #f1f5f9;
  display: flex;
  flex-direction: column;
}
.center {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  text-align: center;
  padding: 40px;
}
.code { font-size: 6rem; font-weight: 800; color: #1e293b; line-height: 1; }
h1 { font-size: 1.5rem; color: #f1f5f9; margin: 0; }
p { color: #64748b; font-size: 0.95rem; margin: 0; }
.btn-home {
  margin-top: 8px;
  display: inline-block;
  background: #0ea5e9;
  color: #fff;
  text-decoration: none;
  padding: 10px 24px;
  border-radius: 8px;
  font-size: 0.9rem;
  font-weight: 500;
  transition: background 0.2s;
}
.btn-home:hover { background: #38bdf8; }
</style>
