import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (res) => res,
  (error) => {
    // 登入/認證端點本身的 401 不做重導，交給呼叫端處理
    const url: string = error.config?.url ?? ''
    const isAuthEndpoint = url.startsWith('/auth/')
    if (error.response?.status === 401 && !isAuthEndpoint) {
      localStorage.removeItem('token')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  },
)

export default api

// --- Types ---

export interface Project {
  id: number
  gitlab_project_id: number | null
  name: string
  api_key: string
  owner_id: number
}

export interface Scan {
  id: number
  project_id: number
  commit_sha: string | null
  branch: string | null
  sbom_format: string | null
  nvd_enriched: boolean
  scanned_at: string
}

export interface VulnerabilityGlobal {
  id: number
  scan_result_id: number
  project_id: number
  project_name: string
  cve_id: string
  package_name: string
  package_version: string | null
  severity: string | null
  fix_version: string | null
  status: string
  updated_at: string
  scanned_at: string
}

export interface Component {
  name: string
  version: string | null
  supplier: string | null
  purl: string | null
  type: string | null
}

export interface Vulnerability {
  id: number
  scan_result_id: number
  cve_id: string
  package_name: string
  package_version: string | null
  severity: string | null
  fix_version: string | null
  status: string
  updated_at: string
}

export interface Member {
  user_id: number
  username: string
  role: string
  added_at: string
}

// --- Project API ---

export const getProjects = () => api.get<Project[]>('/api/projects')

export const createProject = (name: string, gitlab_project_id?: number | null) =>
  api.post<Project>('/api/projects', { name, gitlab_project_id: gitlab_project_id ?? null })

export const getProject = (id: number) => api.get<Project>(`/api/projects/${id}`)

export const getMembers = (projectId: number) =>
  api.get<Member[]>(`/api/projects/${projectId}/members`)

export const addMember = (projectId: number, username: string) =>
  api.post<Member>(`/api/projects/${projectId}/members`, { username })

export const removeMember = (projectId: number, userId: number) =>
  api.delete(`/api/projects/${projectId}/members/${userId}`)

// --- Scan API ---

export const getScans = (projectId: number) =>
  api.get<Scan[]>(`/api/projects/${projectId}/scans`)

export const getScan = (scanId: number) =>
  api.get<Scan>(`/api/scans/${scanId}`)

export const uploadSbom = (
  projectId: number,
  file: File,
  options?: { branch?: string; commit?: string; format?: string },
) => {
  const form = new FormData()
  form.append('bom', file)
  if (options?.branch) form.append('branch', options.branch)
  if (options?.commit) form.append('commit', options.commit)
  if (options?.format) form.append('format', options.format)
  return api.post<{ scan_id: number; format: string; vulnerabilities_found: number }>(
    `/api/projects/${projectId}/scans/upload`,
    form,
    { headers: { 'Content-Type': 'multipart/form-data' } },
  )
}

// --- Vulnerability API ---

export const getComponents = (scanId: number) =>
  api.get<Component[]>(`/api/scans/${scanId}/components`)

export const getVulnerabilities = (scanId: number) =>
  api.get<Vulnerability[]>(`/api/scans/${scanId}/vulnerabilities`)

export const updateVulnStatus = (vulnId: number, status: string) =>
  api.patch(`/api/vulnerabilities/${vulnId}`, { status })

export const exportScanExcel = (scanId: number) =>
  api.get(`/api/scans/${scanId}/export/excel`, { responseType: 'blob' })

export const getAllVulnerabilities = (params?: { severity?: string; status?: string }) =>
  api.get<VulnerabilityGlobal[]>('/api/vulnerabilities', { params })
