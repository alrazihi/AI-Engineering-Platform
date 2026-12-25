import { useState, useRef, useEffect } from 'react'
import { Bot, Send, X, Copy, ChevronDown, ChevronUp, Loader2, Sparkles, MessageSquare, Code, Zap, Plus } from 'lucide-react'
import { api } from '../services/api'
import { cn } from '../utils/cn'
import { marked } from 'marked'

interface AIAssistantProps {
  projectId: string
  onClose?: () => void
  onMaximize?: () => void
  isMaximized?: boolean
  className?: string
}

interface ChatMessage {
  id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  timestamp: Date
  isStreaming?: boolean
  metadata?: {
    files?: string[]
    symbols?: string[]
  }
}

interface Conversation {
  id: string
  title: string
  messages: ChatMessage[]
  createdAt: Date
  updatedAt: Date
}

function CompactMessage({ message }: { message: ChatMessage }) {
  return (
    <div className={cn('flex gap-2', message.role === 'user' && 'flex-row-reverse')}>
      <div className={cn('w-6 h-6 rounded-full flex items-center justify-center flex-shrink-0', message.role === 'user' ? 'bg-primary-500/20' : 'bg-green-500/20')}>
        {message.role === 'user' ? 'U' : <Bot className="h-3 w-3 text-green-400" />}
      </div>
      <div className={cn('flex-1', message.role === 'user' && 'text-right')}>
        <div className={cn('inline-block px-3 py-1.5 rounded-xl text-xs', message.role === 'user' ? 'bg-primary-500/20 rounded-tr-none' : 'bg-dark-bgSecondary rounded-tl-none')}>
          <p className="whitespace-pre-wrap break-words">{message.content.slice(0, 200)}</p>
        </div>
      </div>
    </div>
  )
}

