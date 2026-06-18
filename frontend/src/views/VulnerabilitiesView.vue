<template>
  <div class="layout">
    <AppNavbar />

    <main class="content">
      <h2 class="page-title">弱點清單</h2>

      <!-- 統計 chips -->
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
          未知 <strong>{{ counts.UNKNOWN }}</strong>
        </span>
      </div>

      <!-- 篩選列 -->
      <div class="filters">
        <div class="filter-group">
          <label>嚴重程度</label>
          <select v-model="filterSeverity" @change="load">
            <option value="">全部</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="LOW">LOW</option>
          </select>
        </div>
        <div class="filter-group">
          <label>狀態</label>
          <select v-model="filterStatus" @change="load">
            <option value="">全部</option>
            <option value="open">open</option>
            <option value="accepted">accepted</option>
            <option value="false_positive">false_positive</option>
            <option value="resolved">resolved</option>
          </select>
        </div>
        <div class="filter-group search-group">
          <label>搜尋</label>
          <input v-model="search" placeholder="CVE ID、套件名稱、專案..." class="search-input" />
        </div>
        <span class="result-count">共 {{ filtered.length }} 筆</span>
      </div>

      <div v-if="loading" class="empty">載入中...</div>

      <div v-else-if="filtered.length === 0" class="empty">
        {{ vulns.length === 0 ? '目前沒有弱點紀錄' : '無符合條件的弱點' }}
      </div>

      <table v-else class="data-table">
        <colgroup>
          <col style="width:9%" />
          <col style="width:14%" />
          <col style="width:18%" />
          <col style="width:9%" />
          <col style="width:10%" />
          <col style="width:16%" />
          <col style="width:13%" />
          <col style="width:11%" />
        </colgroup>
        <thead>
          <tr>
            <th>嚴重程度</th>
            <th>CVE</th>
            <th>套件</th>
            <th>版本</th>
            <th>修復版本</th>
            <th>專案</th>
            <th>掃描時間</th>
            <th>狀態</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="v in filtered" :key="v.id">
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
              <RouterLink
                class="project-link"
                :to="{ name: 'scan', params: { id: v.project_id, scanId: v.scan_result_id } }"
              >{{ v.project_name }}</RouterLink>
            </td>
            <td class="scan-time">{{ formatDate(v.scanned_at) }}</td>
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
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { getAllVulnerabilities, updateVulnStatus, type VulnerabilityGlobal } from '@/api'
import AppNavbar from '@/components/AppNavbar.vue'

const vulns = ref<VulnerabilityGlobal[]>([])
const loading = ref(true)
const filterSeverity = ref('')
const filterStatus = ref('')
const search = ref('')

const counts = computed(() => {
  const c: Record<string, number> = { CRITICAL: 0, HIGH: 0, MEDIUM: 0, LOW: 0, UNKNOWN: 0 }
  for (const v of vulns.value) {
    const s = v.severity?.toUpperCase()
    if (s && s in c) c[s]++
    else c.UNKNOWN++
  }
  return c
})

const filtered = computed(() => {
  const q = search.value.trim().toLowerCase()
  return vulns.value.filter((v) => {
    if (!q) return true
    return (
      v.cve_id.toLowerCase().includes(q) ||
      v.package_name.toLowerCase().includes(q) ||
      v.project_name.toLowerCase().includes(q)
    )
  })
})

onMounted(() => load())

async function load() {
  loading.value = true
  try {
    const params: Record<string, string> = {}
    if (filterSeverity.value) params.severity = filterSeverity.value
    if (filterStatus.value) params.status = filterStatus.value
    const { data } = await getAllVulnerabilities(params)
    vulns.value = data
  } finally {
    loading.value = false
  }
}

async function changeStatus(v: VulnerabilityGlobal, status: string) {
  try {
    await updateVulnStatus(v.id, status)
    v.status = status
  } catch { /* silently ignore — select re-renders with old value */ }
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleString('zh-TW', {
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit',
  })
}

</script>

<style scoped>
.layout { min-height: 100vh; background: #0f172a; color: #f1f5f9; }

.content { max-width: 1200px; margin: 40px auto; padding: 0 24px; }

.page-title { margin: 0 0 20px; font-size: 1.4rem; }

/* Summary chips */
.summary-chips { display: flex; gap: 8px; margin-bottom: 24px; flex-wrap: wrap; }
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

/* Filters */
.filters {
  display: flex; align-items: flex-end; gap: 16px; margin-bottom: 20px; flex-wrap: wrap;
}
.filter-group { display: flex; flex-direction: column; gap: 4px; }
.filter-group label { font-size: 0.78rem; color: #64748b; }
.filter-group select {
  background: #1e293b; border: 1px solid #334155; border-radius: 6px;
  color: #f1f5f9; padding: 7px 10px; font-size: 0.85rem; cursor: pointer; transition: border-color 0.2s;
}
.filter-group select:focus { outline: none; border-color: #38bdf8; }
.search-group { flex: 1; min-width: 200px; }
.search-input {
  width: 100%; background: #1e293b; border: 1px solid #334155; border-radius: 6px;
  color: #f1f5f9; padding: 7px 12px; font-size: 0.85rem; box-sizing: border-box; transition: border-color 0.2s;
}
.search-input:focus { outline: none; border-color: #38bdf8; }
.result-count { font-size: 0.82rem; color: #64748b; align-self: flex-end; white-space: nowrap; }

/* Table */
.data-table {
  width: 100%; border-collapse: collapse; table-layout: fixed;
  background: #1e293b; border-radius: 10px; overflow: hidden; border: 1px solid #334155;
}
.data-table th {
  text-align: left; padding: 11px 10px;
  font-size: 0.78rem; color: #64748b; text-transform: uppercase; letter-spacing: 0.05em;
  background: #0f172a; border-bottom: 1px solid #334155;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.data-table td {
  padding: 10px 10px; border-bottom: 1px solid #1e293b; font-size: 0.875rem;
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
.pkg  { color: #f1f5f9; }
.mono { font-family: monospace; font-size: 0.82rem; color: #94a3b8; }
.project-link { color: #a78bfa; text-decoration: none; font-size: 0.85rem; }
.project-link:hover { text-decoration: underline; }
.scan-time { font-size: 0.82rem; color: #64748b; white-space: nowrap; }

.status-select {
  background: #0f172a; border: 1px solid #334155; color: #f1f5f9;
  padding: 4px 6px; border-radius: 4px; font-size: 0.82rem; cursor: pointer;
  width: 100%; transition: border-color 0.2s;
}
.status-select:focus { outline: none; border-color: #38bdf8; }

.empty { color: #64748b; margin-top: 40px; text-align: center; }
</style>
