import { useState, useCallback, useEffect } from 'react'
import { useParams, NavLink } from 'react-router-dom'
import { 
  ChevronRight, FileCode, Terminal, Bot, GitBranch, Search, MoreVertical,
  ChevronLeft, ChevronRight as ChevronRightIcon
 } from 'lucide-react'
import { cn } from '../utils/cn'
import { api } from '../services/api'
import { MonacoEditor, EditorTabs, FileTree, FileTab, detectLanguage } from '../components/MonacoEditor'
import { SearchPanel } from '../components/SearchPanel'
import { CommandPalette } from '../components/CommandPalette'
import { TerminalPanel } from '../components/TerminalPanel'
import { GitPanel } from '../components/GitPanel'
import { AIAssistant } from '../components/AIAssistant'
import { PanelGroup } from '../components/ResizablePanels'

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
  { id: 'git', name: 'Source Control', icon: GitBranch },
  { id: 'problems', name: 'Problems', icon: Search },
]

export function ProjectPage() {
  const { projectId } = useParams()
  const [activeSidebarTab, setActiveSidebarTab] = useState('explorer')
  const [activePanelTab, setActivePanelTab] = useState('assistant')
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [panelOpen, setPanelOpen] = useState(() =>
    typeof window !== 'undefined' ? window.innerWidth >= 768 : true
  )
  const [sidebarWidth, setSidebarWidth] = useState(280)
  const [panelWidth, setPanelWidth] = useState(320)
  const [selectedFilePath, setSelectedFilePath] = useState<string | null>(null)
  const [expandedFolders, setExpandedFolders] = useState<Set<string>>(new Set(['/']))
  
  // Editor tabs state
  const [openTabs, setOpenTabs] = useState<FileTab[]>([])
  const [activeTabPath, setActiveTabPath] = useState<string | null>(null)

  // Search panel state
  const [showSearch, setShowSearch] = useState(false)

  // Command palette state
  const [showCommandPalette, setShowCommandPalette] = useState(false)

  // Maximized panel states
  const [maximizedPanel, setMaximizedPanel] = useState<'terminal' | 'git' | 'assistant' | null>(null)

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

  // Keyboard shortcuts
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Ctrl+P / Cmd+P - Search files
      if ((e.ctrlKey || e.metaKey) && e.key === 'p') {
        e.preventDefault()
        setShowSearch(true)
        setActiveSidebarTab('search')
      }
      // Ctrl+Shift+P / Cmd+Shift+P - Command palette
      if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key === 'P') {
        e.preventDefault()
        setShowCommandPalette(true)
      }
      // Ctrl+B / Cmd+B - Toggle sidebar
      if ((e.ctrlKey || e.metaKey) && e.key === 'b') {
        e.preventDefault()
        setSidebarOpen(!sidebarOpen)
      }
      // Ctrl+` - Toggle terminal
      if ((e.ctrlKey || e.metaKey) && e.key === '`') {
        e.preventDefault()
        if (maximizedPanel === 'terminal') {
          setMaximizedPanel(null)
        } else {
          setMaximizedPanel('terminal')
          setActivePanelTab('terminal')
        }
      }
      // Ctrl+Shift+G - Toggle Git
      if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key === 'G') {
        e.preventDefault()
        if (maximizedPanel === 'git') {
          setMaximizedPanel(null)
        } else {
          setMaximizedPanel('git')
          setActivePanelTab('git')
        }
      }
      // Ctrl+Shift+A - Toggle AI Assistant
      if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key === 'A') {
        e.preventDefault()
        if (maximizedPanel === 'assistant') {
          setMaximizedPanel(null)
        } else {
          setMaximizedPanel('assistant')
          setActivePanelTab('assistant')
        }
      }
      // Ctrl+S - Save
      if ((e.ctrlKey || e.metaKey) && e.key === 's') {
        e.preventDefault()
        if (activeFile?.isDirty) {
          handleTabSave(activeFile.path, activeFile.content)
        }
      }
      // Escape - Close panels/modals
      if (e.key === 'Escape') {
        setShowSearch(false)
        setShowCommandPalette(false)
        if (maximizedPanel) setMaximizedPanel(null)
      }
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [sidebarOpen, maximizedPanel, activeFile, activePanelTab, handleTabSave])

  // Command palette handlers
  const handleNewFile = () => {
    // Create new file in project root
    const newPath = 'new-file.txt'
    handleFileClick(newPath)
  }

  const handleNewFolder = () => {
    // Would need a create folder API
    console.log('New folder')
  }

  const handleCreateFile = async (parentPath: string) => {
    const name = window.prompt('File name:', '')
    if (!name) return
    const path = parentPath === '/' ? name : `${parentPath.replace(/\/$/, '')}/${name}`
    try {
      await api.createFile(projectId!, path, '')
      // Refresh file tree
      const currentQuery = projectId
      window.dispatchEvent(new CustomEvent('fileTreeRefresh', { detail: { projectId: currentQuery } }))
      handleFileClick(path)
    } catch (error) {
      console.error('Failed to create file:', error)
    }
  }

  const handleCreateFolder = async (parentPath: string) => {
    const name = window.prompt('Folder name:', '')
    if (!name) return
    const path = parentPath === '/' ? name : `${parentPath.replace(/\/$/, '')}/${name}`
    try {
      await api.createFolder(projectId!, path)
      window.dispatchEvent(new CustomEvent('fileTreeRefresh', { detail: { projectId } }))
    } catch (error) {
      console.error('Failed to create folder:', error)
    }
  }

  const handleRename = async (oldPath: string) => {
    const newName = window.prompt('New name:', oldPath.split('/').pop() || oldPath)
    if (!newName) return
    const newPath = oldPath.substring(0, oldPath.lastIndexOf('/') + 1) + newName
    try {
      await api.renameFile(projectId!, oldPath, newPath)
      window.dispatchEvent(new CustomEvent('fileTreeRefresh', { detail: { projectId } }))
      // Update active tab path if the renamed file is open
      setOpenTabs(prev => prev.map(t => t.path === oldPath ? { ...t, path: newPath, name: newName } : t))
      if (selectedFilePath === oldPath) setSelectedFilePath(newPath)
    } catch (error) {
      console.error('Failed to rename file:', error)
    }
  }

  const handleDelete = async (path: string) => {
    if (!window.confirm(`Delete ${path}?`)) return
    try {
      await api.deleteFile(projectId!, path)
      window.dispatchEvent(new CustomEvent('fileTreeRefresh', { detail: { projectId } }))
      if (selectedFilePath === path) setSelectedFilePath(null)
      setOpenTabs(prev => prev.filter(t => t.path !== path))
    } catch (error) {
      console.error('Failed to delete file:', error)
    }
  }

  const handleSave = () => {
    if (activeFile?.isDirty) {
      handleTabSave(activeFile.path, activeFile.content)
    }
  }

  const handleSaveAll = () => {
    openTabs.filter(t => t.isDirty).forEach(tab => {
      handleTabSave(tab.path, tab.content)
    })
  }

  const handleToggleTerminal = () => {
    if (maximizedPanel === 'terminal') {
      setMaximizedPanel(null)
    } else {
      setMaximizedPanel('terminal')
      setActivePanelTab('terminal')
    }
  }

  const handleToggleGit = () => {
    if (maximizedPanel === 'git') {
      setMaximizedPanel(null)
    } else {
      setMaximizedPanel('git')
      setActivePanelTab('git')
    }
  }

  const handleToggleAI = () => {
    if (maximizedPanel === 'assistant') {
      setMaximizedPanel(null)
    } else {
      setMaximizedPanel('assistant')
      setActivePanelTab('assistant')
    }
  }

  const handleToggleExplorer = () => {
    setSidebarOpen(!sidebarOpen)
  }

  const handleOpenSettings = () => {
    console.log('Open settings')
  }

  const handleSearchFiles = () => {
    setShowSearch(true)
    setActiveSidebarTab('search')
  }

  const handleSearchSymbols = () => {
    console.log('Search symbols')
  }

  const handleRunCommand = () => {
    handleToggleTerminal()
  }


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
          <button 
            onClick={() => { setShowSearch(true); setActiveSidebarTab('search'); }}
            className="btn-ghost p-1.5" 
            title="Search Files (Ctrl+P)"
          >
            <Search className="h-4 w-4" />
          </button>
          <button 
            onClick={() => setShowCommandPalette(true)}
            className="btn-ghost p-1.5" 
            title="Command Palette (Ctrl+Shift+P)"
          >
            <MoreVertical className="h-4 w-4" />
          </button>
          {!panelOpen && (
            <button
              onClick={() => setPanelOpen(true)}
              className="btn-ghost p-1.5"
              title="Toggle Panel"
            >
              <Bot className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* Main Layout with Resizable Panels */}
      <PanelGroup direction="horizontal" storageKey="project-layout">
        {/* Sidebar Panel */}
        <div className="relative flex flex-col" style={{ width: sidebarWidth, minWidth: 48, maxWidth: 600 }} role="region" aria-label="Sidebar">
          <div className="h-9 flex items-center border-b border-dark-border bg-dark-bgSecondary px-2">
            <div className="tabs flex-1 overflow-x-auto scrollbar-hide min-w-0">
              {sidebarTabs.map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setActiveSidebarTab(tab.id)}
                  className={cn(
                    'tab shrink-0 whitespace-nowrap',
                    activeSidebarTab === tab.id && 'tab-active'
                  )}
                  title={tab.name}
                >
                  <tab.icon className="h-4 w-4 flex-shrink-0" />
                  <span className="hidden lg:inline">{tab.name}</span>
                </button>
              ))}
            </div>
            {sidebarOpen && (
              <button
                onClick={() => setSidebarOpen(false)}
                className="btn-ghost p-1 ml-1"
                title="Collapse Sidebar"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
            )}
          </div>

          <div className="flex-1 overflow-hidden">
            {activeSidebarTab === 'explorer' && (
              <FileTree
                projectId={projectId!}
                selectedPath={selectedFilePath}
                onFileClick={handleFileClick}
                onFolderToggle={handleFolderToggle}
                expandedFolders={expandedFolders}
                onCreateFile={handleCreateFile}
                onCreateFolder={handleCreateFolder}
                onRename={handleRename}
                onDelete={handleDelete}
              />
            )}
            {activeSidebarTab === 'search' && (
              <SearchPanel
                projectId={projectId!}
                onOpenFile={handleFileClick}
                onClose={() => setShowSearch(false)}
              />
            )}
            {activeSidebarTab === 'git' && (
              <GitPanel
                projectId={projectId!}
                onClose={() => setActiveSidebarTab('explorer')}
                onMaximize={() => { setMaximizedPanel('git'); setActivePanelTab('git'); }}
              />
            )}
            {activeSidebarTab === 'terminal' && (
              <TerminalPanel
                projectId={projectId!}
                onClose={() => setActiveSidebarTab('explorer')}
                onMaximize={() => { setMaximizedPanel('terminal'); setActivePanelTab('terminal'); }}
              />
            )}
            {activeSidebarTab === 'assistant' && (
              <AIAssistant
                projectId={projectId!}
                onClose={() => setActiveSidebarTab('explorer')}
                onMaximize={() => { setMaximizedPanel('assistant'); setActivePanelTab('assistant'); }}
              />
            )}
          </div>

          {/* Sidebar Resize Handle */}
          <div
            className="absolute right-0 top-0 w-1 h-full cursor-col-resize select-none hover:bg-primary-500/20 transition-colors"
            onMouseDown={(e) => {
              e.preventDefault()
              const startX = e.clientX
              const startWidth = sidebarWidth
              const handleMove = (moveEvent: MouseEvent) => {
                const newWidth = Math.max(48, Math.min(600, startWidth + (moveEvent.clientX - startX)))
                setSidebarWidth(newWidth)
              }
              const handleUp = () => {
                document.removeEventListener('mousemove', handleMove)
                document.removeEventListener('mouseup', handleUp)
              }
              document.addEventListener('mousemove', handleMove)
              document.addEventListener('mouseup', handleUp)
            }}
          >
            <div className="h-full flex items-center justify-center">
              <div className="w-px h-8 bg-transparent hover:bg-primary-500/20" />
            </div>
          </div>
        </div>

        {/* Editor Area */}
        <div className="flex-1 flex flex-col overflow-hidden min-w-0">
          {/* Editor Tabs */}
          {openTabs.length > 0 && (
            <EditorTabs
              tabs={openTabs}
              onTabClick={handleTabClick}
              onTabClose={handleTabClose}
            />
          )}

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
        <div
          className={cn('relative flex flex-col', panelOpen ? 'flex' : 'hidden')}
          style={{ width: panelWidth, minWidth: 48, maxWidth: 800 }}
          role="region"
          aria-label="Panel"
        >
          <div className="h-9 flex items-center justify-between border-b border-dark-border bg-dark-bgSecondary px-2">
            <div className="flex-1 overflow-x-auto scrollbar-hide min-w-0">
              {panelTabs.map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => { setActivePanelTab(tab.id); setMaximizedPanel(null); }}
                  className={cn(
                    'flex items-center gap-1.5 px-3 py-1.5 shrink-0 whitespace-nowrap',
                    activePanelTab === tab.id
                      ? 'text-dark-text border-primary-500 bg-dark-bg'
                      : 'text-dark-textSecondary hover:text-dark-text hover:bg-dark-bgTertiary'
                  )}
                  title={tab.name}
                >
                  <tab.icon className="h-4 w-4 flex-shrink-0" />
                  <span className="hidden lg:inline">{tab.name}</span>
                </button>
              ))}
            </div>
            <div className="flex items-center gap-1">
              <button
                onClick={() => setPanelOpen(false)}
                className="btn-ghost p-1"
                title="Hide Panel"
              >
                <ChevronRightIcon className="h-4 w-4" />
              </button>
            </div>
          </div>

          <div className="flex-1 overflow-hidden">
            {maximizedPanel ? (
              <div className="h-full">
                {maximizedPanel === 'terminal' && (
                  <TerminalPanel
                    projectId={projectId!}
                    onClose={() => setMaximizedPanel(null)}
                    onMaximize={() => setMaximizedPanel(null)}
                    isMaximized={true}
                  />
                )}
                {maximizedPanel === 'git' && (
                  <GitPanel
                    projectId={projectId!}
                    onClose={() => setMaximizedPanel(null)}
                    onMaximize={() => setMaximizedPanel(null)}
                    isMaximized={true}
                  />
                )}
                {maximizedPanel === 'assistant' && (
                  <AIAssistant
                    projectId={projectId!}
                    onClose={() => setMaximizedPanel(null)}
                    onMaximize={() => setMaximizedPanel(null)}
                    isMaximized={true}
                  />
                )}
              </div>
            ) : (
              <>
                {activePanelTab === 'assistant' && (
                  <AIAssistant
                    projectId={projectId!}
                    onClose={() => setPanelOpen(false)}
                    onMaximize={() => { setMaximizedPanel('assistant'); }}
                  />
                )}
                {activePanelTab === 'terminal' && (
                  <TerminalPanel
                    projectId={projectId!}
                    onClose={() => setPanelOpen(false)}
                    onMaximize={() => { setMaximizedPanel('terminal'); }}
                  />
                )}
                {activePanelTab === 'git' && (
                  <GitPanel
                    projectId={projectId!}
                    onClose={() => setPanelOpen(false)}
                    onMaximize={() => { setMaximizedPanel('git'); }}
                  />
                )}
                {activePanelTab === 'problems' && (
                  <div className="h-full flex items-center justify-center text-dark-textMuted">
                    <div className="text-center">
                      <Search className="h-12 w-12 mx-auto mb-4 opacity-30" />
                      <p className="text-lg">No problems detected</p>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>

          {/* Panel Resize Handle */}
          <div
            className="absolute left-0 top-0 w-1 h-full cursor-col-resize select-none hover:bg-primary-500/20 transition-colors"
            onMouseDown={(e) => {
              e.preventDefault()
              const startX = e.clientX
              const startWidth = panelWidth
              const handleMove = (moveEvent: MouseEvent) => {
                const newWidth = Math.max(48, Math.min(800, startWidth - (moveEvent.clientX - startX)))
                setPanelWidth(newWidth)
              }
              const handleUp = () => {
                document.removeEventListener('mousemove', handleMove)
                document.removeEventListener('mouseup', handleUp)
              }
              document.addEventListener('mousemove', handleMove)
              document.addEventListener('mouseup', handleUp)
            }}
          >
            <div className="h-full flex items-center justify-center">
              <div className="w-px h-8 bg-transparent hover:bg-primary-500/20" />
            </div>
          </div>
        </div>
      </PanelGroup>

      {/* Search Panel Overlay */}
      {showSearch && (
        <SearchPanel
          projectId={projectId!}
          onOpenFile={handleFileClick}
          onClose={() => setShowSearch(false)}
        />
      )}

      {/* Command Palette Overlay */}
      <CommandPalette
        isOpen={showCommandPalette}
        onClose={() => setShowCommandPalette(false)}
        onNewFile={handleNewFile}
        onNewFolder={handleNewFolder}
        onSave={handleSave}
        onSaveAll={handleSaveAll}
        onToggleTerminal={handleToggleTerminal}
        onToggleGit={handleToggleGit}
        onToggleAI={handleToggleAI}
        onToggleExplorer={handleToggleExplorer}
        onOpenSettings={handleOpenSettings}
        onSearchFiles={handleSearchFiles}
        onSearchSymbols={handleSearchSymbols}
        onRunCommand={handleRunCommand}
      />
    </div>
  )
}