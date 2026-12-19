import { useState, useEffect } from 'react'
import { api } from '../services/api'
import { useAuthStore } from '../store/authStore'
import {
  Settings,
  ShieldAlert,
  Plus,
  Save,
  X,
  Key,
  Globe,
  Database,
} from 'lucide-react'

interface Provider {
  id: string
  organization_id: string
  name: string
  provider_type: string
  api_base_url: string | null
  models: string[]
  default_model: string | null
  is_enabled: boolean
  priority: number
  rate_limit_rpm: number | null
  rate_limit_tpm: number | null
  monthly_budget: number | null
  api_key_masked: string | null
  has_api_key: boolean
  current_month_spend: number
  last_used_at: string | null
  created_at: string
  updated_at: string
}

interface Organization {
  id: string
  name: string
  slug: string
  description: string | null
  settings: Record<string, unknown>
}

export function AdminPanel() {
  const { user } = useAuthStore()
  const isSuperAdmin = user?.role === 'super_admin'
  const isOrgAdmin = user?.role === 'admin' || user?.role === 'super_admin'

  const [orgs, setOrgs] = useState<Organization[]>([])
  const [selectedOrgId, setSelectedOrgId] = useState<string | null>(null)
  const [providers, setProviders] = useState<Provider[]>([])
  const [, setSettings] = useState<Record<string, unknown>>({})
  const [systemStatus, setSystemStatus] = useState<any>(null)
  const [allProviders, setAllProviders] = useState<Provider[]>([])

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // Provider form state
  const [openProviderModal, setOpenProviderModal] = useState(false)
  const [editingProvider, setEditingProvider] = useState<Provider | null>(null)
  const [formName, setFormName] = useState('')
  const [formType, setFormType] = useState('openrouter')
  const [formBaseUrl, setFormBaseUrl] = useState('')
  const [formApiKey, setFormApiKey] = useState('')
  const [formDefaultModel, setFormDefaultModel] = useState('')
  const [formEnabled, setFormEnabled] = useState(true)
  const [submitting, setSubmitting] = useState(false)

  // Settings state
  const [settingsJson, setSettingsJson] = useState('{}')
  const [settingsSaving, setSettingsSaving] = useState(false)

  useEffect(() => {
    loadOrganizations()
    if (isSuperAdmin) {
      loadSystemStatus()
      loadAllProviders()
    }
  }, [isSuperAdmin])

  useEffect(() => {
    if (selectedOrgId) {
      loadProviders(selectedOrgId)
      loadSettings(selectedOrgId)
    }
  }, [selectedOrgId])

  if (!isOrgAdmin) {
    return (
      <div className="flex h-screen w-screen items-center justify-center bg-dark-bg">
        <div className="text-center">
          <ShieldAlert className="mx-auto h-12 w-12 text-muted-foreground mb-2" />
          <h2 className="text-lg font-semibold text-dark-text">Admin access required</h2>
          <p className="text-muted-foreground">
            You must be an organization admin or super admin to open the admin panel.
          </p>
        </div>
      </div>
    )
  }

  const loadOrganizations = async () => {
    try {
      const data = await api.getOrganizations()
      setOrgs(data || [])
      if (data?.length && !selectedOrgId) {
        setSelectedOrgId(data[0].id)
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Failed to load organizations')
    } finally {
      setLoading(false)
    }
  }

  const loadProviders = async (orgId: string) => {
    try {
      const data = await api.getProviders(orgId)
      setProviders(data || [])
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Failed to load providers')
    }
  }

  const loadSettings = async (orgId: string) => {
    try {
      const data = await api.getOrganizationSettings(orgId)
      setSettings(data || {})
      setSettingsJson(JSON.stringify(data || {}, null, 2))
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Failed to load settings')
    }
  }

  const loadSystemStatus = async () => {
    try {
      const data = await api.getSystemStatus()
      setSystemStatus(data)
    } catch {
      // non-fatal
    }
  }

  const loadAllProviders = async () => {
    try {
      const data = await api.listAllProviders()
      setAllProviders(data || [])
    } catch {
      // non-fatal
    }
  }

  const handleOrgChange = (id: string) => {
    setSelectedOrgId(id)
    setError(null)
  }

  const openAddProvider = () => {
    setEditingProvider(null)
    setFormName('')
    setFormType('openrouter')
    setFormBaseUrl('https://openrouter.ai/api/v1')
    setFormApiKey('')
    setFormDefaultModel('')
    setFormEnabled(true)
    setOpenProviderModal(true)
  }

  const openEditProvider = (provider: Provider) => {
    setEditingProvider(provider)
    setFormName(provider.name)
    setFormType(provider.provider_type)
    setFormBaseUrl(provider.api_base_url || '')
    setFormApiKey('')
    setFormDefaultModel(provider.default_model || '')
    setFormEnabled(provider.is_enabled)
    setOpenProviderModal(true)
  }

  const closeProviderModal = () => {
    setOpenProviderModal(false)
    setEditingProvider(null)
  }

  const handleSaveProvider = async () => {
    setSubmitting(true)
    try {
      if (!editingProvider && !formApiKey) {
        setError('API key is required')
        setSubmitting(false)
        return
      }
      const payload: Record<string, any> = {
        name: formName,
        provider_type: formType,
        api_base_url: formBaseUrl || null,
        default_model: formDefaultModel || null,
        is_enabled: formEnabled,
      }
      if (!editingProvider || formApiKey) {
        payload.api_key = formApiKey
      }
      if (editingProvider) {
        await api.updateProvider(selectedOrgId!, editingProvider.id, payload)
      } else {
        await api.createProvider(selectedOrgId!, payload)
      }
      closeProviderModal()
      if (selectedOrgId) loadProviders(selectedOrgId)
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Failed to save provider')
    } finally {
      setSubmitting(false)
    }
  }

  const handleDeleteProvider = async (provider: Provider) => {
    if (!window.confirm(`Delete provider "${provider.name}"?`)) return
    try {
      await api.deleteProvider(selectedOrgId!, provider.id)
      if (selectedOrgId) loadProviders(selectedOrgId)
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Failed to delete provider')
    }
  }

  const handleSaveSettings = async () => {
    try {
      const parsed = JSON.parse(settingsJson)
      const data = await api.updateOrganizationSettings(selectedOrgId!, parsed)
      setSettings(data)
      setSettingsSaving(false)
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Failed to save settings')
    }
  }

  const providerTypes = [
    { value: 'openai', label: 'OpenAI' },
    { value: 'anthropic', label: 'Anthropic' },
    { value: 'openrouter', label: 'OpenRouter' },
    { value: 'google', label: 'Google' },
    { value: 'mistral', label: 'Mistral' },
    { value: 'local', label: 'Local' },
    { value: 'custom', label: 'Custom' },
  ]

  return (
    <div className="flex h-screen w-screen bg-dark-bg overflow-hidden">
      <div className="flex-1 flex flex-col overflow-hidden">
        <div className="flex-none border-b border-dark-border bg-dark-bg/50 p-4">
          <div className="flex items-center gap-2">
            <Settings className="h-5 w-5 text-muted-foreground" />
            <h1 className="text-lg font-semibold text-dark-text">Admin Panel</h1>
          </div>
          <p className="text-sm text-muted-foreground mt-0.5">
            Configure LLM providers and organization settings
          </p>
        </div>

        <div className="flex-1 overflow-auto p-4">
          {loading ? (
            <div className="flex h-full items-center justify-center">
              <p className="text-muted-foreground">Loading admin panel...</p>
            </div>
          ) : (
            <div className="space-y-4">
              {/* Org selector + status */}
              <div className="flex flex-col lg:flex-row lg:items-center gap-4">
                <div className="flex-1 max-w-md">
                  <label className="text-sm font-medium text-dark-textSecondary mb-1 block">
                    Organization
                  </label>
                  <select
                    value={selectedOrgId || ''}
                    onChange={(e) => handleOrgChange(e.target.value)}
                    className="w-full px-3 py-2 bg-dark-bg border border-dark-border rounded-lg text-sm text-dark-text focus:outline-none focus:ring-2 focus-ring-ring"
                  >
                    {orgs.map((o) => (
                      <option key={o.id} value={o.id}>
                        {o.name} ({o.slug})
                      </option>
                    ))}
                  </select>
                </div>
                {isSuperAdmin && systemStatus && (
                  <div className="flex gap-3 text-xs text-muted-foreground">
                    <div className="flex items-center gap-1">
                      <Database className="h-3 w-3" />
                      <span>{systemStatus.organizations} organizations</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <Globe className="h-3 w-3" />
                      <span>{systemStatus.enabled_providers}/{systemStatus.providers} providers enabled</span>
                    </div>
                  </div>
                )}
              </div>

              {selectedOrgId && (
                <>
                  {/* Providers section */}
                  <section className="bg-dark-card border border-dark-border rounded-xl p-5">
                    <div className="flex items-center justify-between mb-4">
                      <div>
                        <h2 className="text-sm font-semibold text-dark-text uppercase tracking-wider">
                          Model Providers
                        </h2>
                        <p className="text-xs text-muted-foreground">
                          Configure LLM providers (API keys encrypted at rest)
                        </p>
                      </div>
                      <button
                        onClick={openAddProvider}
                        className="inline-flex items-center gap-2 px-3 py-1.5 text-xs font-medium bg-primary text-primary-foreground rounded-md hover:bg-primary/90 transition-colors"
                      >
                        <Plus className="h-3 w-3" /> Add provider
                      </button>
                    </div>

                    {error && (
                      <div className="mb-3 p-3 rounded-lg bg-destructive/10 border border-destructive/20 text-destructive text-xs">
                        {error}
                      </div>
                    )}

                    <div className="overflow-x-auto">
                      <table className="w-full text-sm">
                        <thead>
                          <tr className="border-b border-dark-border text-muted-foreground">
                            <th className="text-left pb-2">Name</th>
                            <th className="text-left pb-2">Type</th>
                            <th className="text-left pb-2">Base URL</th>
                            <th className="text-left pb-2">Default model</th>
                            <th className="text-left pb-2">Key</th>
                            <th className="text-right pb-2">Spend</th>
                            <th className="text-left pb-2">Status</th>
                            <th className="text-right pb-2 w-20">Actions</th>
                          </tr>
                        </thead>
                        <tbody>
                          {providers.length === 0 ? (
                            <tr>
                              <td colSpan={8} className="text-center py-6 text-muted-foreground">
                                No providers configured. Add a provider to enable AI features.
                              </td>
                            </tr>
                          ) : (
                            providers.map((p) => (
                              <tr key={p.id} className="border-b border-dark-border/50 hover:bg-dark-bg/30 transition-colors">
                                <td className="py-3 text-dark-text font-medium">{p.name}</td>
                                <td className="py-3 text-muted-foreground">{p.provider_type}</td>
                                <td className="py-3 text-muted-foreground truncate max-w-xs">
                                  {p.api_base_url || '—'}
                                </td>
                                <td className="py-3 text-muted-foreground">{p.default_model || '—'}</td>
                                <td className="py-3">
                                  {p.has_api_key ? (
                                    <span className="flex items-center gap-1 text-xs">
                                      <Key className="h-3 w-3 text-muted-foreground" />
                                      <span className="text-muted-foreground truncate max-w-xs">
                                        {p.api_key_masked}
                                      </span>
                                    </span>
                                  ) : (
                                    <span className="text-xs text-muted-foreground">No key</span>
                                  )}
                                </td>
                                <td className="py-3 text-right text-muted-foreground">
                                  ${p.current_month_spend.toFixed(4)}
                                </td>
                                <td className="py-3">
                                  {p.is_enabled ? (
                                    <span className="text-xs font-medium text-success-foreground">
                                      Enabled
                                    </span>
                                  ) : (
                                    <span className="text-xs font-medium text-muted-foreground">
                                      Disabled
                                    </span>
                                  )}
                                </td>
                                <td className="py-3 text-right">
                                  <button
                                    onClick={() => openEditProvider(p)}
                                    className="text-xs text-primary hover:text-primary/80 underline underline-offset-4"
                                    title="Edit"
                                  >
                                    Edit
                                  </button>
                                  <button
                                    onClick={() => handleDeleteProvider(p)}
                                    className="ml-2 text-xs text-destructive hover:text-destructive/90 underline underline-offset-4"
                                    title="Delete"
                                  >
                                    Delete
                                  </button>
                                </td>
                              </tr>
                            ))
                          )}
                        </tbody>
                      </table>
                    </div>
                  </section>

                  {/* Settings section */}
                  <section className="bg-dark-card border border-dark-border rounded-xl p-5">
                    <div className="flex items-center justify-between mb-4">
                      <div>
                        <h2 className="text-sm font-semibold text-dark-text uppercase tracking-wider">
                          Organization Settings
                        </h2>
                        <p className="text-xs text-muted-foreground">
                          Free-form JSON configuration for this organization
                        </p>
                      </div>
                    </div>
                    <textarea
                      value={settingsJson}
                      onChange={(e) => setSettingsJson(e.target.value)}
                      className="w-full h-48 font-mono text-xs bg-dark-bg border border-dark-border rounded-lg p-3 text-dark-text focus:outline-none focus:ring-2 focus-ring-ring"
                      placeholder='{}'
                    />
                    <div className="mt-3 flex items-center gap-2">
                      <button
                        onClick={handleSaveSettings}
                        disabled={settingsSaving}
                        className="inline-flex items-center gap-2 px-3 py-1.5 text-xs font-medium bg-primary text-primary-foreground rounded-md disabled:opacity-50 disabled:cursor-not-allowed hover:bg-primary/90 transition-colors"
                      >
                        {settingsSaving ? (
                          <Save className="h-3 w-3 animate-spin" />
                        ) : (
                          <Save className="h-3 w-3" />
                        )}
                        Save settings
                      </button>
                    </div>
                  </section>

                  {/* System-wide providers (super admin only) */}
                  {isSuperAdmin && (
                    <section className="bg-dark-card border border-dark-border rounded-xl p-5">
                      <div className="flex items-center justify-between mb-4">
                        <h2 className="text-sm font-semibold text-dark-text uppercase tracking-wider">
                          All Providers (System)
                        </h2>
                        <p className="text-xs text-muted-foreground">
                          Super admin view across all organizations
                        </p>
                      </div>
                      <div className="overflow-x-auto">
                        <table className="w-full text-sm">
                          <thead>
                            <tr className="border-b border-dark-border text-muted-foreground">
                              <th className="text-left pb-2">Org</th>
                              <th className="text-left pb-2">Provider</th>
                              <th className="text-left pb-2">Type</th>
                              <th className="text-left pb-2">Enabled</th>
                              <th className="text-left pb-2">Has key</th>
                              <th className="text-right pb-2">Spend</th>
                            </tr>
                          </thead>
                          <tbody>
                            {allProviders.length === 0 ? (
                              <tr>
                                <td colSpan={6} className="text-center py-6 text-muted-foreground">
                                  No providers configured system-wide
                                </td>
                              </tr>
                            ) : (
                              allProviders.map((p) => (
                                <tr key={p.id} className="border-b border-dark-border/50">
                                  <td className="py-3 text-muted-foreground">{p.organization_id.slice(0, 8)}</td>
                                  <td className="py-3 text-dark-text font-medium">{p.name}</td>
                                  <td className="py-3 text-muted-foreground">{p.provider_type}</td>
                                  <td className="py-3 text-muted-foreground">
                                    {p.is_enabled ? 'Yes' : 'No'}
                                  </td>
                                  <td className="py-3 text-muted-foreground">
                                    {p.has_api_key ? 'Yes' : 'No'}
                                  </td>
                                  <td className="py-3 text-right text-muted-foreground">
                                    ${p.current_month_spend.toFixed(4)}
                                  </td>
                                </tr>
                              ))
                            )}
                          </tbody>
                        </table>
                      </div>
                    </section>
                  )}
                </>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Provider modal */}
      {openProviderModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={closeProviderModal}>
          <div
            className="fixed inset-0 z-50"
            onClick={(e) => e.stopPropagation()}
          />
          <div className="relative z-10 w-full max-w-md p-4">
            <div className="bg-dark-card border border-dark-border rounded-xl p-6 shadow-xl">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-lg font-semibold text-dark-text">
                  {editingProvider ? 'Edit provider' : 'Add provider'}
                </h2>
                <button onClick={closeProviderModal} className="text-muted-foreground hover:text-dark-text">
                  <X className="h-5 w-5" />
                </button>
              </div>
              <form onSubmit={(e) => { e.preventDefault(); handleSaveProvider() }} className="space-y-3">
                <div>
                  <label className="block text-xs font-medium text-dark-textSecondary mb-1">Provider name</label>
                  <input
                    value={formName}
                    onChange={(e) => setFormName(e.target.value)}
                    className="w-full px-3 py-2 bg-dark-bg border border-dark-border rounded-lg text-sm text-dark-text focus:outline-none focus:ring-2 focus-ring-ring"
                    placeholder="e.g. OpenRouter"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-dark-textSecondary mb-1">Provider type</label>
                  <select
                    value={formType}
                    onChange={(e) => setFormType(e.target.value)}
                    className="w-full px-3 py-2 bg-dark-bg border border-dark-border rounded-lg text-sm text-dark-text focus:outline-none focus:ring-2 focus-ring-ring"
                  >
                    {providerTypes.map((t) => (
                      <option key={t.value} value={t.value}>
                        {t.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-dark-textSecondary mb-1">Base URL</label>
                  <input
                    value={formBaseUrl}
                    onChange={(e) => setFormBaseUrl(e.target.value)}
                    className="w-full px-3 py-2 bg-dark-bg border border-dark-border rounded-lg text-sm text-dark-text focus:outline-none focus:ring-2 focus-ring-ring"
                    placeholder="https://openrouter.ai/api/v1"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-dark-textSecondary mb-1">API key</label>
                  <input
                    type="password"
                    value={formApiKey}
                    onChange={(e) => setFormApiKey(e.target.value)}
                    className="w-full px-3 py-2 bg-dark-bg border border-dark-border rounded-lg text-sm text-dark-text focus:outline-none focus:ring-2 focus-ring-ring"
                    placeholder="sk-or-... (stored encrypted)"
                  />
                  <p className="text-xs text-muted-foreground mt-0.5">
                    {editingProvider ? 'Leave blank to keep existing key' : 'Required'}
                  </p>
                </div>
                <div>
                  <label className="block text-xs font-medium text-dark-textSecondary mb-1">Default model</label>
                  <input
                    value={formDefaultModel}
                    onChange={(e) => setFormDefaultModel(e.target.value)}
                    className="w-full px-3 py-2 bg-dark-bg border border-dark-border rounded-lg text-sm text-dark-text focus:outline-none focus:ring-2 focus-ring-ring"
                    placeholder="openai/gpt-4o-mini"
                  />
                </div>
                <div className="flex items-center gap-2">
                  <input
                    id="enabled"
                    type="checkbox"
                    checked={formEnabled}
                    onChange={(e) => setFormEnabled(e.target.checked)}
                    className="rounded bg-dark-bg border-dark-border text-primary focus:ring-primary"
                  />
                  <label htmlFor="enabled" className="text-xs text-dark-textSecondary">
                    Enabled
                  </label>
                </div>
                <div className="flex justify-end gap-2 mt-4">
                  <button
                    type="button"
                    onClick={closeProviderModal}
                    className="px-4 py-2 text-xs font-medium text-muted-foreground hover:text-dark-text rounded-lg"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={submitting}
                    className="px-4 py-2 text-xs font-medium bg-primary text-primary-foreground rounded-md disabled:opacity-50 disabled:cursor-not-allowed hover:bg-primary/90 transition-colors"
                  >
                    {submitting ? 'Saving...' : editingProvider ? 'Update provider' : 'Create provider'}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