function MessageBubble({ message, onCopy }: { message: ChatMessage; onCopy: (content: string) => void }) {
  return (
    <div className={cn('flex gap-3', message.role === 'user' && 'flex-row-reverse')}>
      <div className={cn(
        'w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0',
        message.role === 'user' ? 'bg-primary-500/20' : 'bg-green-500/20'
      )}>
        {message.role === 'user' ? (
          <span className="text-xs font-medium text-primary-400">U</span>
        ) : (
          <Bot className="h-4 w-4 text-green-400" />
        )}
      </div>
      <div className={cn(
        'flex-1 max-w-[80%]',
        message.role === 'user' ? 'text-right' : ''
      )}>
        <div className={cn(
          'inline-block px-4 py-2 rounded-2xl text-sm',
          message.role === 'user' 
            ? 'bg-primary-500/20 text-dark-text rounded-tr-none' 
            : 'bg-dark-bgSecondary text-dark-text rounded-tl-none'
        )}>
          <div 
            className="whitespace-pre-wrap break-words"
            dangerouslySetInnerHTML={{ __html: message.role === 'assistant' ? marked.parse(message.content, { async: false, breaks: true, gfm: true }) : message.content }}
          />
          {message.isStreaming && <span className="inline-block w-2 h-4 bg-current animate-pulse ml-1 align-bottom" />}
        </div>
        <div className="flex items-center gap-2 mt-1 justify-end">
          <span className="text-xs text-dark-textMuted">
            {message.timestamp.toLocaleTimeString()}
          </span>
          {message.role === 'assistant' && (
            <button onClick={() => onCopy(message.content)} className="btn-ghost p-1" title="Copy">
              <Copy className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>
    </div>
  )
}

function QuickAction({ icon: Icon, label, onClick }: { icon: React.ComponentType<{className?: string}>; label: string; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      className="p-2 bg-dark-bgSecondary border border-dark-border rounded-lg hover:bg-dark-bgTertiary transition-colors text-left"
    >
      <Icon className="h-4 w-4 text-primary-500 mb-1" />
      <span className="text-xs text-dark-text">{label}</span>
    </button>
  )
}

function ConversationSidebar({ conversations, activeConversationId, onSelect, onClose }: { 
  conversations: Conversation[]
  activeConversationId: string | null
  onSelect: (id: string) => void
  onClose: () => void
}) {
  return (
    <div className="w-64 border-r border-dark-border bg-dark-bgSecondary flex flex-col">
      <div className="p-3 border-b border-dark-border flex items-center justify-between">
        <h3 className="font-medium text-dark-text text-sm">Conversations</h3>
        <button onClick={onClose} className="btn-ghost p-1"><X className="h-4 w-4" /></button>
      </div>
      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {conversations.map(conv => (
          <button
            key={conv.id}
            onClick={() => onSelect(conv.id)}
            className={cn(
              'w-full text-left p-2 rounded-lg text-sm transition-colors',
              activeConversationId === conv.id 
                ? 'bg-primary-500/20 text-primary-400' 
                : 'hover:bg-dark-bgTertiary text-dark-text'
            )}
          >
            <div className="font-medium truncate">{conv.title}</div>
            <div className="text-xs text-dark-textMuted truncate mt-1">
              {new Date(conv.updatedAt).toLocaleDateString()}
            </div>
          </button>
        ))}
        {conversations.length === 0 && (
          <div className="text-center py-4 text-dark-textMuted text-sm">
            No conversations yet
          </div>
        )}
      </div>
    </div>
  )
}

export function AIAssistant({ 
  projectId, 
  onClose, 
  onMaximize, 
  isMaximized = false,
  className 
}: AIAssistantProps) {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [isStreaming, setIsStreaming] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [showHistory, setShowHistory] = useState(false)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  // Load conversations
  useEffect(() => {
    loadConversations()
  }, [projectId])

  const loadConversations = async () => {
    try {
      const data = await api.request<{ items: any[] }>('GET', `/assistant/projects/${projectId}/conversations`)
      const items = (data.items || []).map((c: any) => ({
        id: c.id,
        title: c.title || 'New Chat',
        messages: [],
        createdAt: c.created_at ? new Date(c.created_at) : new Date(),
        updatedAt: c.updated_at ? new Date(c.updated_at) : new Date(),
      }))
      setConversations(items)
      if (items.length > 0 && !activeConversationId) {
        setActiveConversationId(items[0].id)
        loadMessages(items[0].id)
      }
    } catch (err) {
      console.error('Failed to load conversations:', err)
    }
  }

  const loadMessages = async (conversationId: string) => {
    try {
      const response = await api.request<{ items: any[] }>('GET', `/assistant/conversations/${conversationId}/messages`)
      const mapped = response.items.map((m: any) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        timestamp: m.created_at ? new Date(m.created_at) : new Date(),
        isStreaming: false,
      }))
      setMessages(mapped)
    } catch (err) {
      console.error('Failed to load messages:', err)
    }
  }

  const createConversation = async () => {
    try {
      const c = await api.request<any>('POST', `/assistant/projects/${projectId}/conversations`, {
        project_id: projectId,
        title: 'New Chat'
      })
      const now = new Date()
      const conversation: Conversation = {
        id: c.id,
        title: c.title || 'New Chat',
        messages: [],
        createdAt: now,
        updatedAt: now,
      }
      setConversations(prev => [conversation, ...prev])
      setActiveConversationId(conversation.id)
      setMessages([])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create conversation')
    }
  }

  const sendMessage = async () => {
    if (!input.trim() || isStreaming || !activeConversationId) return

    const userMessage: ChatMessage = {
      id: crypto.randomUUID(),
      role: 'user',
      content: input,
      timestamp: new Date(),
    }

    setMessages(prev => [...prev, userMessage])
    setInput('')
    setIsStreaming(true)
    setError(null)

    const assistantMessage: ChatMessage = {
      id: crypto.randomUUID(),
      role: 'assistant',
      content: '',
      timestamp: new Date(),
      isStreaming: true,
    }

    setMessages(prev => [...prev, assistantMessage])

    try {
      const response = await fetch(`${import.meta.env.VITE_API_URL || 'http://localhost:8003/api/v1'}/assistant/projects/${projectId}/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${localStorage.getItem('access_token')}`,
        },
        body: JSON.stringify({ 
          message: userMessage.content,
          conversation_id: activeConversationId,
          stream: true,
          context: {
            include_context: true,
            max_files: 5,
            max_symbols: 20,
          },
        }),
      })

      if (!response.ok) {
        throw new Error('Failed to send message')
      }

      const reader = response.body?.getReader()
      const decoder = new TextDecoder()
      let fullContent = ''

      if (reader) {
        while (true) {
          const { done, value } = await reader.read()
          if (done) break
          
          const chunk = decoder.decode(value)
          const lines = chunk.split('\n')
          
          for (const line of lines) {
            if (line.startsWith('data: ')) {
              try {
                const data = JSON.parse(line.slice(6))
                if (data.content) {
                  fullContent += data.content
                  setMessages(prev => prev.map(msg => 
                    msg.id === assistantMessage.id 
                      ? { ...msg, content: fullContent }
                      : msg
                  ))
                }
                if (data.done) {
                  setMessages(prev => prev.map(msg => 
                    msg.id === assistantMessage.id 
                      ? { ...msg, isStreaming: false, metadata: data.metadata }
                      : msg
                  ))
                }
              } catch {}
            }
          }
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to send message')
      setMessages(prev => prev.filter(msg => msg.id !== assistantMessage.id))
    } finally {
      setIsStreaming(false)
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }

  const copyMessage = (content: string) => {
    navigator.clipboard.writeText(content)
  }

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  // Maximized view (full screen)
  if (isMaximized) {
    return (
      <div className="fixed inset-0 z-50 flex flex-col bg-dark-bg" onClick={e => e.stopPropagation()}>
        <div className="h-10 flex items-center justify-between px-4 border-b border-dark-border bg-dark-bgSecondary">
          <div className="flex items-center gap-3">
            <Sparkles className="h-5 w-5 text-primary-500" />
            <span className="font-medium text-dark-text">AI Assistant</span>
            {activeConversationId && (
              <span className="badge badge-primary text-xs">
                {conversations.find(c => c.id === activeConversationId)?.title || 'Chat'}
              </span>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button onClick={() => setShowHistory(!showHistory)} className="btn-ghost p-1.5" title="History">
              <MessageSquare className="h-4 w-4" />
            </button>
            <button onClick={createConversation} className="btn-ghost p-1.5" title="New Chat">
              <Plus className="h-4 w-4" />
            </button>
            <button onClick={onMaximize} className="btn-ghost p-1.5" title="Minimize"><ChevronUp className="h-4 w-4" /></button>
            <button onClick={onClose} className="btn-ghost p-1.5" title="Close"><X className="h-4 w-4" /></button>
          </div>
        </div>
        <div className="flex-1 flex overflow-hidden">
          {showHistory && (
            <ConversationSidebar 
              conversations={conversations} 
              activeConversationId={activeConversationId} 
              onSelect={(id) => { setActiveConversationId(id); loadMessages(id); setShowHistory(false); }}
              onClose={() => setShowHistory(false)}
            />
          )}
          <div className="flex-1 flex flex-col">{renderChatArea()}</div>
        </div>
      </div>
    )
  }

  function renderChatArea() {
    return (
      <div className="flex-1 flex flex-col">
        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-4 space-y-4" role="log" aria-live="polite">
          {messages.length === 0 ? (
            <div className="flex-1 flex flex-col items-center justify-center text-dark-textMuted">
              <Bot className="h-16 w-16 mb-4 opacity-30" />
              <p className="text-lg">Welcome to AI Assistant</p>
              <p className="text-sm mt-2">Ask me anything about your codebase</p>
              <div className="mt-6 grid grid-cols-2 gap-2 max-w-xs">
                <QuickAction 
                  icon={Code} 
                  label="Explain code" 
                  onClick={() => { setInput("Explain the selected code"); if (!activeConversationId) createConversation(); }} 
                />
                <QuickAction 
                  icon={Zap} 
                  label="Generate tests" 
                  onClick={() => { setInput("Generate unit tests for this function"); if (!activeConversationId) createConversation(); }} 
                />
                <QuickAction 
                  icon={Sparkles} 
                  label="Refactor" 
                  onClick={() => { setInput("Refactor this code for better readability"); if (!activeConversationId) createConversation(); }} 
                />
                <QuickAction 
                  icon={MessageSquare} 
                  label="Ask question" 
                  onClick={() => { setInput("How does this module work?"); if (!activeConversationId) createConversation(); }} 
                />
              </div>
            </div>
          ) : (
            messages.map((msg) => (
              <MessageBubble key={msg.id} message={msg} onCopy={copyMessage} />
            ))
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Error banner */}
        {error && (
          <div className="px-4 py-2 bg-red-500/10 border border-red-500/20 text-red-400 text-sm flex items-center justify-between">
            <span>{error}</span>
            <button onClick={() => setError(null)} className="btn-ghost p-1"><X className="h-4 w-4" /></button>
          </div>
        )}

        {/* Input */}
        <div className="p-4 border-t border-dark-border bg-dark-bgSecondary">
          <div className="flex gap-2">
            <textarea
              ref={textareaRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask me anything... (Shift+Enter for new line)"
              className="flex-1 min-h-[44px] max-h-32 p-3 bg-dark-bg border border-dark-border rounded-lg text-dark-text text-sm resize-none outline-none focus:border-primary-500"
              rows={1}
              disabled={isStreaming}
            />
            <button
              onClick={sendMessage}
              disabled={!input.trim() || isStreaming || !activeConversationId}
              className="btn-primary self-end mb-1 px-4"
            >
              {isStreaming ? <Loader2 className="h-5 w-5 animate-spin" /> : <Send className="h-5 w-5" />}
            </button>
          </div>
          <div className="flex items-center gap-2 mt-2 text-xs text-dark-textMuted">
            <kbd className="px-1.5 py-0.5 bg-dark-bg rounded border border-dark-border">Shift+Enter</kbd> New line &nbsp;
            <kbd className="px-1.5 py-0.5 bg-dark-bg rounded border border-dark-border">Enter</kbd> Send
          </div>
        </div>
      </div>
    )
  }

  // Compact sidebar view
  return (
    <div className={cn('flex flex-col h-full bg-dark-bg', className)}>
      <div className="h-9 flex items-center justify-between px-3 border-b border-dark-border bg-dark-bgSecondary">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-primary-500" />
          <span className="font-medium text-dark-text text-sm">AI Assistant</span>
        </div>
        <div className="flex items-center gap-1">
          <button onClick={() => setShowHistory(!showHistory)} className="btn-ghost p-1" title="History"><MessageSquare className="h-3.5 w-3.5" /></button>
          <button onClick={createConversation} className="btn-ghost p-1" title="New Chat"><Plus className="h-3.5 w-3.5" /></button>
          {onMaximize && <button onClick={onMaximize} className="btn-ghost p-1" title="Maximize"><ChevronDown className="h-3.5 w-3.5" /></button>}
          {onClose && <button onClick={onClose} className="btn-ghost p-1" title="Close"><X className="h-3.5 w-3.5" /></button>}
        </div>
      </div>

      <div className="flex-1 flex flex-col overflow-hidden">
        {showHistory && (
          <ConversationSidebar 
            conversations={conversations} 
            activeConversationId={activeConversationId} 
            onSelect={(id) => { setActiveConversationId(id); loadMessages(id); setShowHistory(false); }}
            onClose={() => setShowHistory(false)}
          />
        )}

        <div className="flex-1 overflow-y-auto p-3 space-y-3">
          {messages.length === 0 ? (
            <div className="flex-1 flex flex-col items-center justify-center text-dark-textMuted">
              <Bot className="h-12 w-12 mb-3 opacity-30" />
              <p className="text-sm">Ask me anything</p>
              <p className="text-xs mt-1">about your codebase</p>
            </div>
          ) : (
            messages.map((msg) => (
              <CompactMessage key={msg.id} message={msg} />
            ))
          )}
        </div>

        {error && (
          <div className="px-3 py-2 bg-red-500/10 border border-red-500/20 text-red-400 text-xs">
            {error}
          </div>
        )}

        <div className="p-3 border-t border-dark-border bg-dark-bgSecondary">
          <div className="flex gap-2">
            <textarea
              ref={textareaRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask anything..."
              className="flex-1 min-h-[40px] max-h-24 p-2 bg-dark-bg border border-dark-border rounded text-dark-text text-xs resize-none outline-none focus:border-primary-500"
              rows={1}
              disabled={isStreaming || !activeConversationId}
            />
            <button
              onClick={sendMessage}
              disabled={!input.trim() || isStreaming || !activeConversationId}
              className="btn-primary self-end"
            >
              {isStreaming ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}