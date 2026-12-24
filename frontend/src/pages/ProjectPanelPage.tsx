import { useEffect, useState } from 'react'
import { FolderGit2, Loader2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import { api } from '../services/api'

interface Project { id: string; name: string; slug?: string }
interface Workspace { id: string; name: string; slug?: string }

interface ProjectPanelPageProps {
  title: string
  renderPanel: (projectId: string) => React.ReactNode
}

export function ProjectPanelPage({ title, renderPanel }: ProjectPanelPageProps) {
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [workspaceId, setWorkspaceId] = useState('')
  const [projects, setProjects] = useState<Project[]>([])
  const [projectId, setProjectId] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    ;(async () => {
      try {
        const ws = (await api.getWorkspaces()) as Workspace[]
        setWorkspaces(ws || [])
        if (ws && ws.length > 0) setWorkspaceId(ws[0].id)
        else setLoading(false)
      } catch (err: any) {
        setError(err.response?.data?.detail || 'Failed to load workspaces')
        setLoading(false)
      }
    })()
  }, [])

  useEffect(() => {
    if (!workspaceId) return
    ;(async () => {
      try {
        setLoading(true)
        const ps = (await api.getProjects(workspaceId)) as Project[]
        setProjects(ps || [])
        setProjectId(ps && ps.length > 0 ? ps[0].id : '')
        setError(null)
      } catch (err: any) {
        setError(err.response?.data?.detail || 'Failed to load projects')
      } finally {
        setLoading(false)
      }
    })()
  }, [workspaceId])

  if (loading) {
    return (
      <div className="h-full p-6">
        <div className="flex items-center justify-center py-12">
          <Loader2 className="h-8 w-8 animate-spin text-primary-500" />
          <span className="ml-2 text-dark-textMuted">Loading...</span>
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="h-full p-6">
        <div className="max-w-7xl mx-auto text-center py-12">
          <p className="text-red-400 text-lg mb-4">{error}</p>
        </div>
      </div>
    )
  }

  if (!projectId) {
    return (
      <div className="h-full p-6">
        <div className="max-w-7xl mx-auto flex flex-col items-center justify-center h-full">
          <FolderGit2 className="h-12 w-12 text-dark-textMuted mb-4" />
          <h2 className="text-xl font-medium text-dark-text mb-2">{title}</h2>
          <p className="text-dark-textMuted mb-6">
            No projects found. Create a project first to use {title}.
          </p>
          <Link to="/projects" className="btn-primary">
            Go to Projects
          </Link>
        </div>
      </div>
    )
  }

  return (
    <div className="h-full flex flex-col overflow-hidden">
      <div className="flex items-center gap-4 px-4 py-2 border-b border-dark-border bg-dark-bgSecondary">
        <h1 className="text-lg font-semibold text-dark-text">{title}</h1>
        {workspaces.length > 1 && (
          <select
            value={workspaceId}
            onChange={(e) => setWorkspaceId(e.target.value)}
            className="input w-auto max-w-xs"
            aria-label="Workspace"
          >
            {workspaces.map((ws) => (
              <option key={ws.id} value={ws.id}>{ws.name}</option>
            ))}
          </select>
        )}
        <select
          value={projectId}
          onChange={(e) => setProjectId(e.target.value)}
          className="input w-auto max-w-xs"
          aria-label="Project"
        >
          {projects.map((proj) => (
            <option key={proj.id} value={proj.id}>{proj.name}</option>
          ))}
        </select>
      </div>
      <div className="flex-1 overflow-hidden">
        {renderPanel(projectId)}
      </div>
    </div>
  )
}
