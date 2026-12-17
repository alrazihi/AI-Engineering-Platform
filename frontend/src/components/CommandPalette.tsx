import { useState, useEffect, useRef, useMemo } from 'react'
import { Command as CommandIcon, Keyboard, Search as SearchIcon, Terminal, GitBranch, Bot, FileCode, Save, FolderPlus, Settings } from 'lucide-react'
import { cn } from '../utils/cn'

interface CommandItem {
  id: string
  label: string
  description: string
  icon?: React.ReactNode
  shortcut?: string
  category: string
  action: () => void
  keywords?: string[]
}

interface CommandPaletteProps {
  isOpen: boolean
  onClose: () => void
  onNewFile: () => void
  onNewFolder: () => void
  onSave: () => void
  onSaveAll: () => void
  onToggleTerminal: () => void
  onToggleGit: () => void
  onToggleAI: () => void
  onToggleExplorer: () => void
  onOpenSettings: () => void
  onSearchFiles: () => void
  onSearchSymbols: () => void
  onRunCommand: () => void
}

const commands: Omit<CommandItem, 'action'>[] = [
  // File operations
  { id: 'file.new', label: 'New File', description: 'Create a new file', icon: <FileCode className="h-4 w-4" />, shortcut: 'Ctrl+N', category: 'File', keywords: ['create', 'add'] },
  { id: 'file.newFolder', label: 'New Folder', description: 'Create a new folder', icon: <FolderPlus className="h-4 w-4" />, category: 'File', keywords: ['create', 'directory'] },
  { id: 'file.save', label: 'Save', description: 'Save current file', icon: <Save className="h-4 w-4" />, shortcut: 'Ctrl+S', category: 'File', keywords: ['write'] },
  { id: 'file.saveAll', label: 'Save All', description: 'Save all open files', icon: <Save className="h-4 w-4" />, shortcut: 'Ctrl+K S', category: 'File', keywords: ['write all'] },
  
  // Edit operations
  { id: 'edit.undo', label: 'Undo', description: 'Undo last action', shortcut: 'Ctrl+Z', category: 'Edit', keywords: ['revert'] },
  { id: 'edit.redo', label: 'Redo', description: 'Redo last action', shortcut: 'Ctrl+Shift+Z', category: 'Edit', keywords: ['repeat'] },
  { id: 'edit.find', label: 'Find', description: 'Find in current file', shortcut: 'Ctrl+F', category: 'Edit', keywords: ['search'] },
  { id: 'edit.replace', label: 'Replace', description: 'Replace in current file', shortcut: 'Ctrl+H', category: 'Edit', keywords: ['substitute'] },
  
  // Search operations
  { id: 'search.files', label: 'Search Files', description: 'Search files by name', icon: <SearchIcon className="h-4 w-4" />, shortcut: 'Ctrl+P', category: 'Search', keywords: ['goto', 'open', 'quick open'] },
  { id: 'search.symbols', label: 'Search Symbols', description: 'Search code symbols', icon: <SearchIcon className="h-4 w-4" />, shortcut: 'Ctrl+Shift+O', category: 'Search', keywords: ['go to symbol'] },
  { id: 'search.text', label: 'Search Text', description: 'Search text across files', icon: <SearchIcon className="h-4 w-4" />, shortcut: 'Ctrl+Shift+F', category: 'Search', keywords: ['grep', 'find in files'] },
  
  // View operations
  { id: 'view.toggleExplorer', label: 'Toggle Explorer', description: 'Show/hide file explorer', icon: <FileCode className="h-4 w-4" />, shortcut: 'Ctrl+B', category: 'View', keywords: ['sidebar', 'files'] },
  { id: 'view.toggleTerminal', label: 'Toggle Terminal', description: 'Show/hide terminal', icon: <Terminal className="h-4 w-4" />, shortcut: 'Ctrl+`', category: 'View', keywords: ['console', 'shell'] },
  { id: 'view.toggleGit', label: 'Toggle Source Control', description: 'Show/hide Git panel', icon: <GitBranch className="h-4 w-4" />, shortcut: 'Ctrl+Shift+G', category: 'View', keywords: ['git', 'version control'] },
  { id: 'view.toggleAI', label: 'Toggle AI Assistant', description: 'Show/hide AI assistant', icon: <Bot className="h-4 w-4" />, shortcut: 'Ctrl+Shift+A', category: 'View', keywords: ['assistant', 'copilot'] },
  
  // Terminal
  { id: 'terminal.new', label: 'New Terminal', description: 'Create new terminal', shortcut: 'Ctrl+Shift+`', category: 'Terminal', keywords: ['shell', 'console'] },
  { id: 'terminal.runCommand', label: 'Run Command', description: 'Run a command in terminal', icon: <Terminal className="h-4 w-4" />, shortcut: 'Ctrl+Shift+P', category: 'Terminal', keywords: ['execute', 'task'] },
  
  // Git
  { id: 'git.commit', label: 'Commit Changes', description: 'Commit staged changes', shortcut: 'Ctrl+Alt+C', category: 'Git', keywords: ['save', 'checkpoint'] },
  { id: 'git.push', label: 'Push', description: 'Push commits to remote', category: 'Git', keywords: ['publish', 'upload'] },
  { id: 'git.pull', label: 'Pull', description: 'Pull changes from remote', category: 'Git', keywords: ['fetch', 'update'] },
  { id: 'git.branch', label: 'Switch Branch', description: 'Switch git branch', category: 'Git', keywords: ['checkout', 'change branch'] },
  
  // AI Assistant
  { id: 'ai.chat', label: 'Chat with AI', description: 'Open AI chat panel', icon: <Bot className="h-4 w-4" />, shortcut: 'Ctrl+L', category: 'AI Assistant', keywords: ['ask', 'question'] },
  { id: 'ai.explain', label: 'Explain Code', description: 'Explain selected code', icon: <Bot className="h-4 w-4" />, category: 'AI Assistant', keywords: ['understand', 'document'] },
  { id: 'ai.generate', label: 'Generate Code', description: 'Generate code from prompt', icon: <Bot className="h-4 w-4" />, category: 'AI Assistant', keywords: ['create', 'write'] },
  { id: 'ai.refactor', label: 'Refactor Code', description: 'Refactor selected code', icon: <Bot className="h-4 w-4" />, category: 'AI Assistant', keywords: ['improve', 'clean'] },
  
  // Settings
  { id: 'settings.open', label: 'Open Settings', description: 'Open user settings', icon: <Settings className="h-4 w-4" />, shortcut: 'Ctrl+,', category: 'Settings', keywords: ['preferences', 'config'] },
  { id: 'settings.keyboard', label: 'Keyboard Shortcuts', description: 'Open keyboard shortcuts', icon: <Keyboard className="h-4 w-4" />, shortcut: 'Ctrl+K Ctrl+S', category: 'Settings', keywords: ['keybindings', 'hotkeys'] },
]

