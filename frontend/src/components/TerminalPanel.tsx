import { useEffect, useRef, useState, useCallback } from 'react'
import { Terminal as XtermTerminal } from 'xterm'
import { FitAddon } from 'xterm-addon-fit'
import { WebLinksAddon } from 'xterm-addon-web-links'
import { TerminalSquare, X, Minimize2, Trash2, Copy } from 'lucide-react'
import { api } from '../services/api'
import { cn } from '../utils/cn'

interface TerminalPanelProps {
  projectId: string
  environmentId?: string
  onClose?: () => void
  onMaximize?: () => void
  isMaximized?: boolean
  className?: string
}

interface Environment {
  id: string
  name: string
  image: string
  status: string
  cpu_limit: number
  memory_limit_mb: number
  is_default: boolean
}

interface Session {
  id: string
  name: string
  status: string
}

export function TerminalPanel({ 
  projectId, 
  environmentId, 
  onClose, 
  onMaximize, 
  isMaximized = false,
  className 
}: TerminalPanelProps) {
  const terminalRef = useRef<HTMLDivElement>(null)
  const xtermRef = useRef<XtermTerminal | null>(null)
  const fitAddonRef = useRef<FitAddon | null>(null)
  const websocketRef = useRef<WebSocket | null>(null)
  const sessionIdRef = useRef<string | null>(null)
  const [isConnected, setIsConnected] = useState(false)
  const [isConnecting, setIsConnecting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const commandBufferRef = useRef<string>('')

  // Initialize xterm
  useEffect(() => {
    if (!terminalRef.current || xtermRef.current) return

    const term = new XtermTerminal({
      cursorBlink: true,
      cursorStyle: 'block',
      fontSize: 13,
      fontFamily: '"JetBrains Mono", "Fira Code", monospace',
      theme: {
        background: '#1e1e2e',
        foreground: '#cdd6f4',
        cursor: '#f5e0dc',
        cursorAccent: '#1e1e2e',
        selectionBackground: '#585b70',
        black: '#1e1e2e',
        red: '#f38ba8',
        green: '#a6e3a1',
        yellow: '#f9e2af',
        blue: '#89b4fa',
        magenta: '#f5c2e7',
        cyan: '#94e2d5',
        white: '#bac2de',
        brightBlack: '#6c7086',
        brightRed: '#f38ba8',
        brightGreen: '#a6e3a1',
        brightYellow: '#f9e2af',
        brightBlue: '#89b4fa',
        brightMagenta: '#f5c2e7',
        brightCyan: '#94e2d5',
        brightWhite: '#a6adc8',
      },
      convertEol: true,
      scrollback: 10000,
      allowProposedApi: true,
    })

    const fitAddon = new FitAddon()
    term.loadAddon(fitAddon)
    term.loadAddon(new WebLinksAddon())

    term.open(terminalRef.current)
    fitAddon.fit()

    xtermRef.current = term
    fitAddonRef.current = fitAddon

    // Capture terminal input: accumulate chars until Enter, then send command
    term.onData((data: string) => {
      if (websocketRef.current?.readyState !== WebSocket.OPEN) return
      commandBufferRef.current += data
      if (/\r|\n/.test(data)) {
        const cmd = commandBufferRef.current.trim()
        commandBufferRef.current = ''
        websocketRef.current.send(JSON.stringify({ type: 'command', command: cmd, timeout: 30 }))
      }
    })

    const handleResize = () => {
      fitAddon.fit()
      if (websocketRef.current?.readyState === WebSocket.OPEN && sessionIdRef.current) {
        const cols = term.cols
        const rows = term.rows
        websocketRef.current.send(JSON.stringify({ type: 'resize', cols, rows }))
      }
    }

    window.addEventListener('resize', handleResize)

    return () => {
      window.removeEventListener('resize', handleResize)
      term.dispose()
      xtermRef.current = null
      fitAddonRef.current = null
    }
  }, [])

  // Connect to terminal session
  const connect = useCallback(async () => {
    if (isConnecting || isConnected) return
    
    setIsConnecting(true)
    setError(null)

    try {
      let envId = environmentId
      if (!envId) {
        const envs = await api.request<Environment[]>('GET', `/terminal/projects/${projectId}/environments`)
        const defaultEnv = envs.find((e) => e.is_default) || envs[0]
        if (defaultEnv) {
          envId = defaultEnv.id
          if (defaultEnv.status !== 'running') {
            await api.request('POST', `/terminal/environments/${envId}/start`)
          }
        }
      }

      if (!envId) {
        throw new Error('No execution environment available')
      }

      const session = await api.request<Session>('POST', `/terminal/environments/${envId}/sessions`, {
        name: 'Terminal',
        shell: 'bash',
        cols: 80,
        rows: 24,
      })
      
      sessionIdRef.current = session.id

      const token = localStorage.getItem('access_token') || ''
      const wsUrl = `${import.meta.env.VITE_WS_URL || 'ws://localhost:8000'}/api/v1/terminal/sessions/${session.id}/stream?token=${token}`
      const ws = new WebSocket(wsUrl)
      websocketRef.current = ws

      ws.onopen = () => {
        setIsConnected(true)
        setIsConnecting(false)
        if (xtermRef.current && fitAddonRef.current) {
          ws.send(JSON.stringify({ type: 'resize', cols: xtermRef.current.cols, rows: xtermRef.current.rows }))
        }
      }

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)
          if (msg.type === 'output') {
            if (xtermRef.current) {
              xtermRef.current.write(msg.chunk)
            }
          } else if (msg.type === 'complete') {
            if (xtermRef.current) {
              xtermRef.current.write(`\r\n[Process exited with code ${msg.exit_code}]\r\n`)
            }
            setIsConnected(false)
          } else if (msg.type === 'error') {
            setError(msg.message)
            if (xtermRef.current) {
              xtermRef.current.write(`\r\n[Error: ${msg.message}]\r\n`)
            }
          } else if (msg.type === 'resize') {
            if (xtermRef.current && fitAddonRef.current) {
              fitAddonRef.current.fit()
            }
          }
        } catch {
          if (xtermRef.current) {
            xtermRef.current.write(event.data)
          }
        }
      }

      ws.onerror = () => {
        setError('WebSocket connection error')
        setIsConnecting(false)
      }

      ws.onclose = () => {
        setIsConnected(false)
        setIsConnecting(false)
        if (xtermRef.current) {
          xtermRef.current.write('\r\n[Connection closed]\r\n')
        }
      }

    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to connect')
      setIsConnecting(false)
    }
  }, [projectId, environmentId, isConnecting, isConnected])

  const disconnect = useCallback(() => {
    if (websocketRef.current) {
      websocketRef.current.close()
      websocketRef.current = null
    }
    sessionIdRef.current = null
    setIsConnected(false)
  }, [])

  const clearTerminal = useCallback(() => {
    xtermRef.current?.clear()
  }, [])

  const copySelection = useCallback(() => {
    const selection = xtermRef.current?.getSelection()
    if (selection) {
      navigator.clipboard.writeText(selection)
    }
  }, [])

  const handleMaximize = useCallback(() => {
    if (onMaximize) onMaximize()
  }, [onMaximize])

  // Auto-connect on mount
  useEffect(() => {
    connect()
    return () => disconnect()
  }, [connect, disconnect])

  const renderHeader = (): JSX.Element => (
    <div className="h-9 flex items-center justify-between px-3 border-b border-dark-border bg-dark-bgSecondary">
      <div className="flex items-center gap-2">
        <TerminalSquare className="h-4 w-4 text-primary-500" />
        <span className="font-medium text-dark-text text-sm">Terminal</span>
        <span className={cn(
          'px-1.5 py-0.5 text-xs rounded',
          isConnected ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-500'
        )}>
          {isConnected ? '●' : isConnecting ? '◐' : '○'}
        </span>
      </div>
      <div className="flex items-center gap-1">
        <button onClick={copySelection} className="btn-ghost p-1" title="Copy"><Copy className="h-3.5 w-3.5" /></button>
        <button onClick={clearTerminal} className="btn-ghost p-1" title="Clear"><Trash2 className="h-3.5 w-3.5" /></button>
        {isMaximized && <button onClick={handleMaximize} className="btn-ghost p-1" title="Minimize"><Minimize2 className="h-3.5 w-3.5" /></button>}
        {onClose && <button onClick={onClose} className="btn-ghost p-1" title="Close"><X className="h-3.5 w-3.5" /></button>}
      </div>
    </div>
  )

  const renderContent = () => (
    <div className="flex flex-col h-full">
      {renderHeader()}
      <div className="flex-1 relative overflow-hidden">
        <div ref={terminalRef} className="h-full w-full" />
        
        {isConnecting && (
          <div className="absolute inset-0 flex items-center justify-center bg-dark-bg/90 z-10">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-500" />
          </div>
        )}

        {error && !isConnected && (
          <div className="absolute inset-0 flex flex-col items-center justify-center p-4 bg-dark-bg/95 z-10">
            <div className="text-red-400 mb-2">Connection Error</div>
            <div className="text-dark-textMuted text-sm mb-4">{error}</div>
            <button onClick={() => { setError(null); connect(); }} className="btn-primary">
              Retry
            </button>
          </div>
        )}
      </div>
    </div>
  )

  if (isMaximized) {
    return (
      <div className="fixed inset-0 z-50 flex flex-col bg-dark-bg" onClick={e => e.stopPropagation()}>
        {renderContent()}
      </div>
    )
  }

  return (
    <div className={cn('flex flex-col h-full bg-dark-bg', className)}>
      {renderContent()}
    </div>
  )
}