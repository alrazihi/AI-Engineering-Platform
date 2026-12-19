import { useState, useEffect } from 'react'
import { FolderGit2, Plus, MoreVertical, Clock, GitBranch, Terminal, Bot, BookOpen } from 'lucide-react'
import { cn } from '../utils/cn'
import { useNavigate } from 'react-router-dom'
import { api } from '../services/api'
import { SkeletonList, SkeletonPanel } from '../components/Skeleton'

interface Project {
  id: string
  name: string
  slug: string
  description: string | null
  language: string | null
  framework: string | null
  updated_at: string
  is_archived: boolean
}

interface Activity {
  action: string
  repo: string
  time: string
  icon: any
}

interface QuickAction {
  name: string
  desc: string
  icon: any
}

export function DashboardPage() {
  const navigate = useNavigate()
  const [initialized, setInitialized] = useState(false)
  const [loading, setLoading] = useState(true)
  const [projects, setProjects] = useState<Project[]>([])
  const [projectsLoading, setProjectsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const timer = setTimeout(() => {
      setInitialized(true)
      setLoading(false)
    }, 800)
    return () => clearTimeout(timer)
  }, [])

  // Fetch real projects from API
  useEffect(() => {
    let cancelled = false

    const fetchProjects = async () => {
      try {
        setProjectsLoading(true)
        // Get workspaces first, then projects from first workspace
        const workspaces = await api.getWorkspaces() as any[]
        if (!cancelled && workspaces.length > 0) {
          const projectData = await api.getProjects(workspaces[0].id)
          if (!cancelled) setProjects(projectData || [])
        }
        if (!cancelled) setError(null)
      } catch (err: any) {
        if (!cancelled) {
          setError(err.response?.data?.detail || 'Failed to load projects')
          setProjects([])
        }
      } finally {
        if (!cancelled) setProjectsLoading(false)
      }
    }

    fetchProjects()
    return () => {
      cancelled = true
    }
  }, [])

  const handleNewProject = () => {
    navigate('/projects')
  }

  const handleQuickAction = (action: string) => {
    switch (action) {
      case 'New Project':
        navigate('/projects')
        break
      case 'Connect Repository':
        navigate('/repositories')
        break
      case 'Open Terminal':
        navigate('/terminal')
        break
      case 'Ask AI Assistant':
        navigate('/assistant')
        break
      case 'Browse Memory':
        navigate('/memory')
        break
      default:
        console.log('Quick action:', action)
    }
  }

  const activities: Activity[] = [
    { action: 'Pushed commit', repo: 'ai-engineering-platform', time: '2 hours ago', icon: GitBranch },
    { action: 'Created PR', repo: 'backend-api', time: '5 hours ago', icon: GitBranch },
    { action: 'Ran tests', repo: 'ai-engineering-platform', time: '1 day ago', icon: Terminal },
    { action: 'Asked AI', repo: 'docs', time: '2 days ago', icon: Bot },
  ]

  const quickActions: QuickAction[] = [
    { name: 'New Project', desc: 'Create a new project', icon: Plus },
    { name: 'Connect Repository', desc: 'Link GitHub, GitLab, or Bitbucket', icon: GitBranch },
    { name: 'Open Terminal', desc: 'Run commands in isolated environment', icon: Terminal },
    { name: 'Ask AI Assistant', desc: 'Get help with code and architecture', icon: Bot },
    { name: 'Browse Memory', desc: 'Search project knowledge base', icon: BookOpen },
  ]

  if (!initialized) {
    return (
      <div className="h-full p-6">
        <div className="max-w-7xl mx-auto space-y-6">
          <SkeletonPanel />
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <SkeletonPanel />
            <SkeletonPanel />
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="h-full p-6 overflow-auto">
      <div className="max-w-7xl mx-auto space-y-6">
        <div className="flex items-center justify-between gap-4">
          <div className="min-w-0">
            <h1 className="text-2xl font-bold text-dark-text truncate">Dashboard</h1>
            <p className="text-dark-textSecondary mt-1 truncate">Welcome back! Here's what's happening with your projects.</p>
          </div>
          <button onClick={handleNewProject} className="btn-primary flex-shrink-0">
            <Plus className="h-4 w-4" />
            New Project
          </button>
        </div>

        <div className="panel">
          <div className="panel-header">
            <h2 className="text-lg font-semibold text-dark-text truncate">Your Projects</h2>
          </div>
          <div className="panel-body p-0">
            {projectsLoading ? (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 p-4">
                {[1, 2, 3].map((i) => (
                  <SkeletonPanel key={i} />
                ))}
              </div>
            ) : error ? (
              <div className="p-4 text-center text-red-400">{error}</div>
            ) : projects.length === 0 ? (
              <div className="text-center py-12">
                <FolderGit2 className="h-12 w-12 text-dark-textMuted mx-auto mb-4" />
                <h3 className="text-lg font-medium text-dark-text">No projects yet</h3>
                <p className="text-dark-textMuted mt-1">Create your first project to get started</p>
                <button onClick={handleNewProject} className="btn-primary mt-4">
                  <Plus className="h-4 w-4" />
                  New Project
                </button>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 p-4">
                {projects.map((project) => (
                  <article
                    key={project.id}
                    className={cn(
                      'p-4 hover:bg-dark-bgTertiary transition-colors border-r border-dark-border border-b',
                      'md:border-r-0 md:border-b-0',
                      'last:border-b-0 md:last:border-b'
                    )}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 mb-1">
                          <FolderGit2 className="h-5 w-5 text-primary-400" />
                          <h3 className="font-medium text-dark-text truncate">{project.name}</h3>
                        </div>
                        {project.description && (
                          <p className="text-sm text-dark-textSecondary truncate mb-2">{project.description}</p>
                        )}
                        <div className="flex flex-wrap items-center gap-2 text-xs text-dark-textMuted">
                          {project.language && (
                            <span className="badge badge-primary">{project.language}</span>
                          )}
                          {project.framework && (
                            <span className="badge badge-neutral">{project.framework}</span>
                          )}
                        </div>
                      </div>
                      <button className="btn-ghost p-1.5">
                        <MoreVertical className="h-4 w-4" />
                      </button>
                    </div>
                    <div className="mt-4 pt-4 border-t border-dark-border flex items-center justify-between text-xs text-dark-textMuted">
                      <span>
                        <Clock className="h-3 w-3 inline mr-1" />
                        Updated {new Date(project.updated_at).toLocaleDateString()}
                      </span>
                      <div className="flex items-center gap-3">
                        <button className="btn-ghost p-1.5 text-xs gap-1">
                          <GitBranch className="h-3 w-3" />
                          Code
                        </button>
                        <button className="btn-ghost p-1.5 text-xs gap-1">
                          <Terminal className="h-3 w-3" />
                          Terminal
                        </button>
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 panel">
            <div className="panel-header">
              <h2 className="text-lg font-semibold text-dark-text truncate">Recent Activity</h2>
            </div>
            <div className="panel-body space-y-4">
              {loading ? (
                <SkeletonList count={4} />
              ) : (
                activities.map((activity, i) => (
                  <div key={i} className="flex items-center gap-3 p-3 rounded-lg hover:bg-dark-bgTertiary transition-colors duration-150 ease-out">
                    <div className="p-2 bg-primary-500/10 rounded-lg text-primary-400">
                      <activity.icon className="h-5 w-5" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-dark-text">{activity.action}</p>
                      <p className="text-xs text-dark-textMuted">{activity.repo}</p>
                    </div>
                    <span className="text-xs text-dark-textMuted">{activity.time}</span>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <h2 className="text-lg font-semibold text-dark-text truncate">Quick Actions</h2>
            </div>
            <div className="panel-body space-y-3">
              {loading ? (
                <SkeletonList count={5} />
              ) : (
                quickActions.map((action, i) => (
                  <button
                    key={i}
                    onClick={() => handleQuickAction(action.name)}
                    className="w-full btn-secondary justify-start gap-3 p-3 transition-colors duration-150 ease-out hover:bg-dark-bgTertiary"
                  >
                    <div className="p-2 bg-primary-500/10 rounded-lg text-primary-400">
                      <action.icon className="h-5 w-5" />
                    </div>
                    <div className="flex-1 text-left">
                      <p className="font-medium text-dark-text">{action.name}</p>
                      <p className="text-xs text-dark-textMuted">{action.desc}</p>
                    </div>
                  </button>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
