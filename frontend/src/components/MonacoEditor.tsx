import { useEffect, useRef, useCallback, useState } from 'react'
import Editor from '@monaco-editor/react'
import { useQuery, useMutation } from '@tanstack/react-query'
import { api, FileTreeItem } from '../services/api'
import { Save, X, FileText, ChevronDown, Plus, FolderPlus, Edit2, Trash2 } from 'lucide-react'
import { cn } from '../utils/cn'

export interface FileTab {
  path: string
  name: string
  language: string
  content: string
  isDirty: boolean
  isActive: boolean
}

interface MonacoEditorProps {
  projectId: string
  activeFile: FileTab | null
  onTabSave: (path: string, content: string) => void
  onContentChange: (path: string, content: string) => void
}

const languageMap: Record<string, string> = {
  '.py': 'python',
  '.js': 'javascript',
  '.jsx': 'javascript',
  '.ts': 'typescript',
  '.tsx': 'typescript',
  '.json': 'json',
  '.yaml': 'yaml',
  '.yml': 'yaml',
  '.md': 'markdown',
  '.txt': 'plaintext',
  '.toml': 'toml',
  '.ini': 'ini',
  '.cfg': 'ini',
  '.conf': 'ini',
  '.sh': 'shell',
  '.bash': 'shell',
  '.zsh': 'shell',
  '.fish': 'shell',
  '.dockerfile': 'dockerfile',
  '.gitignore': 'gitignore',
  '.env': 'plaintext',
  '.sql': 'sql',
  '.graphql': 'graphql',
  '.proto': 'protobuf',
  '.rs': 'rust',
  '.go': 'go',
  '.java': 'java',
  '.kt': 'kotlin',
  '.swift': 'swift',
  '.cpp': 'cpp',
  '.cc': 'cpp',
  '.cxx': 'cpp',
  '.c': 'c',
  '.h': 'c',
  '.hpp': 'cpp',
  '.cs': 'csharp',
  '.php': 'php',
  '.rb': 'ruby',
  '.pl': 'perl',
  '.lua': 'lua',
  '.r': 'r',
  '.m': 'objective-c',
  '.scala': 'scala',
  '.clj': 'clojure',
  '.ex': 'elixir',
  '.exs': 'elixir',
  '.elm': 'elm',
  '.hs': 'haskell',
  '.ml': 'ocaml',
  '.fs': 'fsharp',
  '.vim': 'vim',
  '.ps1': 'powershell',
  '.bat': 'bat',
  '.cmd': 'bat',
  '.html': 'html',
  '.htm': 'html',
  '.css': 'css',
  '.scss': 'scss',
  '.sass': 'scss',
  '.less': 'less',
  '.xml': 'xml',
  '.svg': 'xml',
}

export function detectLanguage(filename: string): string {
  const ext = '.' + filename.split('.').pop()?.toLowerCase()
  return languageMap[ext || ''] || 'plaintext'
}

