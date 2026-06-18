<template>
  <div class="layout">
    <AppNavbar />

    <main class="content">
      <div class="page-header">
        <h2>專案列表</h2>
        <button class="btn-primary" @click="openCreate">+ 新增專案</button>
      </div>

      <div v-if="loading" class="empty">載入中...</div>
      <div v-else-if="projects.length === 0" class="empty">尚無專案，請建立第一個專案</div>

      <div v-else class="project-grid">
        <div
          v-for="p in projects"
          :key="p.id"
          class="project-card"
          @click="router.push({ name: 'project', params: { id: p.id } })"
        >
          <div class="project-name">{{ p.name }}</div>
          <div class="project-meta" v-if="p.gitlab_project_id">GitLab #{{ p.gitlab_project_id }}</div>
          <div class="project-key">
            <span class="key-label">API Key</span>
            <code>{{ p.api_key.slice(0, 12) }}...</code>
          </div>
        </div>
      </div>
    </main>

    <!-- Create project modal -->
    <div v-if="showCreate" class="modal-overlay" @click.self="closeCreate">
      <div class="modal">
        <h3>新增專案</h3>
        <form @submit.prevent="doCreate" novalidate>

          <div class="field">
            <label>專案名稱 <span class="required">*</span></label>
            <input
              v-model="form.name"
              placeholder="my-service"
              :class="{ invalid: errors.name }"
              @input="errors.name = ''"
              maxlength="100"
            />
            <span v-if="errors.name" class="field-error">{{ errors.name }}</span>
          </div>

          <div class="field">
            <label>GitLab Project ID <span class="optional">（選填）</span></label>
            <input
              v-model="form.gitlab_project_id"
              type="number"
              placeholder="12345"
              :class="{ invalid: errors.gitlab_project_id }"
              @input="errors.gitlab_project_id = ''"
            />
            <span v-if="errors.gitlab_project_id" class="field-error">{{ errors.gitlab_project_id }}</span>
          </div>

          <p v-if="apiError" class="api-error">{{ apiError }}</p>

          <div class="modal-actions">
            <button type="button" class="btn-ghost" @click="closeCreate" :disabled="creating">取消</button>
            <button type="submit" class="btn-primary" :disabled="creating">
              {{ creating ? '建立中...' : '建立' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { createProject, getProjects, type Project } from '@/api'
import AppNavbar from '@/components/AppNavbar.vue'

const router = useRouter()

const projects = ref<Project[]>([])
const loading = ref(true)
const showCreate = ref(false)
const creating = ref(false)
const apiError = ref('')
const form = reactive({ name: '', gitlab_project_id: '' })
const errors = reactive({ name: '', gitlab_project_id: '' })

onMounted(async () => {
  try {
    const { data } = await getProjects()
    projects.value = data
  } finally {
    loading.value = false
  }
})

function openCreate() {
  showCreate.value = true
}

function closeCreate() {
  if (creating.value) return
  showCreate.value = false
  form.name = ''
  form.gitlab_project_id = ''
  errors.name = ''
  errors.gitlab_project_id = ''
  apiError.value = ''
}

function validate(): boolean {
  let ok = true
  if (!form.name.trim()) {
    errors.name = '請輸入專案名稱'
    ok = false
  } else if (form.name.trim().length > 100) {
    errors.name = '專案名稱不能超過 100 個字元'
    ok = false
  }
  if (form.gitlab_project_id && parseInt(form.gitlab_project_id) <= 0) {
    errors.gitlab_project_id = 'GitLab Project ID 必須為正整數'
    ok = false
  }
  return ok
}

async function doCreate() {
  if (!validate()) return
  creating.value = true
  apiError.value = ''
  try {
    const glId = form.gitlab_project_id ? parseInt(form.gitlab_project_id) : null
    const { data } = await createProject(form.name.trim(), glId)
    // 建立成功後立刻導向新專案頁，避免重複送出
    router.push({ name: 'project', params: { id: data.id } })
  } catch (e: any) {
    const detail = e.response?.data?.detail
    if (Array.isArray(detail)) {
      // Pydantic validation error array
      apiError.value = detail.map((d: any) => d.msg).join('、')
    } else {
      apiError.value = detail ?? '建立失敗，請稍後再試'
    }
  } finally {
    creating.value = false
  }
}

</script>

<style scoped>
.layout { min-height: 100vh; background: #0f172a; color: #f1f5f9; }

.content { max-width: 960px; margin: 40px auto; padding: 0 24px; }

.page-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 24px; }
.page-header h2 { margin: 0; font-size: 1.25rem; }

.empty { color: #64748b; margin-top: 40px; text-align: center; }

.project-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 16px; }
.project-card {
  background: #1e293b; border: 1px solid #334155; border-radius: 10px;
  padding: 20px; cursor: pointer; transition: border-color 0.2s, transform 0.15s;
}
.project-card:hover { border-color: #38bdf8; transform: translateY(-2px); }
.project-name { font-size: 1.05rem; font-weight: 600; margin-bottom: 8px; }
.project-meta { font-size: 0.82rem; color: #64748b; margin-bottom: 12px; }
.project-key { display: flex; align-items: center; gap: 8px; margin-top: 12px; }
.key-label { font-size: 0.75rem; color: #64748b; background: #0f172a; padding: 2px 8px; border-radius: 4px; }
code { font-size: 0.8rem; color: #94a3b8; font-family: monospace; }

/* Modal */
.modal-overlay {
  position: fixed; inset: 0; background: rgba(0,0,0,0.6);
  display: flex; align-items: center; justify-content: center; z-index: 100;
}
.modal {
  background: #1e293b; border: 1px solid #334155;
  border-radius: 12px; padding: 28px; width: 400px; max-width: 90vw;
}
.modal h3 { margin: 0 0 20px; font-size: 1.1rem; }

.field { margin-bottom: 16px; }
.field label {
  display: block; font-size: 0.85rem; color: #94a3b8; margin-bottom: 6px;
}
.field input {
  width: 100%; background: #0f172a; border: 1px solid #334155; border-radius: 6px;
  color: #f1f5f9; padding: 8px 12px; font-size: 0.9rem; box-sizing: border-box; transition: border-color 0.2s;
}
.field input:focus { outline: none; border-color: #38bdf8; }
.field input.invalid { border-color: #ef4444; }
.field-error { display: block; font-size: 0.8rem; color: #ef4444; margin-top: 4px; }

.api-error { color: #ef4444; font-size: 0.85rem; margin: 0 0 8px; }
.modal-actions { display: flex; gap: 10px; justify-content: flex-end; margin-top: 8px; }

.required { color: #ef4444; }
.optional { color: #64748b; font-weight: 400; }

.btn-primary {
  background: #0ea5e9; color: #fff; border: none;
  padding: 8px 18px; border-radius: 6px; cursor: pointer;
  font-size: 0.9rem; font-weight: 500; transition: background 0.2s;
}
.btn-primary:hover:not(:disabled) { background: #38bdf8; }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-ghost {
  background: transparent; border: 1px solid #475569; color: #94a3b8;
  padding: 8px 18px; border-radius: 6px; cursor: pointer;
  font-size: 0.9rem; transition: all 0.2s;
}
.btn-ghost:hover:not(:disabled) { border-color: #64748b; color: #f1f5f9; }
.btn-ghost:disabled { opacity: 0.5; cursor: not-allowed; }
</style>
