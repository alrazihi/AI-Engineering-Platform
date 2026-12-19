import { useState, useEffect } from 'react'
import { FolderGit2, Info, Plus, X } from 'lucide-react'
import { api } from '../services/api'
import { SkeletonPanel } from '../components/Skeleton'

interface Repository {
  id: string
  name: string
  slug: string
  provider: string
  url: string | null
  default_branch: string
  sync_status: string
  commit_count: number
  file_count: number
  description: string | null
}

interface Project {
  id: string
  name: string
  slug: string
}

export function RepositoriesPage() {
  const [repositories, setRepositories] = useState<Repository[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [projects, setProjects] = useState<Project[]>([])
  const [showCreateDialog, setShowCreateDialog] = useState(false)
  const [newRepo, setNewRepo] = useState({
    project_id: '',
    name: '',
    provider: 'github',
    url: '',
    description: '',
  })
  const [creating, setCreating] = useState(false)

  useEffect(() => {
    loadData()
  }, [])

  const loadData = async () => {
    try {
      setLoading(true)
      const [repos, workspaces] = await Promise.all([
        api.request('GET', '/repositories') as Promise<Repository[]>,
        api.request('GET', '/workspaces') as Promise<any[]>,
      ])
      setRepositories(repos || [])
      // Load projects from first workspace so repository can be linked to one
      let projectList: Project[] = []
      if (workspaces && workspaces.length > 0) {
        projectList = (await api.getProjects(workspaces[0].id)) as Project[]
      }
      setProjects(projectList || [])
      setError(null)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load repositories')
    } finally {
      setLoading(false)
    }
  }

  const handleCreateRepository = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      setCreating(true)
      await api.request('POST', '/repositories', {
        project_id: newRepo.project_id,
        name: newRepo.name,
        provider: newRepo.provider,
        url: newRepo.url,
        description: newRepo.description,
      })
      setShowCreateDialog(false)
      setNewRepo({ project_id: '', name: '', provider: 'github', url: '', description: '' })
      await loadData()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to create repository connection')
    } finally {
      setCreating(false)
    }
  }

  if (loading) {
    return (
      <div className="h-full p-6">
        <div className="max-w-7xl mx-auto space-y-6">
          <SkeletonPanel />
          <SkeletonPanel />
        </div>
      </div>
    )
  }

  return (
    <div className="h-full p-6 overflow-auto">
      <div className="max-w-7xl mx-auto space-y-6">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-dark-text">Repositories</h1>
            <p className="text-dark-textSecondary mt-1">
              Connect your GitHub, GitLab, or Bitbucket repositories to projects
            </p>
          </div>
          <button
            onClick={() => setShowCreateDialog(true)}
            className="btn-primary"
            disabled={projects.length === 0}
          >
            <Plus className="h-4 w-4" />
            Connect Repository
          </button>
        </div>

        {projects.length === 0 && (
          <div className="panel">
            <div className="panel-body p-4">
              <Info className="h-5 w-5 text-primary-400 inline-block mr-2" />
              <span className="text-dark-textSecondary">
                No projects found. Create a project first to connect repositories.
              </span>
            </div>
          </div>
        )}

        <div className="panel">
          <div className="panel-header">
            <h2 className="text-lg font-semibold text-dark-text truncate">Connected Repositories</h2>
          </div>
          <div className="panel-body p-0">
            {error ? (
              <div className="p-4 text-center text-red-400">{error}</div>
            ) : repositories.length === 0 ? (
              <div className="text-center py-12">
                <FolderGit2 className="h-12 w-12 text-dark-textMuted mx-auto mb-4" />
                <h3 className="text-lg font-medium text-dark-text">No repositories yet</h3>
                <p className="text-dark-textMuted mt-1">
                  Connect a GitHub, GitLab, or Bitbucket repository to start syncing
                </p>
              </div>
            ) : (
              <div className="space-y-2 p-4">
                {repositories.map((repo) => (
                  <div
                    key={repo.id}
                    className="flex items-center justify-between p-3 rounded-lg hover:bg-dark-bgTertiary transition-colors duration-150 ease-out"
                  >
                    <div className="flex items-center gap-4">
                      <div className="p-2 bg-primary-500/10 rounded-lg text-primary-400">
                        <FolderGit2 className="h-5 w-5" />
                      </div>
                      <div>
                        <p className="font-medium text-dark-text truncate">{repo.name}</p>
                        <p className="text-sm text-dark-textMuted">
                          {repo.provider} · {repo.default_branch}
                        </p>
                        {repo.url && (
                          <p className="text-xs text-dark-textMuted mt-1">{repo.url}</p>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-2 text-xs text-dark-textMuted">
                      <span>{repo.sync_status}</span>
                      <span>{repo.commit_count} commits</span>
                      <span>{repo.file_count} files</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {showCreateDialog && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-dark-bgSecondary rounded-xl p-6 w-full max-w-md mx-4 relative">
            <button
              type="button"
              onClick={() => setShowCreateDialog(false)}
              className="absolute top-4 right-4 btn-ghost p-1.5"
              aria-label="Close"
            >
              <X className="h-4 w-4" />
            </button>
            <h2 className="text-xl font-bold text-dark-text mb-4">Connect Repository</h2>
            <form onSubmit={handleCreateRepository}>
              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-dark-text mb-1">Project</label>
                  <select
                    value={newRepo.project_id}
                    onChange={(e) => setNewRepo({ ...newRepo, project_id: e.target.value })}
                    className="input w-full"
                    required
                  >
                    <option value="">Select a project</option>
                    {projects.map((project) => (
                      <option key={project.id} value={project.id}>
                        {project.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-dark-text mb-1">Name</label>
                  <input
                    type="text"
                    value={newRepo.name}
                    onChange={(e) => setNewRepo({ ...newRepo, name: e.target.value })}
                    className="input w-full"
                    placeholder="my-repository"
                    required
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-dark-text mb-1">Provider</label>
                  <select
                    value={newRepo.provider}
                    onChange={(e) => setNewRepo({ ...newRepo, provider: e.target.value })}
                    className="input w-full"
                  >
                    <option value="github">GitHub</option>
                    <option value="gitlab">GitLab</option>
                    <option value="bitbucket">Bitbucket</option>
                    <option value="local">Local</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-dark-text mb-1">
                    Repository URL (optional)
                  </label>
                  <input
                    type="url"
                    value={newRepo.url}
                    onChange={(e) => setNewRepo({ ...newRepo, url: e.target.value })}
                    className="input w-full"
                    placeholder="https://github.com/user/repo.git"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-dark-text mb-1">
                    Description (optional)
                  </label>
                  <textarea
                    value={newRepo.description}
                    onChange={(e) => setNewRepo({ ...newRepo, description: e.target.value })}
                    className="input w-full"
                    placeholder="What's this repository about?"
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
                  disabled={creating || !newRepo.name || !newRepo.project_id}
                >
                  {creating ? 'Connecting...' : 'Connect'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
