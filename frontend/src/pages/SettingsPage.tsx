import { useState, useEffect } from 'react'

interface UserSettings {
  theme: 'light' | 'dark' | 'system'
  fontSize: number
}

const STORAGE_KEY = 'app_settings'

function loadSettings(): UserSettings {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) {
      const parsed = JSON.parse(raw)
      return {
        theme: parsed.theme === 'light' || parsed.theme === 'dark' ? parsed.theme : 'system',
        fontSize: typeof parsed.fontSize === 'number' ? parsed.fontSize : 14,
      }
    }
  } catch {
    // ignore malformed storage
  }
  return { theme: 'system', fontSize: 14 }
}

export function SettingsPage() {
  const [settings, setSettings] = useState<UserSettings>(loadSettings)
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    setSaved(false)
  }, [settings])

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault()
    localStorage.setItem(STORAGE_KEY, JSON.stringify(settings))
    setSaved(true)
  }

  return (
    <div className="p-6 max-w-2xl">
      <h2 className="text-xl font-semibold text-dark-text mb-2">Settings</h2>
      <p className="text-dark-textMuted mb-6">
        Configure your application preferences.
      </p>

      <form onSubmit={handleSave} className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-dark-text mb-1">Theme</label>
          <select
            value={settings.theme}
            onChange={(e) => setSettings({ ...settings, theme: e.target.value as UserSettings['theme'] })}
            className="input w-full"
          >
            <option value="light">Light</option>
            <option value="dark">Dark</option>
            <option value="system">System</option>
          </select>
        </div>

        <div>
          <label className="block text-sm font-medium text-dark-text mb-1">Font Size</label>
          <input
            type="number"
            value={settings.fontSize}
            onChange={(e) => setSettings({ ...settings, fontSize: Number(e.target.value) })}
            className="input w-full"
            min="10"
            max="30"
          />
        </div>

        <button type="submit" className="btn-primary">Save Settings</button>
        {saved && <p className="text-green-400 text-sm">Settings saved.</p>}
      </form>
    </div>
  )
}