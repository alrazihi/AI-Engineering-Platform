import { useState } from 'react'
import { BookOpen, Loader2, Search as SearchIcon } from 'lucide-react'
import { api } from '../services/api'
import { ProjectPanelPage } from './ProjectPanelPage'

interface MemorySearchResult {
  type: string
  score: number
  file_path: string
  line_start: number
  line_end: number
  content: string
}

function MemorySearchPanel({ projectId }: { projectId: string }) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<MemorySearchResult[] | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!query.trim()) return
    try {
      setLoading(true)
      setError(null)
      const data = await api.semanticSearch(projectId, query.trim(), undefined, 20)
      setResults(data.items || [])
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Search failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex flex-col h-full">
      <div className="p-4 border-b border-dark-border bg-dark-bgSecondary">
        <div className="flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-primary-500" />
          <h2 className="font-medium text-dark-text">Project Memory</h2>
          <span className="text-xs text-dark-textMuted">Semantic search over indexed code</span>
        </div>
        <form onSubmit={handleSearch} className="mt-3 flex items-center gap-2">
          <div className="relative flex-1">
            <SearchIcon className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-dark-textMuted" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search code semantically... (e.g. 'authentication logic')"
              className="input w-full pl-9"
            />
          </div>
          <button type="submit" className="btn-primary" disabled={loading || !query.trim()}>
            Search
          </button>
        </form>
      </div>

      <div className="flex-1 overflow-y-auto p-4">
        {loading && (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="h-8 w-8 animate-spin text-primary-500" />
          </div>
        )}
        {error && (
          <div className="text-center py-12 text-red-400">{error}</div>
        )}
        {!loading && !error && !results && (
          <div className="flex items-center justify-center py-12 text-dark-textMuted">
            <p>Enter a query to search the project knowledge base</p>
          </div>
        )}
        {results && results.length === 0 && (
          <div className="text-center py-12 text-dark-textMuted">
            <p>No semantic results for "{query}"</p>
          </div>
        )}
        {results && results.length > 0 && (
          <div className="space-y-3">
            {results.map((result, i) => (
              <div key={i} className="p-3 bg-dark-bgSecondary border border-dark-border rounded-lg">
                <div className="flex items-center gap-2 text-xs text-dark-textMuted">
                  <span className="font-medium text-dark-text">{result.file_path}</span>
                  <span>lines {result.line_start}-{result.line_end}</span>
                  <span className="ml-auto">score: {result.score.toFixed(2)}</span>
                </div>
                <p className="mt-1 text-sm text-dark-textSecondary whitespace-pre-wrap break-words">
                  {result.content.slice(0, 300)}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

export function MemoryPage() {
  return (
    <ProjectPanelPage
      title="Memory"
      renderPanel={(projectId) => <MemorySearchPanel projectId={projectId} />}
    />
  )
}