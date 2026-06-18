<template>
  <div class="layout">
    <AppNavbar />

    <main class="content">
      <div class="breadcrumb">
        <RouterLink to="/">專案</RouterLink>
        <span class="sep">›</span>
        <span>{{ project?.name ?? '載入中...' }}</span>
      </div>

      <div v-if="loadingProject" class="empty">載入中...</div>

      <template v-else-if="project">
        <div class="section-header">
          <h2>{{ project.name }}</h2>
          <button class="btn-primary" @click="openUpload">↑ 上傳 SBOM</button>
        </div>

        <div class="info-card">
          <div class="info-row">
            <span class="info-label">API Key</span>
            <div class="key-row">
              <code>{{ showKey ? project.api_key : project.api_key.slice(0, 12) + '...' }}</code>
              <button class="btn-tiny" @click="showKey = !showKey">{{ showKey ? '隱藏' : '顯示' }}</button>
              <button class="btn-tiny" @click="copyKey">複製</button>
            </div>
          </div>
          <div class="info-row" v-if="project.gitlab_project_id">
            <span class="info-label">GitLab Project ID</span>
            <span>{{ project.gitlab_project_id }}</span>
          </div>
        </div>

        <h3 class="scans-title">掃描紀錄</h3>

        <div v-if="loadingScans" class="empty">載入中...</div>
        <div v-else-if="scans.length === 0" class="empty">尚無掃描紀錄，請上傳 SBOM 開始掃描</div>

        <div v-else class="scan-list">
          <div
            v-for="s in scans"
            :key="s.id"
            class="scan-row"
            @click="router.push({ name: 'scan', params: { id: project.id, scanId: s.id } })"
          >
            <div class="scan-info">
              <span class="scan-id">#{{ s.id }}</span>
              <span :class="['fmt-badge', s.sbom_format ?? 'unknown']">
                {{ fmtLabel(s.sbom_format) }}
              </span>
              <span class="scan-branch" v-if="s.branch">{{ s.branch }}</span>
              <span class="scan-commit" v-if="s.commit_sha">{{ s.commit_sha.slice(0, 8) }}</span>
            </div>
            <span class="scan-time">{{ formatDate(s.scanned_at) }}</span>
          </div>
        </div>
      </template>
    </main>

    <!-- Upload modal -->
    <div v-if="showUpload" class="modal-overlay" @click.self="!uploading && closeUpload()">
      <div class="modal">
        <h3>上傳 SBOM</h3>
        <form @submit.prevent="doUpload" novalidate>

          <!-- File picker -->
          <div class="field">
            <label>SBOM 檔案 (JSON) <span class="required">*</span></label>
            <div
              class="drop-zone"
              :class="{ 'drop-active': dragOver, invalid: errors.file }"
              @dragover.prevent="dragOver = true"
              @dragleave="dragOver = false"
              @drop.prevent="onDrop"
              @click="fileInput?.click()"
            >
              <template v-if="selectedFile">
                <span class="file-name">{{ selectedFile.name }}</span>
                <span class="file-size">{{ formatSize(selectedFile.size) }}</span>
              </template>
              <span v-else class="drop-hint">點擊或拖曳 .json 檔案至此</span>
            </div>
            <input ref="fileInput" type="file" accept=".json,application/json" style="display:none" @change="onFileChange" />
            <span v-if="errors.file" class="field-error">{{ errors.file }}</span>
          </div>

          <!-- Format selector -->
          <div class="field">
            <label>SBOM 格式</label>
            <div class="format-options">
              <label v-for="opt in formatOptions" :key="opt.value" class="radio-option">
                <input type="radio" v-model="uploadForm.format" :value="opt.value" :disabled="uploading" />
                <span class="radio-label">{{ opt.label }}</span>
                <span class="radio-desc">{{ opt.desc }}</span>
              </label>
            </div>
          </div>

          <!-- Optional fields -->
          <div class="field">
            <label>Branch <span class="optional">（選填）</span></label>
            <input v-model="uploadForm.branch" placeholder="main" :disabled="uploading" />
          </div>

          <div class="field">
            <label>Commit SHA <span class="optional">（選填）</span></label>
            <input
              v-model="uploadForm.commit"
              placeholder="abc1234..."
              :class="{ invalid: errors.commit }"
              @input="errors.commit = ''"
              :disabled="uploading"
            />
            <span v-if="errors.commit" class="field-error">{{ errors.commit }}</span>
          </div>

          <p v-if="apiError" class="api-error">{{ apiError }}</p>

          <div class="modal-actions">
            <button type="button" class="btn-ghost" @click="closeUpload" :disabled="uploading">取消</button>
            <button type="submit" class="btn-primary" :disabled="uploading || !selectedFile">
              <span v-if="uploading" class="spinner"></span>
              {{ uploading ? '上傳中...' : '上傳' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getProject, getScans, uploadSbom, type Project, type Scan } from '@/api'
import AppNavbar from '@/components/AppNavbar.vue'

const router = useRouter()
const route = useRoute()

const projectId = parseInt(route.params.id as string)

const project = ref<Project | null>(null)
const scans = ref<Scan[]>([])
const loadingProject = ref(true)
const loadingScans = ref(true)
const showKey = ref(false)

const showUpload = ref(false)
const uploading = ref(false)
const apiError = ref('')
const selectedFile = ref<File | null>(null)
const fileInput = ref<HTMLInputElement | null>(null)
const dragOver = ref(false)
const uploadForm = reactive({ branch: '', commit: '', format: 'auto' })
const errors = reactive({ file: '', commit: '' })

const formatOptions = [
  { value: 'auto', label: '自動偵測', desc: '由系統判斷 CycloneDX 或 SPDX' },
  { value: 'cyclonedx', label: 'CycloneDX', desc: 'bomFormat: CycloneDX，含 components[] 與 vulnerabilities[]' },
  { value: 'spdx', label: 'SPDX', desc: 'spdxVersion: SPDX-X.X，含 packages[]' },
]

onMounted(async () => {
  try {
    const [{ data: p }, { data: s }] = await Promise.all([
      getProject(projectId),
      getScans(projectId),
    ])
    project.value = p
    scans.value = s
  } catch (e: any) {
    if (e.response?.status === 404) {
      router.replace({ name: '404' })
      return
    }
  } finally {
    loadingProject.value = false
    loadingScans.value = false
  }
})

function openUpload() {
  showUpload.value = true
}

function closeUpload() {
  showUpload.value = false
  selectedFile.value = null
  uploadForm.branch = ''
  uploadForm.commit = ''
  uploadForm.format = 'auto'
  errors.file = ''
  errors.commit = ''
  apiError.value = ''
  if (fileInput.value) fileInput.value.value = ''
}

function onFileChange(e: Event) {
  setFile((e.target as HTMLInputElement).files?.[0] ?? null)
}

function onDrop(e: DragEvent) {
  dragOver.value = false
  setFile(e.dataTransfer?.files[0] ?? null)
}

function setFile(f: File | null) {
  errors.file = ''
  if (!f) return
  if (!f.name.toLowerCase().endsWith('.json')) {
    errors.file = '僅接受 .json 格式的檔案'
    return
  }
  if (f.size > 50 * 1024 * 1024) {
    errors.file = '檔案過大，上限為 50 MB'
    return
  }
  selectedFile.value = f
}

function validate(): boolean {
  let ok = true
  if (!selectedFile.value) {
    errors.file = '請選擇 SBOM 檔案'
    ok = false
  }
  const sha = uploadForm.commit.trim()
  if (sha && !/^[0-9a-fA-F]{7,40}$/.test(sha)) {
    errors.commit = 'Commit SHA 格式不正確（7–40 位十六進位字元）'
    ok = false
  }
  return ok
}

async function doUpload() {
  if (!validate() || !selectedFile.value) return
  uploading.value = true
  apiError.value = ''

  // 立刻清除表單檔案，防止重複送出
  const fileToUpload = selectedFile.value
  selectedFile.value = null
  if (fileInput.value) fileInput.value.value = ''

  try {
    const { data } = await uploadSbom(projectId, fileToUpload, {
      branch: uploadForm.branch.trim() || undefined,
      commit: uploadForm.commit.trim() || undefined,
      format: uploadForm.format !== 'auto' ? uploadForm.format : undefined,
    })
    closeUpload()
    router.push({ name: 'scan', params: { id: projectId, scanId: data.scan_id } })
  } catch (e: any) {
    selectedFile.value = fileToUpload  // 失敗時還原，讓使用者可以修正重試
    const detail = e.response?.data?.detail
    apiError.value = Array.isArray(detail)
      ? detail.map((d: any) => d.msg).join('、')
      : (detail ?? '上傳失敗，請確認檔案格式後重試')
  } finally {
    uploading.value = false
  }
}

async function copyKey() {
  if (project.value) await navigator.clipboard.writeText(project.value.api_key)
}

function fmtLabel(fmt: string | null): string {
  if (fmt === 'cyclonedx') return 'CycloneDX'
  if (fmt === 'spdx') return 'SPDX'
  return 'N/A'
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleString('zh-TW', {
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit',
  })
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

</script>

<style scoped>
.layout { min-height: 100vh; background: #0f172a; color: #f1f5f9; }

.content { max-width: 960px; margin: 40px auto; padding: 0 24px; }

.breadcrumb { font-size: 0.85rem; color: #64748b; margin-bottom: 24px; }
.breadcrumb a { color: #38bdf8; text-decoration: none; }
.breadcrumb a:hover { text-decoration: underline; }
.sep { margin: 0 8px; }

.section-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px; }
.section-header h2 { margin: 0; }

.info-card {
  background: #1e293b; border: 1px solid #334155; border-radius: 10px;
  padding: 16px 20px; margin-bottom: 32px;
}
.info-row { display: flex; align-items: center; gap: 16px; padding: 8px 0; }
.info-row + .info-row { border-top: 1px solid #0f172a; }
.info-label { color: #64748b; font-size: 0.82rem; min-width: 120px; }
.key-row { display: flex; align-items: center; gap: 10px; }
code { font-family: monospace; font-size: 0.85rem; color: #94a3b8; }
.btn-tiny {
  background: #334155; border: none; color: #94a3b8;
  padding: 3px 10px; border-radius: 4px; cursor: pointer; font-size: 0.78rem; transition: background 0.2s;
}
.btn-tiny:hover { background: #475569; color: #f1f5f9; }

.scans-title { margin: 0 0 12px; font-size: 1rem; }
.empty { color: #64748b; margin-top: 24px; text-align: center; }

.scan-list { display: flex; flex-direction: column; gap: 8px; }
.scan-row {
  display: flex; align-items: center; justify-content: space-between;
  background: #1e293b; border: 1px solid #334155; border-radius: 8px;
  padding: 14px 18px; cursor: pointer; transition: border-color 0.2s;
}
.scan-row:hover { border-color: #38bdf8; }
.scan-info { display: flex; align-items: center; gap: 10px; }
.scan-id { color: #64748b; font-size: 0.85rem; font-family: monospace; }
.fmt-badge {
  padding: 2px 9px; border-radius: 4px; font-size: 0.75rem; font-weight: 600; text-transform: uppercase;
}
.fmt-badge.cyclonedx { background: rgba(56,189,248,0.12); color: #38bdf8; }
.fmt-badge.spdx      { background: rgba(167,139,250,0.12); color: #a78bfa; }
.fmt-badge.unknown   { background: rgba(100,116,139,0.12); color: #64748b; }
.scan-branch { background: #0f172a; color: #38bdf8; padding: 2px 10px; border-radius: 20px; font-size: 0.8rem; }
.scan-commit { font-family: monospace; font-size: 0.82rem; color: #94a3b8; }
.scan-time { font-size: 0.82rem; color: #64748b; }

/* Modal */
.modal-overlay {
  position: fixed; inset: 0; background: rgba(0,0,0,0.6);
  display: flex; align-items: center; justify-content: center; z-index: 100;
}
.modal {
  background: #1e293b; border: 1px solid #334155;
  border-radius: 12px; padding: 28px; width: 460px; max-width: 90vw;
  max-height: 90vh; overflow-y: auto;
}
.modal h3 { margin: 0 0 20px; font-size: 1.1rem; }

.field { margin-bottom: 16px; }
.field > label { display: block; font-size: 0.85rem; color: #94a3b8; margin-bottom: 6px; }
.field input[type="text"], .field input:not([type]) {
  width: 100%; background: #0f172a; border: 1px solid #334155; border-radius: 6px;
  color: #f1f5f9; padding: 8px 12px; font-size: 0.9rem; box-sizing: border-box; transition: border-color 0.2s;
}
.field input:focus { outline: none; border-color: #38bdf8; }
.field input.invalid { border-color: #ef4444; }
.field input:disabled { opacity: 0.5; }
.field-error { display: block; font-size: 0.8rem; color: #ef4444; margin-top: 4px; }

/* Format radio group */
.format-options { display: flex; flex-direction: column; gap: 6px; }
.radio-option {
  display: flex; align-items: baseline; gap: 8px;
  padding: 8px 12px; border: 1px solid #334155; border-radius: 6px;
  cursor: pointer; transition: border-color 0.2s;
}
.radio-option:has(input:checked) { border-color: #38bdf8; background: rgba(56,189,248,0.05); }
.radio-option input[type="radio"] { accent-color: #38bdf8; margin: 0; flex-shrink: 0; }
.radio-label { font-size: 0.88rem; color: #f1f5f9; font-weight: 500; white-space: nowrap; }
.radio-desc { font-size: 0.78rem; color: #64748b; }

/* Drop zone */
.drop-zone {
  border: 2px dashed #334155; border-radius: 8px;
  padding: 28px 16px; text-align: center; cursor: pointer;
  transition: border-color 0.2s, background 0.2s;
  display: flex; flex-direction: column; align-items: center; gap: 4px;
}
.drop-zone:hover, .drop-zone.drop-active { border-color: #38bdf8; background: rgba(56,189,248,0.05); }
.drop-zone.invalid { border-color: #ef4444; }
.drop-hint { color: #64748b; font-size: 0.88rem; }
.file-name { color: #f1f5f9; font-size: 0.9rem; font-weight: 500; word-break: break-all; }
.file-size { color: #64748b; font-size: 0.8rem; }

.api-error { color: #ef4444; font-size: 0.85rem; margin: 0 0 8px; }
.modal-actions { display: flex; gap: 10px; justify-content: flex-end; margin-top: 8px; }

.required { color: #ef4444; }
.optional { color: #64748b; font-weight: 400; }

.btn-primary {
  display: flex; align-items: center; gap: 8px;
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

.spinner {
  width: 14px; height: 14px; border: 2px solid rgba(255,255,255,0.3);
  border-top-color: #fff; border-radius: 50%;
  animation: spin 0.7s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }
</style>
