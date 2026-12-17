import { useState, useCallback, useEffect } from 'react'
import { 
  GitBranch, GitCommit, GitMerge, 
  Plus, Minus, X, ChevronDown,
  RefreshCw, Upload, Download,
  FileText, FilePlus, FileMinus, History, Hash
} from 'lucide-react'
import { api } from '../services/api'
import { cn } from '../utils/cn'

interface GitPanelProps {
  projectId: string
  onClose?: () => void
  onMaximize?: () => void
  isMaximized?: boolean
}

interface GitStatus {
  branch: string
  ahead: number
  behind: number
  staged: Array<{ path: string; status: string }>
  unstaged: Array<{ path: string; status: string }>
  untracked: string[]
}

interface GitCommitInfo {
  sha: string
  short_sha: string
  message: string
  author: { name: string; email: string }
  timestamp: string
}

interface GitBranchInfo {
  name: string
  commit_sha: string
  is_default: boolean
  is_remote: boolean
}

interface GitDiffFile {
  path: string
  old_path: string
  status: string
  additions: number
  deletions: number
  hunks: Array<{
    old_start: number
    old_lines: number
    new_start: number
    new_lines: number
    lines: Array<{ type: 'add' | 'delete' | 'context'; content: string }>
  }>
}

export function GitPanel({ 
  projectId, 
  onClose, 
  onMaximize, 
  isMaximized = false
}: GitPanelProps) {
  const [status, setStatus] = useState<GitStatus | null>(null)
  const [commits, setCommits] = useState<GitCommitInfo[]>([])
  const [branches, setBranches] = useState<GitBranchInfo[]>([])
  const [diff, setDiff] = useState<GitDiffFile[]>([])
  const [loading, setLoading] = useState(false)
  const [, setError] = useState<string | null>(null)
  const [activeTab, setActiveTab] = useState<'changes' | 'history' | 'branches'>('changes')
  const [commitMessage, setCommitMessage] = useState('')
  const [showDiffFor, setShowDiffFor] = useState<string | null>(null)

  // Load git status
  const loadStatus = useCallback(async () => {
    try {
      const data = await api.request<GitStatus>('GET', `/git/projects/${projectId}/status`)
      setStatus(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load status')
    }
  }, [projectId])

  // Load commits
  const loadCommits = useCallback(async () => {
    try {
      const data = await api.request<GitCommitInfo[]>('GET', `/git/projects/${projectId}/commits`, undefined, { limit: 50 })
      setCommits(data)
    } catch (err) {
      console.error('Failed to load commits:', err)
    }
  }, [projectId])

  // Load branches
  const loadBranches = useCallback(async () => {
    try {
      const data = await api.request<GitBranchInfo[]>('GET', `/git/projects/${projectId}/branches`)
      setBranches(data)
    } catch (err) {
      console.error('Failed to load branches:', err)
    }
  }, [projectId])

  // Load diff
  const loadDiff = useCallback(async (staged = false, file?: string) => {
    try {
      const data = await api.request<{ files: GitDiffFile[] }>('GET', `/git/projects/${projectId}/diff`, undefined, { staged: staged.toString(), file })
      setDiff(data.files || [])
    } catch (err) {
      console.error('Failed to load diff:', err)
    }
  }, [projectId])

  useEffect(() => {
    loadStatus()
    loadCommits()
    loadBranches()
  }, [loadStatus, loadCommits, loadBranches])

  // Stage/unstage file
  const toggleStage = useCallback(async (filePath: string, currentlyStaged: boolean) => {
    setLoading(true)
    try {
      if (currentlyStaged) {
        // Unstage - we'd need an API for this, for now just reload
        await api.request('POST', `/git/projects/${projectId}/commit`, { 
          message: 'WIP', 
          files: [filePath] 
        })
      } else {
        // Stage
        await api.request('POST', `/git/projects/${projectId}/commit`, { 
          message: 'WIP', 
          files: [filePath] 
        })
      }
      loadStatus()
      loadDiff(!currentlyStaged)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to stage file')
    } finally {
      setLoading(false)
    }
  }, [projectId, loadStatus, loadDiff])

  // Commit changes
  const handleCommit = useCallback(async () => {
    if (!commitMessage.trim()) return
    setLoading(true)
    try {
      const staged = status?.staged || []
      await api.request('POST', `/git/projects/${projectId}/commit`, {
        message: commitMessage,
        files: staged.length > 0 ? staged.map(s => s.path) : undefined,
      })
      setCommitMessage('')
      loadStatus()
      loadCommits()
      loadDiff()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Commit failed')
    } finally {
      setLoading(false)
    }
  }, [commitMessage, projectId, status, loadStatus, loadCommits, loadDiff])

  // Push
  const handlePush = useCallback(async () => {
    setLoading(true)
    try {
      await api.request('POST', `/git/projects/${projectId}/push`, {})
      loadStatus()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Push failed')
    } finally {
      setLoading(false)
    }
  }, [projectId, loadStatus])

  // Pull
  const handlePull = useCallback(async () => {
    setLoading(true)
    try {
      await api.request('POST', `/git/projects/${projectId}/pull`, {})
      loadStatus()
      loadCommits()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Pull failed')
    } finally {
      setLoading(false)
    }
  }, [projectId, loadStatus, loadCommits])

  // Switch branch
  const handleSwitchBranch = useCallback(async (branchName: string) => {
    setLoading(true)
    try {
      // This would need a checkout API - for now just show the command
      setError(`Use terminal to run: git checkout ${branchName}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to switch branch')
    } finally {
      setLoading(false)
    }
  }, [])

  // Refresh
  const handleRefresh = useCallback(() => {
    loadStatus()
    loadCommits()
    loadBranches()
    loadDiff()
  }, [loadStatus, loadCommits, loadBranches, loadDiff])

  if (isMaximized) {
    return (
      <div className="fixed inset-0 z-50 flex flex-col bg-dark-bg" onClick={e => e.stopPropagation()}>
        <div className="h-10 flex items-center justify-between px-4 border-b border-dark-border bg-dark-bgSecondary">
          <div className="flex items-center gap-3">
            <GitBranch className="h-5 w-5 text-primary-500" />
            <span className="font-medium text-dark-text">Source Control</span>
          </div>
          <div className="flex items-center gap-2">
            <button onClick={handleRefresh} className="btn-ghost p-1.5" title="Refresh" disabled={loading}><RefreshCw className={cn('h-4 w-4', loading && 'animate-spin')} /></button>
            <button onClick={onMaximize} className="btn-ghost p-1.5" title="Minimize"><GitBranch className="h-4 w-4" /></button>
            <button onClick={onClose} className="btn-ghost p-1.5" title="Close"><X className="h-4 w-4" /></button>
          </div>
        </div>
        <div className="flex-1 overflow-hidden">
          {renderContent()}
        </div>
      </div>
    )
  }

  function renderContent() {
    return (
      <div className="flex flex-col h-full">
        {/* Header with branch info */}
        <div className="h-9 flex items-center justify-between px-3 border-b border-dark-border bg-dark-bgSecondary">
          <div className="flex items-center gap-2">
            <GitBranch className="h-4 w-4 text-primary-500" />
            <span className="font-medium text-dark-text text-sm truncate max-w-[150px]">
              {status?.branch || 'No repo'}
            </span>
            {status && status.ahead > 0 && (
              <span className="badge badge-primary text-xs">↑{status.ahead}</span>
            )}
            {status && status.behind > 0 && (
              <span className="badge badge-secondary text-xs">↓{status.behind}</span>
            )}
          </div>
          <div className="flex items-center gap-1">
            <button onClick={handleRefresh} className="btn-ghost p-1" title="Refresh" disabled={loading}><RefreshCw className={cn('h-3.5 w-3.5', loading && 'animate-spin')} /></button>
            <button onClick={handlePush} className="btn-ghost p-1" title="Push"><Upload className="h-3.5 w-3.5" /></button>
            <button onClick={handlePull} className="btn-ghost p-1" title="Pull"><Download className="h-3.5 w-3.5" /></button>
            {onMaximize && <button onClick={onMaximize} className="btn-ghost p-1" title="Maximize"><GitBranch className="h-3.5 w-3.5" /></button>}
            {onClose && <button onClick={onClose} className="btn-ghost p-1" title="Close"><X className="h-3.5 w-3.5" /></button>}
          </div>
        </div>

        {/* Tabs */}
        <div className="tabs border-b border-dark-border px-2">
          {[
            { id: 'changes', name: 'Changes', icon: GitCommit },
            { id: 'history', name: 'History', icon: History },
            { id: 'branches', name: 'Branches', icon: GitBranch },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              className={cn('tab flex-1', activeTab === tab.id && 'tab-active')}
            >
              <tab.icon className="h-4 w-4" />
              <span>{tab.name}</span>
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="flex-1 overflow-hidden">
          {activeTab === 'changes' && renderChanges()}
          {activeTab === 'history' && renderHistory()}
          {activeTab === 'branches' && renderBranches()}
        </div>
      </div>
    )
  }

  function renderChanges() {
    if (!status) {
      return <div className="flex-1 flex items-center justify-center text-dark-textMuted">Loading...</div>
    }

    const hasChanges = (status.staged?.length || 0) + (status.unstaged?.length || 0) + (status.untracked?.length || 0) > 0

    if (!hasChanges) {
      return (
        <div className="flex-1 flex flex-col items-center justify-center text-dark-textMuted p-4">
          <GitCommit className="h-12 w-12 mb-4 opacity-30" />
          <p className="text-lg">No changes</p>
          <p className="text-sm mt-1">Working tree is clean</p>
        </div>
      )
    }

    return (
      <div className="flex-1 overflow-y-auto p-3 space-y-4">
        {status.staged && status.staged.length > 0 && (
          <div>
            <div className="flex items-center justify-between px-2 py-1 text-xs font-semibold text-dark-textMuted uppercase tracking-wider">
              <span>Staged Changes ({status.staged.length})</span>
              <button onClick={() => loadDiff(true)} className="btn-ghost p-1 text-xs" title="Refresh diff"><RefreshCw className="h-3 w-3" /></button>
            </div>
            <div className="space-y-1">
              {status.staged.map((file) => (
                <FileChangeItem
                  key={file.path}
                  file={file}
                  staged={true}
                  showDiff={showDiffFor === file.path}
                  onToggleStage={() => toggleStage(file.path, true)}
                  onToggleDiff={() => setShowDiffFor(showDiffFor === file.path ? null : file.path)}
                  diff={diff.find(d => d.path === file.path)}
                />
              ))}
            </div>
          </div>
        )}

        {status.unstaged && status.unstaged.length > 0 && (
          <div>
            <div className="flex items-center justify-between px-2 py-1 text-xs font-semibold text-dark-textMuted uppercase tracking-wider">
              <span>Changes ({status.unstaged.length})</span>
              <button onClick={() => loadDiff(false)} className="btn-ghost p-1 text-xs" title="Refresh diff"><RefreshCw className="h-3 w-3" /></button>
            </div>
            <div className="space-y-1">
              {status.unstaged.map((file) => (
                <FileChangeItem
                  key={file.path}
                  file={file}
                  staged={false}
                  showDiff={showDiffFor === file.path}
                  onToggleStage={() => toggleStage(file.path, false)}
                  onToggleDiff={() => setShowDiffFor(showDiffFor === file.path ? null : file.path)}
                  diff={diff.find(d => d.path === file.path)}
                />
              ))}
            </div>
          </div>
        )}

        {status.untracked && status.untracked.length > 0 && (
          <div>
            <div className="px-2 py-1 text-xs font-semibold text-dark-textMuted uppercase tracking-wider">
              Untracked ({status.untracked.length})
            </div>
            <div className="space-y-1">
              {status.untracked.map((file) => (
                <div key={file} className="flex items-center gap-2 px-2 py-1.5 hover:bg-dark-bgTertiary rounded">
                  <FilePlus className="h-4 w-4 text-green-400" />
                  <span className="text-sm text-dark-textSecondary font-mono truncate flex-1">{file}</span>
                  <button onClick={() => toggleStage(file, false)} className="btn-ghost p-1" title="Stage"><Plus className="h-3.5 w-3.5" /></button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Commit box */}
        <div className="border-t border-dark-border pt-3 mt-auto">
          <textarea
            value={commitMessage}
            onChange={(e) => setCommitMessage(e.target.value)}
            placeholder="Commit message..."
            className="w-full min-h-[60px] p-2 bg-dark-bg border border-dark-border rounded text-dark-text text-sm font-mono resize-none outline-none focus:border-primary-500"
            rows={3}
          />
          <div className="flex justify-end gap-2 mt-2">
            <button onClick={handleCommit} disabled={loading || !commitMessage.trim()} className="btn-primary">
              {loading ? 'Committing...' : 'Commit'}
            </button>
          </div>
        </div>
      </div>
    )
  }

  function renderHistory() {
    return (
      <div className="flex-1 overflow-y-auto p-3 space-y-2">
        {commits.length === 0 ? (
          <div className="flex-1 flex items-center justify-center text-dark-textMuted">
            <History className="h-12 w-12 opacity-30" />
          </div>
        ) : (
          commits.map((commit) => (
            <div key={commit.sha} className="p-3 bg-dark-bgSecondary rounded-lg hover:bg-dark-bgTertiary transition-colors">
              <div className="flex items-start gap-3">
                <Hash className="h-5 w-5 text-primary-500 flex-shrink-0 mt-0.5" />
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm text-dark-text">{commit.short_sha}</span>
                    <span className="text-xs text-dark-textMuted">{new Date(commit.timestamp).toLocaleString()}</span>
                  </div>
                  <p className="text-sm text-dark-text mt-1">{commit.message.split('\n')[0]}</p>
                  <p className="text-xs text-dark-textMuted mt-1">{commit.author.name} &lt;{commit.author.email}&gt;</p>
                </div>
              </div>
            </div>
          ))
        )}
      </div>
    )
  }

  function renderBranches() {
    return (
      <div className="flex-1 overflow-y-auto p-3 space-y-2">
        {branches.map((branch) => (
          <button
            key={branch.name}
            onClick={() => handleSwitchBranch(branch.name)}
            className={cn(
              'w-full flex items-center gap-2 px-3 py-2 rounded-lg text-left transition-colors',
              'hover:bg-dark-bgTertiary',
              branch.is_default && 'bg-primary-500/10'
            )}
          >
            <GitBranch className={cn('h-4 w-4', branch.is_default ? 'text-primary-500' : 'text-dark-textMuted')} />
            <span className={cn('font-medium truncate flex-1', branch.is_default && 'text-primary-400')}>
              {branch.name}
            </span>
            {branch.is_remote && <span className="badge badge-ghost text-xs">remote</span>}
            {branch.is_default && <span className="badge badge-primary text-xs">default</span>}
          </button>
        ))}
      </div>
    )
  }
}

function FileChangeItem({ 
  file, 
  staged, 
  showDiff, 
  onToggleStage, 
  onToggleDiff, 
  diff 
}: { 
  file: { path: string; status: string }
  staged: boolean
  showDiff: boolean
  onToggleStage: () => void
  onToggleDiff: () => void
  diff?: GitDiffFile
}) {
  const statusColors: Record<string, string> = {
    added: 'text-green-400',
    modified: 'text-yellow-400',
    deleted: 'text-red-400',
    renamed: 'text-blue-400',
    copied: 'text-purple-400',
  }

  const statusIcons: Record<string, React.ReactNode> = {
    added: <FilePlus className="h-3.5 w-3.5" />,
    modified: <FileText className="h-3.5 w-3.5" />,
    deleted: <FileMinus className="h-3.5 w-3.5" />,
    renamed: <GitMerge className="h-3.5 w-3.5" />,
    copied: <FilePlus className="h-3.5 w-3.5" />,
  }

  return (
    <div className="border border-dark-border rounded-lg overflow-hidden bg-dark-bgSecondary">
      <button
        onClick={onToggleDiff}
        className="w-full flex items-center gap-2 px-3 py-2 hover:bg-dark-bgTertiary transition-colors"
      >
        <span className={cn('h-4 w-4 flex-shrink-0', statusColors[file.status] || 'text-dark-textMuted')}>
          {statusIcons[file.status] || <FileText className="h-3.5 w-3.5" />}
        </span>
        <span className="text-sm font-mono truncate flex-1">{file.path}</span>
        <span className={cn('px-1.5 py-0.5 text-xs rounded', statusColors[file.status] || 'text-dark-textMuted')}>
          {file.status}
        </span>
        <button onClick={onToggleStage} className="btn-ghost p-1" title={staged ? 'Unstage' : 'Stage'}>
          {staged ? <Minus className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
        </button>
        <ChevronDown className={cn('h-4 w-4 text-dark-textMuted flex-shrink-0 transition-transform', showDiff && 'rotate-90')} />
      </button>
      
      {showDiff && diff && (
        <div className="border-t border-dark-border bg-dark-bg p-3 max-h-64 overflow-y-auto font-mono text-xs">
          {diff.hunks.map((hunk, hi) => (
            <div key={hi} className="space-y-1">
              <div className="text-dark-textMuted px-2 py-0.5 bg-dark-bgSecondary rounded">
                @@ -{hunk.old_start},{hunk.old_lines} +{hunk.new_start},{hunk.new_lines} @@
              </div>
              {hunk.lines.map((line, li) => (
                <div key={li} className={cn(
                  'px-2 py-0.5 whitespace-pre-wrap',
                  line.type === 'add' && 'text-green-400',
                  line.type === 'delete' && 'text-red-400',
                  line.type === 'context' && 'text-dark-textMuted'
                )}>
                  {line.type === 'add' && '+ '}
                  {line.type === 'delete' && '- '}
                  {line.type === 'context' && '  '}
                  {line.content}
                </div>
              ))}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}