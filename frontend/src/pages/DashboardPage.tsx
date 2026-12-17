import { FolderGit2, Plus, Search, Filter, MoreVertical, Clock, GitBranch, Terminal, Bot, BookOpen } from 'lucide-react'
import { cn } from '../utils/cn'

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

const mockProjects: Project[] = [
  {
    id: '1',
    name: 'AI Engineering Platform',
    slug: 'ai-engineering-platform',
    description: 'Browser-based AI development workspace',
    language: 'TypeScript',
    framework: 'React',
    updated_at: '2026-12-17T10:30:00Z',
    is_archived: false,
  },
  {
    id: '2',
    name: 'Backend API',
    slug: 'backend-api',
    description: 'FastAPI backend with PostgreSQL',
    language: 'Python',
    framework: 'FastAPI',
    updated_at: '2026-12-16T15:45:00Z',
    is_archived: false,
  },
  {
    id: '3',
    name: 'Documentation',
    slug: 'docs',
    description: 'Project documentation and guides',
    language: 'Markdown',
    framework: 'VitePress',
    updated_at: '2026-12-15T09:00:00Z',
    is_archived: false,
  },
]

export function DashboardPage() {
  return (
    <div className="h-full p-6 overflow-auto">
      <div className="max-w-7xl mx-auto space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-dark-text">Dashboard</h1>
            <p className="text-dark-textSecondary mt-1">Welcome back! Here's what's happening with your projects.</p>
          </div>
          <button className="btn-primary">
            <Plus className="h-4 w-4" />
            New Project
          </button>
        </div>

        <div className="panel">
          <div className="panel-header">
            <h2 className="text-lg font-semibold text-dark-text">Your Projects</h2>
            <div className="flex items-center gap-2">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-dark-textMuted" />
                <input
                  type="search"
                  placeholder="Search projects..."
                  className="input pl-10 w-64"
                />
              </div>
              <button className="btn-ghost p-2">
                <Filter className="h-4 w-4" />
              </button>
              <button className="btn-ghost p-2">
                <MoreVertical className="h-4 w-4" />
              </button>
            </div>
          </div>
          <div className="panel-body p-0">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 p-4">
              {mockProjects.map((project) => (
                <article
                  key={project.id}
                  className={cn(
                    'p-4 hover:bg-dark-bgTertiary transition-colors border-r border-dark-border border-b border-dark-border',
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
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 panel">
            <div className="panel-header">
              <h2 className="text-lg font-semibold text-dark-text">Recent Activity</h2>
            </div>
            <div className="panel-body space-y-4">
              {[
                { action: 'Pushed commit', repo: 'ai-engineering-platform', time: '2 hours ago', icon: GitBranch },
                { action: 'Created PR', repo: 'backend-api', time: '5 hours ago', icon: GitBranch },
                { action: 'Ran tests', repo: 'ai-engineering-platform', time: '1 day ago', icon: Terminal },
                { action: 'Asked AI', repo: 'docs', time: '2 days ago', icon: Bot },
              ].map((activity, i) => (
                <div key={i} className="flex items-center gap-3 p-3 rounded-lg hover:bg-dark-bgTertiary">
                  <div className="p-2 bg-primary-500/10 rounded-lg text-primary-400">
                    <activity.icon className="h-5 w-5" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-dark-text">{activity.action}</p>
                    <p className="text-xs text-dark-textMuted">{activity.repo}</p>
                  </div>
                  <span className="text-xs text-dark-textMuted">{activity.time}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <h2 className="text-lg font-semibold text-dark-text">Quick Actions</h2>
            </div>
            <div className="panel-body space-y-3">
              {[
                { name: 'New Project', desc: 'Create a new project', icon: Plus },
                { name: 'Connect Repository', desc: 'Link GitHub, GitLab, or Bitbucket', icon: GitBranch },
                { name: 'Open Terminal', desc: 'Run commands in isolated environment', icon: Terminal },
                { name: 'Ask AI Assistant', desc: 'Get help with code and architecture', icon: Bot },
                { name: 'Browse Memory', desc: 'Search project knowledge base', icon: BookOpen },
              ].map((action, i) => (
                <button key={i} className="w-full btn-secondary justify-start gap-3 p-3">
                  <div className="p-2 bg-primary-500/10 rounded-lg text-primary-400">
                    <action.icon className="h-5 w-5" />
                  </div>
                  <div className="flex-1 text-left">
                    <p className="font-medium text-dark-text">{action.name}</p>
                    <p className="text-xs text-dark-textMuted">{action.desc}</p>
                  </div>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}