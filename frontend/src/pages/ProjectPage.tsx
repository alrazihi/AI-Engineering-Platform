import { useState, useCallback } from 'react'
import { useParams, NavLink } from 'react-router-dom'
import { ChevronRight, FileCode, Terminal, Bot, GitBranch, Search, MoreVertical } from 'lucide-react'
import { cn } from '../utils/cn'
import { api } from '../services/api'
import { MonacoEditor, EditorTabs, FileTree, FileTab, detectLanguage } from '../components/MonacoEditor'

const sidebarTabs = [
  { id: 'explorer', name: 'Explorer', icon: FileCode },
  { id: 'search', name: 'Search', icon: Search },
  { id: 'git', name: 'Source Control', icon: GitBranch },
  { id: 'terminal', name: 'Terminal', icon: Terminal },
  { id: 'assistant', name: 'AI Assistant', icon: Bot },
]

const panelTabs = [
  { id: 'assistant', name: 'AI Assistant', icon: Bot },
  { id: 'terminal', name: 'Terminal', icon: Terminal },
  { id: 'problems', name: 'Problems', icon: Search },
]

export function ProjectPage() {
  const { projectId } = useParams()
  const [activeSidebarTab, setActiveSidebarTab] = useState('explorer')
  const [activePanelTab, setActivePanelTab] = useState('terminal')
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [panelOpen, setPanelOpen] = useState(true)
  const [selectedFilePath, setSelectedFilePath] = useState<string | null>(null)
  const [expandedFolders, setExpandedFolders] = useState<Set<string>>(new Set(['/']))
  
  // Editor tabs state
  const [openTabs, setOpenTabs] = useState<FileTab[]>([])
  const [activeTabPath, setActiveTabPath] = useState<string | null>(null)

  // Handle file click from tree
  const handleFileClick = useCallback(async (path: string) => {
    setSelectedFilePath(path)
    
    // Check if already open
    const existingTab = openTabs.find(t => t.path === path)
    if (existingTab) {
      setActiveTabPath(path)
      return
    }

    // Fetch file content
    try {
      const fileData = await api.getFileContent(projectId!, path) as { content: string; language: string }
      const newTab: FileTab = {
        path,
        name: path.split('/').pop() || path,
        language: fileData.language || detectLanguage(path),
        content: fileData.content,
        isDirty: false,
        isActive: true,
      }
      
      setOpenTabs(prev => prev.map(t => ({ ...t, isActive: false })).concat(newTab))
      setActiveTabPath(path)
    } catch (error) {
      console.error('Failed to load file:', error)
    }
  }, [projectId, openTabs])

  const handleTabClick = useCallback((path: string) => {
    setActiveTabPath(path)
    setOpenTabs(prev => prev.map(t => ({ ...t, isActive: t.path === path })))
  }, [])

  const handleTabClose = useCallback((path: string, e: React.MouseEvent) => {
    e.stopPropagation()
    setOpenTabs(prev => {
      const filtered = prev.filter(t => t.path !== path)
      if (activeTabPath === path) {
        const newActive = filtered[filtered.length - 1]?.path || null
        setActiveTabPath(newActive)
      }
      return filtered.map(t => ({ ...t, isActive: t.path === (activeTabPath === path ? filtered[filtered.length - 1]?.path : activeTabPath) }))
    })
  }, [activeTabPath])

  const handleContentChange = useCallback((path: string, content: string) => {
    setOpenTabs(prev => prev.map(t => 
      t.path === path ? { ...t, content, isDirty: true } : t
    ))
  }, [])

  const handleTabSave = useCallback(async (path: string, content: string) => {
    try {
      await api.saveFileContent(projectId!, path, content)
      setOpenTabs(prev => prev.map(t => 
        t.path === path ? { ...t, isDirty: false } : t
      ))
    } catch (error) {
      console.error('Failed to save file:', error)
    }
  }, [projectId])

  const handleFolderToggle = useCallback((path: string) => {
    setExpandedFolders(prev => {
      const next = new Set(prev)
      if (next.has(path)) {
        next.delete(path)
      } else {
        next.add(path)
      }
      return next
    })
  }, [])

  const activeFile = openTabs.find(t => t.path === activeTabPath) || null

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* Top Bar */}
      <div className="h-10 flex items-center justify-between px-3 border-b border-dark-border bg-dark-bgSecondary">
        <div className="flex items-center gap-2">
          <NavLink
            to="/dashboard"
            className="btn-ghost p-1.5"
            title="Back to Dashboard"
          >
            <ChevronRight className="h-4 w-4 rotate-180" />
          </NavLink>
          <div className="divider-vertical h-6" />
          <span className="font-medium text-dark-text truncate max-w-[200px]">
            ai-engineering-platform
          </span>
          <span className="badge badge-primary text-xs">main</span>
        </div>
        <div className="flex items-center gap-1">
          <button className="btn-ghost p-1.5" title="Search (Ctrl+P)">
            <Search className="h-4 w-4" />
          </button>
          <button className="btn-ghost p-1.5" title="Command Palette (Ctrl+Shift+P)">
            <MoreVertical className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="flex-1 flex overflow-hidden">
        {/* Sidebar */}
        <aside
          className={cn(
            'flex flex-col border-r border-dark-border bg-dark-bgSecondary transition-all duration-200',
            sidebarOpen ? 'w-80' : 'w-12'
          )}
        >
          <div className="tabs border-b border-dark-border px-2">
            {sidebarTabs.map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveSidebarTab(tab.id)}
                className={cn(
                  'tab flex-1',
                  activeSidebarTab === tab.id && 'tab-active'
                )}
                title={sidebarOpen ? undefined : tab.name}
              >
                <tab.icon className="h-4 w-4" />
                {sidebarOpen && <span>{tab.name}</span>}
              </button>
            ))}
          </div>

          <div className="flex-1 overflow-y-auto p-2">
            {activeSidebarTab === 'explorer' && (
              <FileTree
                projectId={projectId!}
                selectedPath={selectedFilePath}
                onFileClick={handleFileClick}
                onFolderToggle={handleFolderToggle}
                expandedFolders={expandedFolders}
              />
            )}
            {activeSidebarTab === 'search' && (
              <div className="text-center py-8 text-dark-textMuted">
                Search functionality coming soon
              </div>
            )}
            {activeSidebarTab === 'git' && (
              <div className="text-center py-8 text-dark-textMuted">
                Git integration coming soon
              </div>
            )}
            {activeSidebarTab === 'terminal' && (
              <div className="text-center py-8 text-dark-textMuted">
                Terminal panel (use right panel)
              </div>
            )}
            {activeSidebarTab === 'assistant' && (
              <div className="text-center py-8 text-dark-textMuted">
                AI Assistant (use right panel)
              </div>
            )}
          </div>
        </aside>

        {/* Editor Area */}
        <div className="flex-1 flex flex-col overflow-hidden">
          {/* Editor Tabs */}
          <EditorTabs
            tabs={openTabs}
            onTabClick={handleTabClick}
            onTabClose={handleTabClose}
          />

          {/* Editor Content */}
          <div className="flex-1 relative overflow-hidden">
            <MonacoEditor
              projectId={projectId!}
              activeFile={activeFile}
              onTabSave={handleTabSave}
              onContentChange={handleContentChange}
            />
          </div>
        </div>

        {/* Right Panel */}
        <aside
          className={cn(
            'flex flex-col border-l border-dark-border bg-dark-bgSecondary transition-all duration-200',
            panelOpen ? 'w-96' : 'w-0'
          )}
        >
          <div className="tabs border-b border-dark-border px-2">
            {panelTabs.map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActivePanelTab(tab.id)}
                className={cn(
                  'tab flex-1',
                  activePanelTab === tab.id && 'tab-active'
                )}
              >
                <tab.icon className="h-4 w-4" />
                <span>{tab.name}</span>
              </button>
            ))}
          </div>
          <div className="flex-1 overflow-hidden">
            {activePanelTab === 'assistant' && (
              <div className="p-4 h-full flex flex-col">
                <div className="flex-1 overflow-y-auto space-y-4 mb-4">
                  <div className="flex gap-3">
                    <div className="w-8 h-8 rounded-full bg-primary-500/20 flex items-center justify-center text-primary-400 flex-shrink-0">
                      <Bot className="h-4 w-4" />
                    </div>
                    <div className="flex-1 bg-dark-bgTertiary rounded-xl p-3">
                      <p className="text-sm text-dark-textSecondary">Hello! I'm your AI assistant. How can I help you with your project today?</p>
                    </div>
                  </div>
                </div>
                <div className="flex gap-2">
                  <input type="text" placeholder="Ask me anything..." className="input flex-1" />
                  <button className="btn-primary">Send</button>
                </div>
              </div>
            )}
            {activePanelTab === 'terminal' && (
              <div className="h-full flex flex-col">
                <div className="flex-1 bg-dark-bg p-4 font-mono text-sm overflow-y-auto">
                  <div className="text-green-400">user@container:/workspace$ </div>
                  <div className="text-dark-textSecondary">Welcome to the AI Engineering Platform terminal!</div>
                  <div className="text-dark-textSecondary">Type 'help' for available commands.</div>
                  <div className="mt-2 flex items-center gap-2">
                    <span className="text-green-400">user@container:/workspace$ </span>
                    <input type="text" className="flex-1 bg-transparent border-none outline-none text-dark-text font-mono text-sm" autoFocus />
                  </div>
                </div>
              </div>
            )}
            {activePanelTab === 'problems' && (
              <div className="p-4 h-full">
                <div className="text-center py-8 text-dark-textMuted">
                  No problems detected
                </div>
              </div>
            )}
          </div>
        </aside>
      </div>
    </div>
  )
}