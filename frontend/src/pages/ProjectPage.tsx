import { useState } from 'react'
import { Outlet, useParams, NavLink } from 'react-router-dom'
import { ChevronRight, FileCode, Terminal, Bot, GitBranch, Search, MoreVertical } from 'lucide-react'
import { cn } from '../utils/cn'

const mockFileTree = {
  name: 'ai-engineering-platform',
  type: 'directory',
  path: '/',
  children: [
    {
      name: 'src',
      type: 'directory',
      path: '/src',
      children: [
        { name: 'components', type: 'directory', path: '/src/components', children: [
          { name: 'Sidebar.tsx', type: 'file', path: '/src/components/Sidebar.tsx' },
          { name: 'Header.tsx', type: 'file', path: '/src/components/Header.tsx' },
          { name: 'Layout.tsx', type: 'file', path: '/src/components/Layout.tsx' },
        ]},
        { name: 'pages', type: 'directory', path: '/src/pages', children: [
          { name: 'DashboardPage.tsx', type: 'file', path: '/src/pages/DashboardPage.tsx' },
          { name: 'ProjectPage.tsx', type: 'file', path: '/src/pages/ProjectPage.tsx' },
        ]},
        { name: 'services', type: 'directory', path: '/src/services', children: [
          { name: 'api.ts', type: 'file', path: '/src/services/api.ts' },
        ]},
        { name: 'store', type: 'directory', path: '/src/store', children: [
          { name: 'authStore.ts', type: 'file', path: '/src/store/authStore.ts' },
        ]},
        { name: 'App.tsx', type: 'file', path: '/src/App.tsx' },
        { name: 'main.tsx', type: 'file', path: '/src/main.tsx' },
      ]
    },
    {
      name: 'public',
      type: 'directory',
      path: '/public',
      children: [
        { name: 'favicon.svg', type: 'file', path: '/public/favicon.svg' },
      ]
    },
    { name: 'package.json', type: 'file', path: '/package.json' },
    { name: 'tsconfig.json', type: 'file', path: '/tsconfig.json' },
    { name: 'vite.config.ts', type: 'file', path: '/vite.config.ts' },
    { name: 'tailwind.config.js', type: 'file', path: '/tailwind.config.js' },
    { name: 'README.md', type: 'file', path: '/README.md' },
  ]
}

function FileTreeItem({ item, depth = 0, onClick, selectedPath }: { 
  item: any; 
  depth?: number; 
  onClick: (path: string) => void;
  selectedPath: string | null;
}) {
  const [expanded, setExpanded] = useState(true)
  const isSelected = selectedPath === item.path
  const hasChildren = item.type === 'directory' && item.children && item.children.length > 0

  const handleClick = (e: React.MouseEvent) => {
    e.stopPropagation()
    if (hasChildren) {
      setExpanded(!expanded)
    } else {
      onClick(item.path)
    }
  }

  const getIcon = () => {
    if (item.type === 'directory') {
      return <ChevronRight className={cn('h-4 w-4 transition-transform', expanded && 'rotate-90')} />
    }
    return <FileCode className="h-4 w-4 text-dark-textMuted" />
  }

  return (
    <div>
      <button
        onClick={handleClick}
        className={cn(
          'w-full flex items-center gap-2 px-2 py-1.5 rounded text-sm transition-colors',
          'hover:bg-dark-bgTertiary',
          isSelected && 'bg-dark-bg text-dark-text',
          depth > 0 && 'pl-6'
        )}
        style={{ paddingLeft: `${12 + depth * 12}px` }}
      >
        {getIcon()}
        <span className="truncate flex-1">{item.name}</span>
      </button>
      {hasChildren && expanded && (
        <div>
          {item.children!.map((child: any) => (
            <FileTreeItem
              key={child.path}
              item={child}
              depth={depth + 1}
              onClick={onClick}
              selectedPath={selectedPath}
            />
          ))}
        </div>
      )}
    </div>
  )
}

