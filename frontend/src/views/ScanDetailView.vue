<template>
  <div class="layout">
    <AppNavbar />

    <main class="content">
      <!-- Breadcrumb：顯示真實專案名稱 -->
      <div class="breadcrumb">
        <RouterLink to="/">專案</RouterLink>
        <span class="sep">›</span>
        <RouterLink :to="{ name: 'project', params: { id: projectId } }">
          {{ projectName ?? `專案 #${projectId}` }}
        </RouterLink>
        <span class="sep">›</span>
        <span>掃描 #{{ scanId }}</span>
      </div>

      <div v-if="loading" class="empty">載入中...</div>

      <template v-else>
        <!-- Scan meta row -->
        <div class="scan-meta">
          <span :class="['fmt-badge', scan?.sbom_format ?? 'unknown']">
            {{ fmtLabel(scan?.sbom_format) }}
          </span>
          <span v-if="scan?.branch" class="scan-branch">{{ scan.branch }}</span>
          <span v-if="scan?.commit_sha" class="scan-commit">{{ scan.commit_sha.slice(0, 8) }}</span>

          <!-- NVD enrichment indicator -->
          <span v-if="enriching" class="enriching">
            <span class="spinner-sm"></span>
            從 NVD 補全弱點等級中...
          </span>

          <!-- Export button -->
          <button class="btn-export" @click="doExport" :disabled="exporting">
            {{ exporting ? '匯出中...' : '↓ 匯出 Excel' }}
          </button>
        </div>

        <!-- Tabs -->
        <div class="tabs">
          <button class="tab" :class="{ active: tab === 'vulns' }" @click="tab = 'vulns'">
            弱點清單
            <span class="tab-badge vuln-badge">{{ vulns.length }}</span>
          </button>
          <button class="tab" :class="{ active: tab === 'sbom' }" @click="tab = 'sbom'">
            SBOM 套件清單
            <span class="tab-badge sbom-badge">{{ components.length }}</span>
          </button>
        </div>

        <!-- ── Vulnerabilities tab ── -->
        <div v-show="tab === 'vulns'">
          <div class="summary-chips">
            <span class="chip critical" :class="{ dim: counts.CRITICAL === 0 }">
              CRITICAL <strong>{{ counts.CRITICAL }}</strong>
            </span>
            <span class="chip high" :class="{ dim: counts.HIGH === 0 }">
              HIGH <strong>{{ counts.HIGH }}</strong>
            </span>
            <span class="chip medium" :class="{ dim: counts.MEDIUM === 0 }">
              MEDIUM <strong>{{ counts.MEDIUM }}</strong>
            </span>
            <span class="chip low" :class="{ dim: counts.LOW === 0 }">
              LOW <strong>{{ counts.LOW }}</strong>
            </span>
            <span v-if="counts.UNKNOWN > 0" class="chip unknown">
              等級未知 <strong>{{ counts.UNKNOWN }}</strong>
            </span>
          </div>

          <div v-if="vulns.length === 0" class="empty">此次掃描未發現弱點</div>

          <table v-else class="data-table">
            <colgroup>
              <col style="width:10%" />
              <col style="width:16%" />
              <col style="width:28%" />
              <col style="width:13%" />
              <col style="width:17%" />
              <col style="width:16%" />
            </colgroup>
            <thead>
              <tr>
                <th>嚴重程度</th>
                <th>CVE</th>
                <th>套件</th>
                <th>版本</th>
                <th>修復版本</th>
                <th>狀態</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="v in vulns" :key="v.id">
                <td>
                  <span :class="['sev-badge', (v.severity ?? 'unknown').toLowerCase()]">
                    {{ v.severity ?? '—' }}
                  </span>
                </td>
                <td>
                  <a class="cve-link" :href="`https://nvd.nist.gov/vuln/detail/${v.cve_id}`"
                    target="_blank" rel="noopener">{{ v.cve_id }}</a>
                </td>
                <td class="pkg">{{ v.package_name }}</td>
                <td class="mono">{{ v.package_version ?? '-' }}</td>
                <td class="mono">{{ v.fix_version ?? '-' }}</td>
                <td>
                  <select class="status-select" :value="v.status"
                    @change="changeStatus(v, ($event.target as HTMLSelectElement).value)">
                    <option value="open">open</option>
                    <option value="accepted">accepted</option>
                    <option value="false_positive">false_positive</option>
                    <option value="resolved">resolved</option>
                  </select>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- ── SBOM tab ── -->
        <div v-show="tab === 'sbom'">
          <div class="sbom-toolbar">
            <input v-model="search" class="search-input" placeholder="搜尋套件名稱或供應商..." />
            <span class="sbom-count">共 {{ filteredComponents.length }} 個套件</span>
          </div>

          <div v-if="components.length === 0" class="empty">此次掃描無套件資料</div>

          <table v-else class="data-table">
            <colgroup>
              <col style="width:24%" />
              <col style="width:12%" />
              <col style="width:22%" />
              <col style="width:9%" />
              <col style="width:33%" />
            </colgroup>
            <thead>
              <tr>
                <th>套件名稱</th>
                <th>版本</th>
                <th>供應商</th>
                <th>類型</th>
                <th>PURL</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(c, i) in filteredComponents" :key="i">
                <td class="pkg">{{ c.name }}</td>
                <td class="mono">{{ c.version ?? '-' }}</td>
                <td class="supplier">{{ c.supplier ?? '-' }}</td>
                <td>
                  <span v-if="c.type" class="type-badge">{{ c.type }}</span>
                  <span v-else class="mono">-</span>
                </td>
                <td class="purl-cell">
                  <span class="purl-text" :title="c.purl ?? ''">{{ c.purl ?? '-' }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  exportScanExcel,
  getComponents,
  getProject,
  getScan,
  getVulnerabilities,
  updateVulnStatus,
  type Component,
  type Scan,
  type Vulnerability,
} from '@/api'
import AppNavbar from '@/components/AppNavbar.vue'

