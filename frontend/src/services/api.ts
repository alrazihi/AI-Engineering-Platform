import axios, { AxiosInstance, InternalAxiosRequestConfig } from 'axios'

export interface FileTreeItem {
  name: string
  path: string
  type: 'file' | 'directory'
  size?: number
  children?: FileTreeItem[]
}

export interface SearchResult {
  path: string
  name: string
  type: 'file'
  size: number
  filename_match: boolean
  content_match: boolean
  matches: Array<{ line_number: number; content: string }>
}

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8003/api/v1'

class ApiService {
  private client: AxiosInstance

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
      },
      withCredentials: true,
    })

    // Request interceptor to add auth token
    this.client.interceptors.request.use(
      (config: InternalAxiosRequestConfig) => {
        const token = localStorage.getItem('access_token')
        if (token && config.headers) {
          config.headers.Authorization = `Bearer ${token}`
        }
        return config
      },
      (error) => Promise.reject(error)
    )

    // Response interceptor for token refresh
    this.client.interceptors.response.use(
      (response) => response,
      async (error) => {
        const originalRequest = error.config

        if (error.response?.status === 401 && !originalRequest._retry) {
          originalRequest._retry = true

          try {
            const refreshToken = localStorage.getItem('refresh_token')
            if (refreshToken) {
              const response = await axios.post(
                `${API_BASE_URL}/auth/refresh`,
                { refresh_token: refreshToken },
                { withCredentials: true }
              )

              const { access_token, refresh_token } = response.data
              localStorage.setItem('access_token', access_token)
              if (refresh_token) {
                localStorage.setItem('refresh_token', refresh_token)
              }

              originalRequest.headers.Authorization = `Bearer ${access_token}`
              return this.client(originalRequest)
            }
          } catch (refreshError) {
            // Refresh failed, redirect to login
            localStorage.removeItem('access_token')
            localStorage.removeItem('refresh_token')
            window.location.href = '/login'
            return Promise.reject(refreshError)
          }
        }

        return Promise.reject(error)
      }
    )
  }

  // Auth
  async login(email: string, password: string, rememberMe = false) {
    const response = await this.client.post('/auth/login', { email, password, remember_me: rememberMe })
    return response.data
  }

  async register(data: { email: string; username: string; password: string; full_name?: string }) {
    const response = await this.client.post('/auth/register', data)
    return response.data
  }

  async logout() {
    const response = await this.client.post('/auth/logout')
    return response.data
  }

  async getCurrentUser() {
    const response = await this.client.get('/users/me')
    return response.data
  }

  // Organizations
  async getOrganizations() {
    const response = await this.client.get('/organizations')
    return response.data
  }

  async createOrganization(data: { name: string; slug: string; description?: string }) {
    const response = await this.client.post('/organizations', data)
    return response.data
  }

  // Workspaces
  async getWorkspaces() {
    const response = await this.client.get('/workspaces')
    return response.data
  }

  async createWorkspace(organizationId: string, data: { name: string; slug: string; description?: string }) {
    const response = await this.client.post(`/organizations/${organizationId}/workspaces`, data)
    return response.data
  }

  // Projects
  async getProjects(workspaceId: string) {
    const response = await this.client.get('/projects', { params: { workspace_id: workspaceId } })
    return response.data
  }

  async createProject(workspaceId: string, data: { name: string; slug: string; description?: string }) {
    const response = await this.client.post('/projects', data, { params: { workspace_id: workspaceId } })
    return response.data
  }

  async createSampleProject(workspaceId: string) {
    const response = await this.client.post('/projects/sample', null, { params: { workspace_id: workspaceId } })
    return response.data
  }

  async getProject(projectId: string) {
    const response = await this.client.get(`/projects/${projectId}`)
    return response.data
  }

  // Generic request method
  async request<T>(method: string, url: string, data?: unknown, params?: Record<string, any>): Promise<T> {
    const response = await this.client.request({ method, url, data, params })
    return response.data
  }

  // Files
  async getFileTree(projectId: string): Promise<{ tree: FileTreeItem[] }> {
    return this.request('GET', `/projects/${projectId}/files/tree`)
  }

  async getFileContent(projectId: string, path: string): Promise<{ content: string; language: string; size: number; lines: number }> {
    return this.request('GET', `/projects/${projectId}/files/content`, undefined, { path })
  }

  async saveFileContent(projectId: string, path: string, content: string): Promise<{ path: string; size: number; lines: number; message: string }> {
    return this.request('PUT', `/projects/${projectId}/files/content`, { path, content })
  }

  async createFile(projectId: string, path: string, content: string = ''): Promise<{ path: string; size: number; lines: number; message: string }> {
    return this.request('POST', `/projects/${projectId}/files/create`, { path, content })
  }

  async deleteFile(projectId: string, path: string): Promise<{ message: string }> {
    return this.request('DELETE', `/projects/${projectId}/files/delete`, undefined, { path })
  }

  // Admin / Model Providers (organization-scoped; admin or owner)
  async getProviders(organizationId: string): Promise<any[]> {
    const response = await this.client.get(`/admin/organizations/${organizationId}/providers`)
    return response.data
  }

  async createProvider(organizationId: string, data: any): Promise<any> {
    const response = await this.client.post(`/admin/organizations/${organizationId}/providers`, data)
    return response.data
  }

  async updateProvider(organizationId: string, providerId: string, data: any): Promise<any> {
    const response = await this.client.patch(`/admin/organizations/${organizationId}/providers/${providerId}`, data)
    return response.data
  }

  async deleteProvider(organizationId: string, providerId: string): Promise<void> {
    await this.client.delete(`/admin/organizations/${organizationId}/providers/${providerId}`)
  }

  // Admin / Organization settings
  async getOrganizationSettings(organizationId: string): Promise<any> {
    const response = await this.client.get(`/admin/organizations/${organizationId}/settings`)
    return response.data
  }

  async updateOrganizationSettings(organizationId: string, data: any): Promise<any> {
    const response = await this.client.patch(`/admin/organizations/${organizationId}/settings`, data)
    return response.data
  }

  // Admin / System-wide (super admin)
  async listAllProviders(): Promise<any[]> {
    const response = await this.client.get(`/admin/system/providers`)
    return response.data
  }

  async getSystemStatus(): Promise<any> {
    const response = await this.client.get(`/admin/system/status`)
    return response.data
  }

  async searchFiles(projectId: string, query: string, options?: { fileType?: string; limit?: number }): Promise<{ results: SearchResult[]; total: number }> {
    const params: Record<string, any> = { q: query }
    if (options?.fileType) params.file_type = options.fileType
    if (options?.limit) params.limit = options.limit
    return this.request('GET', `/projects/${projectId}/files/search`, undefined, params)
  }

  // Indexing
  async syncRepository(projectId: string, repositoryId: string): Promise<{ status: string; message: string }> {
    return this.request('POST', `/indexing/projects/${projectId}/repositories/${repositoryId}/sync`)
  }

  async indexRepository(projectId: string, repositoryId: string): Promise<{ status: string; files_processed: number; symbols_extracted: number; errors: string[] }> {
    return this.request('POST', `/indexing/projects/${projectId}/repositories/${repositoryId}/index`)
  }

  async listIndexedFiles(projectId: string, repositoryId?: string, path?: string, limit?: number): Promise<{ items: any[]; has_more: boolean }> {
    const params: Record<string, any> = {}
    if (repositoryId) params.repository_id = repositoryId
    if (path) params.path = path
    if (limit) params.limit = limit
    return this.request('GET', `/indexing/projects/${projectId}/files`, undefined, params)
  }

  async searchSymbols(projectId: string, query: string, kind?: string, repositoryId?: string, limit?: number): Promise<{ items: any[] }> {
    const params: Record<string, any> = { q: query }
    if (kind) params.kind = kind
    if (repositoryId) params.repository_id = repositoryId
    if (limit) params.limit = limit
    return this.request('GET', `/indexing/projects/${projectId}/symbols`, undefined, params)
  }

  async semanticSearch(projectId: string, query: string, repositoryId?: string, limit?: number): Promise<{ items: any[] }> {
    const params: Record<string, any> = { query }
    if (repositoryId) params.repository_id = repositoryId
    if (limit) params.limit = limit
    return this.request('POST', `/indexing/projects/${projectId}/search`, params)
  }

  async createIndexingJob(projectId: string, repositoryId?: string): Promise<{ job_id: string; status: string; job_type: string; repository_id: string | null }> {
    const params: Record<string, any> = {}
    if (repositoryId) params.repository_id = repositoryId
    return this.request('POST', `/indexing/projects/${projectId}/index/jobs`, undefined, params)
  }

  async getIndexingJob(projectId: string, jobId: string): Promise<any> {
    return this.request('GET', `/indexing/projects/${projectId}/index/jobs/${jobId}`)
  }

  async listIndexingJobs(projectId: string, limit?: number): Promise<{ items: any[] }> {
    const params: Record<string, any> = {}
    if (limit) params.limit = limit
    return this.request('GET', `/indexing/projects/${projectId}/index/jobs`, undefined, params)
  }

  async cancelIndexingJob(projectId: string, jobId: string): Promise<{ status: string; message: string }> {
    return this.request('POST', `/indexing/projects/${projectId}/index/jobs/${jobId}/cancel`)
  }

  async getProjectContext(projectId: string): Promise<any> {
    return this.request('GET', `/indexing/projects/${projectId}/context`)
  }

  async upsertProjectContext(projectId: string, data: any): Promise<any> {
    return this.request('POST', `/indexing/projects/${projectId}/context`, data)
  }

  // File operations
  async renameFile(projectId: string, oldPath: string, newPath: string): Promise<{ old_path: string; new_path: string; message: string }> {
    return this.request('POST', `/projects/${projectId}/files/rename`, { old_path: oldPath, new_path: newPath })
  }

  async createFolder(projectId: string, path: string): Promise<{ path: string; message: string }> {
    return this.request('POST', `/projects/${projectId}/files/mkdir`, { path })
  }

  // Git
  async getGitStatus(projectId: string): Promise<any> {
    return this.request('GET', `/git/projects/${projectId}/status`)
  }

  async getGitDiff(projectId: string, staged: boolean = false, file?: string): Promise<any> {
    const params: Record<string, any> = { staged }
    if (file) params.file = file
    return this.request('GET', `/git/projects/${projectId}/diff`, undefined, params)
  }

  async commit(projectId: string, message: string, files?: string[], amend: boolean = false, signoff: boolean = false): Promise<any> {
    return this.request('POST', `/git/projects/${projectId}/commit`, { message, files, amend, signoff })
  }

  async push(projectId: string, remote: string = 'origin', branch?: string, force: boolean = false, tags: boolean = false): Promise<any> {
    return this.request('POST', `/git/projects/${projectId}/push`, { remote, branch, force, tags })
  }

  async pull(projectId: string, remote: string = 'origin', branch?: string, rebase: boolean = false): Promise<any> {
    return this.request('POST', `/git/projects/${projectId}/pull`, { remote, branch, rebase })
  }

  async getBranches(projectId: string): Promise<any[]> {
    return this.request('GET', `/git/projects/${projectId}/branches`)
  }

  async getCommits(projectId: string, branch?: string, path?: string, limit: number = 50): Promise<any[]> {
    const params: Record<string, any> = { limit }
    if (branch) params.branch = branch
    if (path) params.path = path
    return this.request('GET', `/git/projects/${projectId}/commits`, undefined, params)
  }

  async stageFiles(projectId: string, files: string[]): Promise<any> {
    return this.request('POST', `/git/projects/${projectId}/stage`, { files })
  }

  async unstageFiles(projectId: string, files: string[]): Promise<any> {
    return this.request('POST', `/git/projects/${projectId}/unstage`, { files })
  }

  async checkoutBranch(projectId: string, branch: string, createNew: boolean = false): Promise<any> {
    return this.request('POST', `/git/projects/${projectId}/checkout`, { branch, create_new: createNew })
  }

  async revertCommit(projectId: string, sha: string): Promise<any> {
    return this.request('POST', `/git/projects/${projectId}/revert`, { sha })
  }

  getClient() {
    return this.client
  }
}

export const api = new ApiService()