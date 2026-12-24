import { useState, useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Plus, FolderGit2, Folder, Sparkles, Search } from 'lucide-react'
import { api } from '../services/api'
import { useDebouncedSearch } from '../hooks/useDebounce'

interface Project {
  id: string
  name: string
  slug: string
  description: string | null
  language: string | null
  framework: string | null
  is_archived: boolean
  created_at: string
  updated_at: string
  workspace_id: string
}

interface Workspace {
  id: string
  name: string
  slug: string
  organization_id: string
}

export function ProjectsListPage() {
  const navigate = useNavigate()
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [selectedWorkspace, setSelectedWorkspace] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [showCreateDialog, setShowCreateDialog] = useState(false)
  const [newProject, setNewProject] = useState({ name: '', slug: '', description: '' })
  const [creating, setCreating] = useState(false)
  const [projects, setProjects] = useState<Project[]>([])

  // Debounced search
  const { debouncedQuery: debouncedSearch, setQuery: setSearchState } = useDebouncedSearch(
    (query) => setSearch(query),
    300
  )

  useEffect(() => {
    loadData()
  }, [])

  const loadData = async () => {
    try {
      setLoading(true)
      const wsList = await api.request('GET', '/workspaces') as Workspace[]
      setWorkspaces(wsList)
      if (wsList.length > 0) {
        setSelectedWorkspace(wsList[0].id)
      }
      setError(null)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load workspaces')
    } finally {
      setLoading(false)
    }
  }

  const fetchProjects = async () => {
    if (!selectedWorkspace) return
    try {
      const data = await api.getProjects(selectedWorkspace)
      setProjects(data)
      setSearch('')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load projects')
    }
  }

  useEffect(() => {
    fetchProjects()
  }, [selectedWorkspace])

  const filteredProjects = projects.filter((p) =>
    p.name.toLowerCase().includes(debouncedSearch.toLowerCase()) ||
    p.description?.toLowerCase().includes(debouncedSearch.toLowerCase())
  )

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedWorkspace) return

    try {
      setCreating(true)
      const project = await api.createProject(selectedWorkspace, newProject)
      navigate(`/projects/${project.id}`)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to create project')
    } finally {
      setCreating(false)
    }
  }

  const handleCreateSampleProject = async () => {
    if (!selectedWorkspace) return

    try {
      setCreating(true)
      const project = await api.createSampleProject(selectedWorkspace)
      navigate(`/projects/${project.id}`)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to create sample project')
    } finally {
      setCreating(false)
    }
  }

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-dark-text">Projects</h1>
          <p className="text-dark-textSecondary mt-1">Manage your projects</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleCreateSampleProject}
            className="btn-secondary"
            disabled={!selectedWorkspace || creating}
          >
            <Sparkles className="h-4 w-4" />
            Sample Project
          </button>
          <button
            onClick={() => setShowCreateDialog(true)}
            className="btn-primary"
            disabled={!selectedWorkspace}
          >
            <Plus className="h-4 w-4" />
            New Project
          </button>
        </div>
      </div>

      {workspaces.length > 1 && (
        <div className="panel">
          <div className="panel-body flex items-center gap-3">
            <Folder className="h-5 w-5 text-dark-textMuted" />
            <label className="text-sm font-medium text-dark-textMuted">Workspace</label>
            <select
              value={selectedWorkspace || ''}
              onChange={(e) => setSelectedWorkspace(e.target.value)}
              className="input w-auto max-w-xs"
            >
              {workspaces.map((ws) => (
                <option key={ws.id} value={ws.id}>{ws.name}</option>
              ))}
            </select>
          </div>
        </div>
      )}

      <div className="panel">
        <div className="panel-body">
          <div className="flex items-center gap-3">
            <div className="relative flex-1 max-w-md">
              <div className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-dark-textMuted">
                <Search className="h-4 w-4" />
              </div>
              <input
                type="search"
                placeholder="Search projects..."
                value={search}
                onChange={(e) => setSearchState(e.target.value)}
                className="input w-full pl-10"
              />
            </div>
          </div>

          {!selectedWorkspace ? (
            <div className="text-center py-12 text-dark-textMuted">
              Select a workspace to view projects
            </div>
          ) : loading ? (
            <div className="space-y-4 py-4">
              {Array.from({ length: 3 }).map((_, i) => (
                <div key={i} className="flex items-center gap-4 p-3">
                  <div className="p-2 bg-primary-500/10 rounded-lg text-primary-400 h-5 w-5" />
                  <div className="flex-1 space-y-2">
                    <div className="h-4 w-1/3 bg-dark-bgTertiary rounded animate-pulse" />
                    <div className="h-3 w-2/3 bg-dark-bgTertiary rounded animate-pulse" />
                  </div>
                </div>
              ))}
            </div>
          ) : error ? (
            <div className="text-center py-12 text-dark-textMuted">{error}</div>
          ) : filteredProjects.length === 0 ? (
            <div className="text-center py-12">
              <FolderGit2 className="h-12 w-12 text-dark-textMuted mx-auto mb-4" />
              <h3 className="text-lg font-medium text-dark-text">No projects yet</h3>
              <p className="text-dark-textMuted mt-1">Create your first project to get started</p>
              <button
                onClick={() => setShowCreateDialog(true)}
                className="btn-primary mt-4"
                disabled={!selectedWorkspace}
              >
                <Plus className="h-4 w-4" />
                Create Project
              </button>
            </div>
          ) : (
            <div className="space-y-2 mt-4">
              {filteredProjects.map((project) => (
                <Link
                  key={project.id}
                  to={`/projects/${project.id}`}
                  className="flex items-center justify-between p-3 rounded-lg hover:bg-dark-bgTertiary transition-colors duration-150 ease-out"
                >
                  <div className="flex items-center gap-4">
                    <div className="p-2 bg-primary-500/10 rounded-lg text-primary-400">
                      <FolderGit2 className="h-5 w-5" />
                    </div>
                    <div>
                      <p className="font-medium text-dark-text">{project.name}</p>
                      <p className="text-sm text-dark-textMuted">{project.description || 'No description'}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 text-sm text-dark-textMuted">
                    {project.language && <span>{project.language}</span>}
                    {project.framework && <span>• {project.framework}</span>}
                    <span>{new Date(project.updated_at).toLocaleDateString()}</span>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>

      {showCreateDialog && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-dark-bgSecondary rounded-xl p-6 w-full max-w-md mx-4">
            <h2 className="text-xl font-bold text-dark-text mb-4">Create New Project</h2>
            <form onSubmit={handleCreateProject}>
              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-dark-text mb-1">Name</label>
                  <input
                    type="text"
                    value={newProject.name}
                    onChange={(e) => setNewProject({ ...newProject, name: e.target.value })}
                    className="input w-full"
                    placeholder="My Awesome Project"
                    required
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-dark-text mb-1">Slug (URL)</label>
                  <input
                    type="text"
                    value={newProject.slug}
                    onChange={(e) => setNewProject({ ...newProject, slug: e.target.value.toLowerCase().replace(/\s+/g, '-') })}
                    className="input w-full"
                    placeholder="my-awesome-project"
                    required
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-dark-text mb-1">Description (optional)</label>
                  <textarea
                    value={newProject.description}
                    onChange={(e) => setNewProject({ ...newProject, description: e.target.value })}
                    className="input w-full"
                    placeholder="What's this project about?"
                    rows={3}
                  />
                </div>
              </div>
              <div className="flex justify-end gap-3 mt-6">
                <button
                  type="button"
                  onClick={() => setShowCreateDialog(false)}
                  className="btn-secondary"
                  disabled={creating}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn-primary"
                  disabled={creating || !newProject.name || !newProject.slug}
                >
                  {creating ? 'Creating...' : 'Create Project'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