export function MonacoEditor({ 
  projectId, 
  activeFile, 
  onTabSave,
  onContentChange 
}: MonacoEditorProps) {
  const editorRef = useRef<any>(null)
  const [isSaving, setIsSaving] = useState(false)

  // Fetch file content when active file changes
  const { data: fileData } = useQuery({
    queryKey: ['fileContent', projectId, activeFile?.path],
    queryFn: async () => {
      if (!activeFile?.path) return null
      return api.getFileContent(projectId, activeFile.path)
    },
    enabled: !!activeFile?.path && !activeFile.content,
    staleTime: 0,
  })

  // Update editor when file data loads
  useEffect(() => {
    if (fileData && editorRef.current && activeFile) {
      const model = editorRef.current.getModel()
      if (model && model.getValue() !== fileData.content) {
        model.setValue(fileData.content)
        // Mark as clean after loading
        onContentChange(activeFile.path, fileData.content)
      }
    }
  }, [fileData, activeFile])

  // Save mutation
  const saveMutation = useMutation({
    mutationFn: async ({ path, content }: { path: string; content: string }) => {
      return api.request('PUT', `/projects/${projectId}/files/content`, {
        path,
        content,
      })
    },
    onSuccess: () => {
      setIsSaving(false)
      if (activeFile) {
        onTabSave(activeFile.path, activeFile.content)
      }
    },
    onError: () => {
      setIsSaving(false)
    },
  })

  const handleSave = useCallback(() => {
    if (activeFile && activeFile.isDirty) {
      setIsSaving(true)
      saveMutation.mutate({ path: activeFile.path, content: activeFile.content })
    }
  }, [activeFile, saveMutation])

  const handleEditorChange = useCallback((value: string | undefined) => {
    if (activeFile && value !== undefined) {
      onContentChange(activeFile.path, value)
    }
  }, [activeFile, onContentChange])

  const handleEditorMount = useCallback((editor: any) => {
    editorRef.current = editor
    
    // Load content if we have it
    if (activeFile?.content && editor.getModel()) {
      editor.getModel().setValue(activeFile.content)
    }
  }, [activeFile])

  if (!activeFile) {
    return (
      <div className="flex-1 flex items-center justify-center bg-dark-bg p-4">
        <div className="text-center text-dark-textMuted py-4">
          <FileText className="h-12 w-12 mx-auto mb-6 opacity-30" />
          <p className="text-lg">No file opened</p>
          <p className="text-sm mt-1">Select a file from the explorer to start editing</p>
        </div>
      </div>
    )
  }

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      {/* Editor Toolbar */}
      <div className="h-8 flex items-center justify-between px-3 border-b border-dark-border bg-dark-bgSecondary">
        <div className="flex items-center gap-2">
          <span className="text-sm font-medium text-dark-text truncate max-w-[200px]">
            {activeFile.name}
          </span>
          {activeFile.isDirty && (
            <span className="badge badge-warning text-xs">Modified</span>
          )}
          <span className="badge badge-ghost text-xs">
            {activeFile.language}
          </span>
        </div>
        <div className="flex items-center gap-1">
          <button
            onClick={handleSave}
            disabled={isSaving || !activeFile.isDirty}
            className={cn(
              'btn-ghost p-1.5 transition-colors',
              activeFile.isDirty ? 'text-dark-text' : 'text-dark-textMuted opacity-50'
            )}
            title="Save (Ctrl+S)"
          >
            <Save className={cn('h-4 w-4', isSaving && 'animate-spin')} />
          </button>
        </div>
      </div>

      {/* Monaco Editor */}
      <div className="flex-1 relative overflow-hidden">
        <Editor
          height="100%"
          language={activeFile.language}
          theme="vs-dark"
          value={activeFile.content}
          onChange={handleEditorChange}
          onMount={handleEditorMount}
          options={{
            minimap: { enabled: true },
            lineNumbers: 'on',
            fontSize: 14,
            fontFamily: '"JetBrains Mono", "Fira Code", monospace',
            tabSize: 2,
            insertSpaces: true,
            wordWrap: 'on',
            automaticLayout: true,
            scrollBeyondLastLine: false,
            smoothScrolling: true,
            cursorBlinking: 'smooth',
            cursorSmoothCaretAnimation: 'on',
            renderLineHighlight: 'all',
            bracketPairColorization: { enabled: true },
            guides: { bracketPairs: true },
            folding: true,
            matchBrackets: 'always',
            autoClosingBrackets: 'always',
            autoClosingQuotes: 'always',
            formatOnPaste: true,
            formatOnType: true,
          }}
        />
      </div>
    </div>
  )
}

// Tab Bar Component
interface EditorTabsProps {
  tabs: FileTab[]
  onTabClick: (path: string) => void
  onTabClose: (path: string, e: React.MouseEvent) => void
}

export function EditorTabs({ tabs, onTabClick, onTabClose }: EditorTabsProps) {
  return (
    <div className="h-9 flex items-center border-b border-dark-border bg-dark-bgSecondary px-2 overflow-x-auto">
      <div className="flex gap-1 min-w-max">
        {tabs.map((tab) => (
          <button
            key={tab.path}
            onClick={() => onTabClick(tab.path)}
            onMouseDown={(e) => e.stopPropagation()}
            className={cn(
              'flex items-center gap-1.5 px-3 py-1.5 rounded-t-lg text-sm font-medium transition-colors',
              'border-b-2 border-transparent',
              'relative',
              tab.isActive
                ? 'text-dark-text border-primary-500 bg-dark-bg'
                : 'text-dark-textSecondary hover:text-dark-text hover:bg-dark-bgTertiary'
            )}
            style={{ minWidth: '120px', maxWidth: '200px' }}
          >
            <FileText className="h-3.5 w-3.5 flex-shrink-0" />
            <span className="truncate flex-1">{tab.name}</span>
            {tab.isDirty && (
              <span className="w-1.5 h-1.5 rounded-full bg-warning flex-shrink-0" />
            )}
            <button
              onClick={(e) => onTabClose(tab.path, e)}
              className="ml-1 p-0.5 hover:bg-dark-border rounded opacity-0 hover:opacity-100 transition-opacity flex-shrink-0"
              aria-label="Close tab"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </button>
        ))}
        <button className="btn-ghost p-1.5 ml-2 flex-shrink-0" title="New File">
          <span className="text-dark-textSecondary">+</span>
        </button>
      </div>
    </div>
  )
}

// File Tree Component with API integration
interface FileTreeProps {
  projectId: string
  selectedPath: string | null
  onFileClick: (path: string) => void
  onFolderToggle: (path: string) => void
  expandedFolders: Set<string>
  onCreateFile?: (parentPath: string) => void
  onCreateFolder?: (parentPath: string) => void
  onRename?: (oldPath: string) => void
  onDelete?: (path: string) => void
}