export function CommandPalette({
  isOpen,
  onClose,
  onNewFile,
  onNewFolder,
  onSave,
  onSaveAll,
  onToggleTerminal,
  onToggleGit,
  onToggleAI,
  onToggleExplorer,
  onOpenSettings,
  onSearchFiles,
  onSearchSymbols,
  onRunCommand,
}: CommandPaletteProps) {
  const [query, setQuery] = useState('')
  const [selectedIndex, setSelectedIndex] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)
  const listRef = useRef<HTMLDivElement>(null)

  // Build command items with actions
  const commandItems: CommandItem[] = useMemo(() => [
    ...commands.map(cmd => ({
      ...cmd,
      action: () => {
        switch (cmd.id) {
          case 'file.new': onNewFile(); break
          case 'file.newFolder': onNewFolder(); break
          case 'file.save': onSave(); break
          case 'file.saveAll': onSaveAll(); break
          case 'view.toggleTerminal': onToggleTerminal(); break
          case 'view.toggleGit': onToggleGit(); break
          case 'view.toggleAI': onToggleAI(); break
          case 'view.toggleExplorer': onToggleExplorer(); break
          case 'settings.open': onOpenSettings(); break
          case 'search.files': onSearchFiles(); break
          case 'search.symbols': onSearchSymbols(); break
          case 'terminal.runCommand': onRunCommand(); break
          default: break
        }
        onClose()
      },
    })),
  ], [onNewFile, onNewFolder, onSave, onSaveAll, onToggleTerminal, onToggleGit, onToggleAI, onToggleExplorer, onOpenSettings, onSearchFiles, onSearchSymbols, onRunCommand, onClose])

  // Filter commands based on query
  const filteredCommands = useMemo(() => {
    if (!query) return commandItems
    const q = query.toLowerCase()
    return commandItems.filter(cmd => 
      cmd.label.toLowerCase().includes(q) ||
      cmd.description.toLowerCase().includes(q) ||
      cmd.category.toLowerCase().includes(q) ||
      cmd.shortcut?.toLowerCase().includes(q) ||
      cmd.keywords?.some(k => k.toLowerCase().includes(q))
    )
  }, [commandItems, query])

  // Group by category
  const groupedCommands = useMemo(() => {
    const groups: Record<string, CommandItem[]> = {}
    filteredCommands.forEach(cmd => {
      if (!groups[cmd.category]) groups[cmd.category] = []
      groups[cmd.category].push(cmd)
    })
    return groups
  }, [filteredCommands])

  // Handle keyboard navigation
  useEffect(() => {
    if (!isOpen) return
    const handleKeyDown = (e: KeyboardEvent) => {
      const flatCommands = Object.values(groupedCommands).flat()
      if (!flatCommands.length) return

      switch (e.key) {
        case 'ArrowDown':
          e.preventDefault()
          setSelectedIndex(prev => Math.min(prev + 1, flatCommands.length - 1))
          break
        case 'ArrowUp':
          e.preventDefault()
          setSelectedIndex(prev => Math.max(prev - 1, 0))
          break
        case 'Enter':
          e.preventDefault()
          flatCommands[selectedIndex]?.action()
          break
        case 'Escape':
          onClose()
          break
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, groupedCommands, selectedIndex, onClose])

  // Reset on open/close
  useEffect(() => {
    if (isOpen) {
      setQuery('')
      setSelectedIndex(0)
      setTimeout(() => inputRef.current?.focus(), 0)
    }
  }, [isOpen])

  if (!isOpen) return null

  const flatCommands = Object.values(groupedCommands).flat()

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-16 bg-black/50 backdrop-blur-sm" onClick={onClose}>
      <div className="w-full max-w-2xl bg-dark-bgSecondary border border-dark-border rounded-xl shadow-2xl overflow-hidden" onClick={e => e.stopPropagation()}>
        {/* Header */}
        <div className="flex items-center gap-3 p-4 border-b border-dark-border">
          <CommandIcon className="h-5 w-5 text-primary-500" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Type a command or search..."
            className="flex-1 bg-transparent border-none outline-none text-dark-text text-lg placeholder-dark-textMuted"
            autoFocus
            spellCheck={false}
          />
          <kbd className="px-2 py-1 text-xs text-dark-textMuted bg-dark-bg border border-dark-border rounded">
            <CommandIcon className="h-3 w-3 mr-1" /> P
          </kbd>
        </div>

        {/* Results */}
        <div ref={listRef} className="max-h-96 overflow-y-auto">
          {flatCommands.length === 0 ? (
            <div className="p-8 text-center text-dark-textMuted">
              <SearchIcon className="h-8 w-8 mx-auto mb-2 opacity-30" />
              <p>No commands found</p>
              <p className="text-sm mt-1">Try a different search term</p>
            </div>
          ) : (
            Object.entries(groupedCommands).map(([category, cmds]) => (
              <div key={category} className="border-t border-dark-border first:border-t-0">
                <div className="px-4 py-2 text-xs font-semibold text-dark-textMuted uppercase tracking-wider bg-dark-bg/50">
                  {category}
                </div>
                {cmds.map((cmd) => {
                  const globalIndex = flatCommands.indexOf(cmd)
                  const isSelected = globalIndex === selectedIndex
                  return (
                    <button
                      key={cmd.id}
                      onClick={cmd.action}
                      onMouseEnter={() => setSelectedIndex(globalIndex)}
                      className={cn(
                        'w-full flex items-center gap-3 px-4 py-2.5 text-left transition-colors',
                        isSelected && 'bg-dark-bgTertiary'
                      )}
                    >
                      {cmd.icon && <span className="h-5 w-5 flex-shrink-0 text-dark-textMuted">{cmd.icon}</span>}
                      <div className="flex-1 min-w-0">
                        <div className="text-dark-text font-medium truncate">{cmd.label}</div>
                        <div className="text-xs text-dark-textMuted truncate">{cmd.description}</div>
                      </div>
                      {cmd.shortcut && (
                        <kbd className="px-2 py-0.5 text-xs text-dark-textMuted bg-dark-bg border border-dark-border rounded font-mono flex-shrink-0">
                          {cmd.shortcut}
                        </kbd>
                      )}
                    </button>
                  )
                })}
              </div>
            ))
          )}
        </div>

        {/* Footer hint */}
        <div className="px-4 py-3 border-t border-dark-border text-center text-xs text-dark-textMuted">
          <kbd className="px-2 py-0.5 bg-dark-bg rounded border border-dark-border">↑↓</kbd> Navigate &nbsp;
          <kbd className="px-2 py-0.5 bg-dark-bg rounded border border-dark-border">Enter</kbd> Execute &nbsp;
          <kbd className="px-2 py-0.5 bg-dark-bg rounded border border-dark-border">Esc</kbd> Close
        </div>
      </div>
    </div>
  )
}