const tabs = [
  { id: 'explorer', name: 'Explorer', icon: FileCode },
  { id: 'search', name: 'Search', icon: Search },
  { id: 'git', name: 'Source Control', icon: GitBranch },
  { id: 'terminal', name: 'Terminal', icon: Terminal },
  { id: 'assistant', name: 'AI Assistant', icon: Bot },
]

export function ProjectPage() {
  const { projectId } = useParams()
  const [activeTab, setActiveTab] = useState('explorer')
  const [selectedFile, setSelectedFile] = useState<string | null>('/src/App.tsx')
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [panelOpen, setPanelOpen] = useState('terminal')

  return (
    <div className="h-full flex flex-col overflow-hidden">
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
            {tabs.map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={cn(
                  'tab flex-1',
                  activeTab === tab.id && 'tab-active'
                )}
                title={sidebarOpen ? undefined : tab.name}
              >
                <tab.icon className="h-4 w-4" />
                {sidebarOpen && <span>{tab.name}</span>}
              </button>
            ))}
          </div>

          <div className="flex-1 overflow-y-auto p-2">
            {activeTab === 'explorer' && (
              <div>
                <FileTreeItem
                  item={mockFileTree}
                  onClick={setSelectedFile}
                  selectedPath={selectedFile}
                />
              </div>
            )}
            {activeTab === 'search' && (
              <div className="text-center py-8 text-dark-textMuted">
                Search functionality coming soon
              </div>
            )}
            {activeTab === 'git' && (
              <div className="text-center py-8 text-dark-textMuted">
                Git integration coming soon
              </div>
            )}
          </div>
        </aside>

        {/* Editor Area */}
        <div className="flex-1 flex flex-col overflow-hidden">
          {/* Editor Tabs */}
          <div className="h-9 flex items-center border-b border-dark-border bg-dark-bgSecondary px-2 overflow-x-auto">
            <div className="flex gap-1">
              <button className={cn(
                'flex items-center gap-1.5 px-3 py-1.5 rounded-t-lg text-sm font-medium transition-colors',
                'border-b-2 border-transparent',
                selectedFile === '/src/App.tsx' 
                  ? 'text-dark-text border-primary-500 bg-dark-bg' 
                  : 'text-dark-textSecondary hover:text-dark-text hover:bg-dark-bgTertiary'
              )}>
                <FileCode className="h-3.5 w-3.5" />
                App.tsx
                <button className="ml-1 p-0.5 hover:bg-dark-border rounded" aria-label="Close tab">×</button>
              </button>
              <button className={cn(
                'flex items-center gap-1.5 px-3 py-1.5 rounded-t-lg text-sm font-medium transition-colors',
                'border-b-2 border-transparent',
                'text-dark-textSecondary hover:text-dark-text hover:bg-dark-bgTertiary'
              )}>
                <FileCode className="h-3.5 w-3.5" />
                Sidebar.tsx
                <button className="ml-1 p-0.5 hover:bg-dark-border rounded" aria-label="Close tab">×</button>
              </button>
            </div>
            <button className="ml-2 btn-ghost p-1.5" title="New File">
              <Plus className="h-4 w-4" />
            </button>
          </div>

          {/* Editor Content */}
          <div className="flex-1 relative overflow-hidden">
            <div className="code-block h-full">
              <pre className="text-dark-text">{`import React from 'react'
import { BrowserRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { App } from './App'
import './index.css'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
})

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>
)`}</pre>
            </div>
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
            {[
              { id: 'assistant', name: 'AI Assistant', icon: Bot },
              { id: 'terminal', name: 'Terminal', icon: Terminal },
              { id: 'problems', name: 'Problems', icon: Search },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setPanelOpen(tab.id)}
                className={cn(
                  'tab flex-1',
                  panelOpen === tab.id && 'tab-active'
                )}
              >
                <tab.icon className="h-4 w-4" />
                <span>{tab.name}</span>
              </button>
            ))}
          </div>
          <div className="flex-1 overflow-hidden">
            {panelOpen === 'assistant' && (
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
            {panelOpen === 'terminal' && (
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
            {panelOpen === 'problems' && (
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