export function FileTree({ projectId, selectedPath, onFileClick, onFolderToggle, expandedFolders, onCreateFile, onCreateFolder, onRename, onDelete }: FileTreeProps) {
  const { data, isLoading } = useQuery<FileTreeItem[]>({
    queryKey: ['fileTree', projectId],
    queryFn: async () => {
      const response = await api.getFileTree(projectId)
      return response.tree
    },
    staleTime: 30000,
  })

  const [contextMenu, setContextMenu] = useState<{ x: number; y: number; path: string; isDirectory: boolean } | null>(null)

  const handleContextMenu = (e: React.MouseEvent, item: any) => {
    e.preventDefault()
    e.stopPropagation()
    setContextMenu({ x: e.clientX, y: e.clientY, path: item.path, isDirectory: item.type === 'directory' })
  }

  const handleCreateFile = () => {
    if (contextMenu && onCreateFile) {
      onCreateFile(contextMenu.path)
    }
    setContextMenu(null)
  }

  const handleCreateFolder = () => {
    if (contextMenu && onCreateFolder) {
      onCreateFolder(contextMenu.path)
    }
    setContextMenu(null)
  }

  const handleRename = () => {
    if (contextMenu && onRename) {
      onRename(contextMenu.path)
    }
    setContextMenu(null)
  }

  const handleDelete = () => {
    if (contextMenu && onDelete) {
      onDelete(contextMenu.path)
    }
    setContextMenu(null)
  }

  // Close context menu on click outside
  useEffect(() => {
    const handleClick = () => setContextMenu(null)
    document.addEventListener('click', handleClick)
    return () => document.removeEventListener('click', handleClick)
  }, [])

  const renderTree = (items: any[], depth = 0) => {
    return items.map((item: any) => {
      const isExpanded = expandedFolders.has(item.path)
      const isSelected = selectedPath === item.path
      const hasChildren = item.type === 'directory' && item.children && item.children.length > 0

      return (
        <div key={item.path}>
          <button
            onClick={(e) => {
              e.stopPropagation()
              if (hasChildren) {
                onFolderToggle(item.path)
              } else {
                onFileClick(item.path)
              }
            }}
            onContextMenu={(e) => handleContextMenu(e, item)}
            className={cn(
              'w-full flex items-center gap-2 px-2 py-1.5 rounded text-sm transition-colors',
              'hover:bg-dark-bgTertiary',
              isSelected && 'bg-dark-bg text-dark-text',
              depth > 0 && 'pl-6'
            )}
            style={{ paddingLeft: `${12 + depth * 12}px` }}
          >
            {hasChildren && (
              <ChevronDown 
                className={cn('h-4 w-4 transition-transform flex-shrink-0', isExpanded && 'rotate-90')} 
              />
            )}
            {!hasChildren && <span className="w-4 flex-shrink-0" />}
            <span className="truncate flex-1">{item.name}</span>
          </button>
          {hasChildren && isExpanded && (
            <div>{renderTree(item.children, depth + 1)}</div>
          )}
        </div>
      )
    })
  }

  if (isLoading) {
    return <div className="p-4 text-center text-dark-textMuted">Loading...</div>
  }

  return (
    <>
      <div>{data ? renderTree(data) : <div className="p-4 text-center text-dark-textMuted">No files</div>}</div>
      {contextMenu && (
        <div
          className="context-menu fixed z-50 bg-dark-bgSecondary border border-dark-border rounded-lg shadow-lg py-1 min-w-[160px]"
          style={{ left: contextMenu.x, top: contextMenu.y }}
          role="menu"
        >
          <button
            onClick={handleCreateFile}
            className="w-full flex items-center gap-2 px-3 py-2 text-sm text-dark-text hover:bg-dark-bgTertiary"
            role="menuitem"
          >
            <Plus className="h-4 w-4" />
            New File
          </button>
          <button
            onClick={handleCreateFolder}
            className="w-full flex items-center gap-2 px-3 py-2 text-sm text-dark-text hover:bg-dark-bgTertiary"
            role="menuitem"
          >
            <FolderPlus className="h-4 w-4" />
            New Folder
          </button>
          <div className="border-t border-dark-border my-1" />
          <button
            onClick={handleRename}
            className="w-full flex items-center gap-2 px-3 py-2 text-sm text-dark-text hover:bg-dark-bgTertiary"
            role="menuitem"
          >
            <Edit2 className="h-4 w-4" />
            Rename
          </button>
          <button
            onClick={handleDelete}
            className="w-full flex items-center gap-2 px-3 py-2 text-sm text-dark-text hover:bg-dark-bgTertiary text-destructive"
            role="menuitem"
          >
            <Trash2 className="h-4 w-4" />
            Delete
          </button>
        </div>
      )}
    </>
  )
}