const router = useRouter()
const route = useRoute()

const projectId = parseInt(route.params.id as string)
const scanId = parseInt(route.params.scanId as string)

const tab = ref<'vulns' | 'sbom'>('vulns')
const scan = ref<Scan | null>(null)
const projectName = ref<string | null>(null)
const vulns = ref<Vulnerability[]>([])
const components = ref<Component[]>([])
const loading = ref(true)
const search = ref('')
const exporting = ref(false)
const enriching = ref(false)

let pollTimer: ReturnType<typeof setTimeout> | null = null
let pollCount = 0
const MAX_POLLS = 24  // 24 × 5s = 2 minutes

const counts = computed(() => {
  const c: Record<string, number> = { CRITICAL: 0, HIGH: 0, MEDIUM: 0, LOW: 0, UNKNOWN: 0 }
  for (const v of vulns.value) {
    const s = v.severity?.toUpperCase()
    if (s && s in c) c[s]++
    else c.UNKNOWN++
  }
  return c
})

const filteredComponents = computed(() => {
  const q = search.value.trim().toLowerCase()
  if (!q) return components.value
  return components.value.filter(
    (c) =>
      c.name.toLowerCase().includes(q) ||
      (c.supplier ?? '').toLowerCase().includes(q) ||
      (c.purl ?? '').toLowerCase().includes(q),
  )
})

onMounted(async () => {
  try {
    const [{ data: s }, { data: v }, { data: c }, { data: p }] = await Promise.all([
      getScan(scanId),
      getVulnerabilities(scanId),
      getComponents(scanId),
      getProject(projectId),
    ])
    scan.value = s
    vulns.value = v
    components.value = c
    projectName.value = p.name
  } catch (e: any) {
    if (e.response?.status === 404) {
      router.replace({ name: '404' })
      return
    }
  } finally {
    loading.value = false
  }

  // 只有在後端尚未完成 NVD 補全時才輪詢，避免每次進頁面都重複查詢
  if (scan.value && !scan.value.nvd_enriched) {
    startPoll()
  }
})

