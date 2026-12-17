import { useState, useCallback, useEffect, useRef } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Search as SearchIcon, X, FileText, ChevronRight, Loader2 } from 'lucide-react'
import { api, SearchResult } from '../services/api'
import { cn } from '../utils/cn'

interface SearchPanelProps {
  projectId: string
  onOpenFile: (path: string) => void
  onClose: () => void
}

export function SearchPanel({ projectId, onOpenFile, onClose }: SearchPanelProps) {
  const [query, setQuery] = useState('')
  const [debouncedQuery, setDebouncedQuery] = useState('')
  const [selectedIndex, setSelectedIndex] = useState(0)
  const [showResults, setShowResults] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)
  const resultsRef = useRef<HTMLDivElement>(null)

  // Debounce search query
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedQuery(query)
      setSelectedIndex(0)
      setShowResults(query.length > 0)
    }, 150)
    return () => clearTimeout(timer)
  }, [query])

  const { data, isLoading, error } = useQuery({
    queryKey: ['fileSearch', projectId, debouncedQuery],
    queryFn: () => api.searchFiles(projectId, debouncedQuery, { limit: 100 }),
    enabled: debouncedQuery.length >= 2,
    staleTime: 0,
  })

  const handleKeyDown = useCallback((e: React.KeyboardEvent) => {
    const results = data?.results || []
    if (!results.length) return

    switch (e.key) {
      case 'ArrowDown':
        e.preventDefault()
        setSelectedIndex(prev => Math.min(prev + 1, results.length - 1))
        break
      case 'ArrowUp':
        e.preventDefault()
        setSelectedIndex(prev => Math.max(prev - 1, 0))
        break
      case 'Enter':
        e.preventDefault()
        if (results[selectedIndex]) {
          onOpenFile(results[selectedIndex].path)
          onClose()
        }
        break
      case 'Escape':
        onClose()
        break
    }
  }, [data?.results, selectedIndex, onOpenFile, onClose])

  const handleResultClick = (path: string) => {
    onOpenFile(path)
    onClose()
  }

  useEffect(() => {
    inputRef.current?.focus()
  }, [])

  useEffect(() => {
    // Scroll selected item into view
    const selectedElement = resultsRef.current?.querySelector('[data-selected="true"]')
    selectedElement?.scrollIntoView({ block: 'nearest' })
  }, [selectedIndex])

  if (!showResults && !query) {
    return null
  }

  return (
    <div className="fixed inset-0 z-50 flex flex-col bg-dark-bg/95 backdrop-blur-sm">
      {/* Search Input */}
      <div className="p-4 border-b border-dark-border">
        <div className="relative max-w-3xl mx-auto">
          <SearchIcon className="absolute left-4 top-1/2 -translate-y-1/2 h-5 w-5 text-dark-textMuted" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Search files... (type 2+ chars)"
            className="w-full pl-10 pr-12 py-3 bg-dark-bgSecondary border border-dark-border rounded-lg text-dark-text placeholder-dark-textMuted text-base outline-none focus:border-primary-500"
            autoFocus
          />
          {query && (
            <button
              onClick={() => { setQuery(''); setDebouncedQuery(''); }}
              className="absolute right-3 top-1/2 -translate-y-1/2 p-1 text-dark-textMuted hover:text-dark-text"
              aria-label="Clear search"
            >
              <X className="h-5 w-5" />
            </button>
          )}
        </div>
      </div>

      {/* Results */}
      <div 
        ref={resultsRef}
        className="flex-1 overflow-y-auto p-4"
        role="listbox"
        aria-label="Search results"
      >
        {isLoading && (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="h-8 w-8 animate-spin text-primary-500" />
            <span className="ml-3 text-dark-textMuted">Searching...</span>
          </div>
        )}

        {error && (
          <div className="text-center py-12 text-red-400">
            Error searching files
          </div>
        )}

        {data && !isLoading && (
          <>
            {data.results.length === 0 && debouncedQuery.length >= 2 && (
              <div className="text-center py-12 text-dark-textMuted">
                No files found for "{debouncedQuery}"
              </div>
            )}

            <div className="space-y-1" role="listbox">
              {data.results.map((result: SearchResult, index) => (
                <div
                  key={result.path}
                  onClick={() => handleResultClick(result.path)}
                  onMouseEnter={() => setSelectedIndex(index)}
                  className={cn(
                    'flex items-center gap-3 px-3 py-2 rounded-lg cursor-pointer transition-colors',
                    'hover:bg-dark-bgTertiary',
                    index === selectedIndex && 'bg-dark-bgTertiary/50'
                  )}
                  data-selected={index === selectedIndex}
                  role="option"
                  aria-selected={index === selectedIndex}
                >
                  <FileText className="h-5 w-5 text-dark-textMuted flex-shrink-0" />
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 truncate">
                      <span className="text-dark-text font-medium truncate">{result.name}</span>
                      <span className="text-xs text-dark-textMuted px-2 py-0.5 bg-dark-bgSecondary rounded">
                        {result.matches.length} match{result.matches.length !== 1 ? 'es' : ''}
                      </span>
                    </div>
                    <div className="text-xs text-dark-textMuted truncate font-mono">
                      {result.path}
                    </div>
                    {result.matches.length > 0 && (
                      <div className="mt-1 max-h-24 overflow-y-auto">
                        {result.matches.slice(0, 3).map((match, mi) => (
                          <div
                            key={mi}
                            className="text-xs text-dark-textSecondary font-mono px-2 py-0.5 bg-dark-bg rounded truncate"
                          >
                            <span className="text-primary-400 mr-2">{match.line_number}:</span>
                            {match.content}
                          </div>
                        ))}
                        {result.matches.length > 3 && (
                          <div className="text-xs text-dark-textMuted px-2 py-0.5">
                            +{result.matches.length - 3} more matches
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                  <ChevronRight className="h-4 w-4 text-dark-textMuted flex-shrink-0" />
                </div>
              ))}
            </div>

            {data.total > 100 && (
              <div className="mt-4 text-center text-dark-textMuted text-sm">
                Showing first 100 of {data.total} results
              </div>
            )}
          </>
        )}
      </div>

      {/* Footer hint */}
      <div className="px-4 py-3 border-t border-dark-border text-center text-xs text-dark-textMuted">
        <kbd className="px-2 py-0.5 bg-dark-bgSecondary rounded border border-dark-border">↑↓</kbd> Navigate &nbsp;
        <kbd className="px-2 py-0.5 bg-dark-bgSecondary rounded border border-dark-border">Enter</kbd> Open &nbsp;
        <kbd className="px-2 py-0.5 bg-dark-bgSecondary rounded border border-dark-border">Esc</kbd> Close
      </div>
    </div>
  )
}