onUnmounted(() => {
  if (pollTimer) clearTimeout(pollTimer)
})

function startPoll() {
  enriching.value = true
  pollCount = 0
  schedulePoll()
}

function schedulePoll() {
  pollTimer = setTimeout(async () => {
    pollCount++
    try {
      const [{ data: updatedScan }, { data: updatedVulns }] = await Promise.all([
        getScan(scanId),
        getVulnerabilities(scanId),
      ])
      scan.value = updatedScan
      vulns.value = updatedVulns
    } catch { /* ignore */ }

    if (!scan.value?.nvd_enriched && pollCount < MAX_POLLS) {
      schedulePoll()
    } else {
      enriching.value = false
    }
  }, 5000)
}

async function changeStatus(v: Vulnerability, status: string) {
  try {
    await updateVulnStatus(v.id, status)
    v.status = status
  } catch { /* select re-renders with old value */ }
}

async function doExport() {
  exporting.value = true
  try {
    const { data } = await exportScanExcel(scanId)
    const url = URL.createObjectURL(data as Blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `scan_${scanId}_sbom.xlsx`
    a.click()
    URL.revokeObjectURL(url)
  } finally {
    exporting.value = false
  }
}

function fmtLabel(fmt: string | null | undefined): string {
  if (fmt === 'cyclonedx') return 'CycloneDX'
  if (fmt === 'spdx') return 'SPDX'
  return 'Unknown'
}

</script>

<style scoped>
.layout { min-height: 100vh; background: #0f172a; color: #f1f5f9; }

.content { max-width: 1100px; margin: 40px auto; padding: 0 24px; }

.breadcrumb { font-size: 0.85rem; color: #64748b; margin-bottom: 16px; }
.breadcrumb a { color: #38bdf8; text-decoration: none; }
.breadcrumb a:hover { text-decoration: underline; }
.sep { margin: 0 8px; }

/* Scan meta row */
.scan-meta {
  display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 20px;
}
.fmt-badge {
  padding: 3px 10px; border-radius: 4px; font-size: 0.78rem; font-weight: 700; text-transform: uppercase;
}
.fmt-badge.cyclonedx { background: rgba(56,189,248,0.12); color: #38bdf8; }
.fmt-badge.spdx      { background: rgba(167,139,250,0.12); color: #a78bfa; }
.fmt-badge.unknown   { background: rgba(100,116,139,0.12); color: #64748b; }
.scan-branch { background: #1e293b; border: 1px solid #334155; color: #38bdf8; padding: 2px 10px; border-radius: 20px; font-size: 0.8rem; }
.scan-commit { font-family: monospace; font-size: 0.82rem; color: #64748b; }

.enriching { display: flex; align-items: center; gap: 6px; font-size: 0.82rem; color: #94a3b8; margin-left: auto; }
.spinner-sm {
  width: 12px; height: 12px; border: 2px solid #334155;
  border-top-color: #38bdf8; border-radius: 50%; animation: spin 0.8s linear infinite;
}

.btn-export {
  margin-left: auto; background: #1e293b; border: 1px solid #334155; color: #94a3b8;
  padding: 5px 14px; border-radius: 6px; cursor: pointer; font-size: 0.82rem; transition: all 0.2s;
  white-space: nowrap;
}
.btn-export:hover:not(:disabled) { border-color: #38bdf8; color: #38bdf8; }
.btn-export:disabled { opacity: 0.5; cursor: not-allowed; }

/* Tabs */
.tabs {
  display: flex; gap: 4px; border-bottom: 1px solid #334155; margin-bottom: 20px;
}
.tab {
  display: flex; align-items: center; gap: 8px;
  background: transparent; border: none; border-bottom: 2px solid transparent;
  color: #64748b; padding: 10px 16px; cursor: pointer;
  font-size: 0.9rem; margin-bottom: -1px; transition: all 0.2s;
}
.tab:hover { color: #94a3b8; }
.tab.active { color: #38bdf8; border-bottom-color: #38bdf8; }
.tab-badge { padding: 1px 8px; border-radius: 20px; font-size: 0.75rem; font-weight: 600; }
.vuln-badge { background: rgba(239,68,68,0.15); color: #ef4444; }
.sbom-badge { background: rgba(56,189,248,0.12); color: #38bdf8; }

/* Severity summary chips */
.summary-chips { display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }
.chip {
  padding: 4px 14px; border-radius: 20px; font-size: 0.82rem; font-weight: 500; transition: opacity 0.2s;
}
.chip.dim { opacity: 0.35; }
.chip strong { font-weight: 700; }
.chip.critical { background: rgba(239,68,68,0.15); color: #ef4444; }
.chip.high     { background: rgba(249,115,22,0.15); color: #f97316; }
.chip.medium   { background: rgba(234,179,8,0.15);  color: #eab308; }
.chip.low      { background: rgba(59,130,246,0.15); color: #3b82f6; }
.chip.unknown  { background: rgba(100,116,139,0.15); color: #94a3b8; }

/* SBOM toolbar */
.sbom-toolbar { display: flex; align-items: center; gap: 16px; margin-bottom: 16px; }
.search-input {
  flex: 1; max-width: 360px;
  background: #1e293b; border: 1px solid #334155; border-radius: 6px;
  color: #f1f5f9; padding: 7px 12px; font-size: 0.88rem; transition: border-color 0.2s;
}
.search-input:focus { outline: none; border-color: #38bdf8; }
.sbom-count { color: #64748b; font-size: 0.85rem; }

/* Table */
.data-table {
  width: 100%; border-collapse: collapse; table-layout: fixed;
  background: #1e293b; border-radius: 10px; overflow: hidden; border: 1px solid #334155;
}
.data-table th {
  text-align: left; padding: 11px 12px;
  font-size: 0.78rem; color: #64748b; text-transform: uppercase; letter-spacing: 0.05em;
  background: #0f172a; border-bottom: 1px solid #334155;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.data-table td {
  padding: 10px 12px; border-bottom: 1px solid #1e293b; font-size: 0.875rem;
  word-break: break-word; overflow-wrap: break-word; vertical-align: top;
}
.data-table tr:last-child td { border-bottom: none; }
.data-table tr:hover td { background: rgba(255,255,255,0.02); }

.sev-badge { padding: 2px 10px; border-radius: 4px; font-size: 0.78rem; font-weight: 700; white-space: nowrap; }
.sev-badge.critical { background: rgba(239,68,68,0.15); color: #ef4444; }
.sev-badge.high     { background: rgba(249,115,22,0.15); color: #f97316; }
.sev-badge.medium   { background: rgba(234,179,8,0.15);  color: #eab308; }
.sev-badge.low      { background: rgba(59,130,246,0.15); color: #3b82f6; }
.sev-badge.unknown  { background: rgba(100,116,139,0.15); color: #64748b; }

.cve-link { color: #38bdf8; text-decoration: none; font-family: monospace; font-size: 0.82rem; }
.cve-link:hover { text-decoration: underline; }
.pkg      { color: #f1f5f9; }
.supplier { color: #94a3b8; font-size: 0.85rem; }
.mono     { font-family: monospace; font-size: 0.82rem; color: #94a3b8; }

.type-badge { background: #0f172a; color: #64748b; padding: 2px 8px; border-radius: 4px; font-size: 0.78rem; white-space: nowrap; }

/* PURL 很長且非關鍵，才用 ellipsis；其他欄位換行顯示完整內容 */
.purl-text {
  font-family: monospace; font-size: 0.78rem; color: #475569;
  display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}

.status-select {
  background: #0f172a; border: 1px solid #334155; color: #f1f5f9;
  padding: 4px 6px; border-radius: 4px; font-size: 0.82rem; cursor: pointer;
  width: 100%; transition: border-color 0.2s;
}
.status-select:focus { outline: none; border-color: #38bdf8; }

.empty { color: #64748b; margin-top: 40px; text-align: center; }

@keyframes spin { to { transform: rotate(360deg); } }
</style>
