import { useState } from 'react'
import { Bell, Check, Shield } from 'lucide-react'
import ErrorState from '../components/ErrorState'
import { preferenceService } from '../services/preferenceService'
import {
  getDesktopPermissionState,
  requestDesktopPermission,
  sendTestDesktopNotification,
} from '../services/desktopNotificationManager'
import { useApp } from '../context/AppContext'

export default function Settings() {
  const { preferences, setPreferences, refreshPreferences } = useApp()
  const [savedNotice, setSavedNotice] = useState(false)
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState(null)
  const [desktopPermission, setDesktopPermission] = useState(() => getDesktopPermissionState())
  const [desktopStatusMsg, setDesktopStatusMsg] = useState('')

  const handleEnableDesktopNotifications = async () => {
    setDesktopStatusMsg('')
    const nextState = await requestDesktopPermission()
    setDesktopPermission(nextState)
    if (nextState === 'granted') {
      setDesktopStatusMsg('Desktop notifications enabled for scheduled reminders.')
    } else if (nextState === 'denied') {
      setDesktopStatusMsg('Notifications are blocked by your browser. See instructions below.')
    } else if (nextState === 'unsupported') {
      setDesktopStatusMsg('Desktop notifications are not supported in this browser.')
    }
  }

  const handleTestDesktopNotification = () => {
    const res = sendTestDesktopNotification()
    if (res.ok) {
      setDesktopStatusMsg('Test notification dispatched to your desktop.')
    } else {
      setDesktopStatusMsg(res.reason || 'Unable to send test notification.')
    }
  }

  const handleSave = async (e) => {
    e.preventDefault()
    setIsSaving(true)
    setError(null)
    try {
      await preferenceService.update({
        display_name: preferences.displayName,
        email: preferences.email,
        role: preferences.role,
        compact_mode: preferences.compactMode,
        animations_enabled: preferences.animationsEnabled,
        voice_input_enabled: preferences.voiceInputEnabled,
        voice_output_enabled: preferences.voiceOutputEnabled,
        speech_rate: preferences.speechRate,
        confirm_sensitive_actions: preferences.confirmSensitiveActions,
        reminder_notifications: preferences.reminderNotifications,
        activity_alerts: preferences.activityAlerts,
      })
      await refreshPreferences()
      setSavedNotice(true)
      setTimeout(() => setSavedNotice(false), 2500)
    } catch (err) {
      setError(err.message || 'Failed to save preferences.')
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <form onSubmit={handleSave} className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-lg font-semibold text-[#F5F5F7]">Profile & Settings</h2>
          <p className="text-xs text-[#969EAD]">
            Manage profile, appearance, voice, AI behavior, notifications, and security preferences.
          </p>
        </div>
        <button
          type="submit"
          disabled={isSaving}
          className="inline-flex items-center gap-2 rounded-lg bg-[#8B7CFF] px-4 py-2 text-xs font-medium text-white transition hover:bg-[#7A69F5] disabled:opacity-50"
        >
          {savedNotice ? <Check className="h-4 w-4" /> : null}
          {isSaving ? 'Saving...' : savedNotice ? 'Preferences Saved' : 'Save Preferences'}
        </button>
      </div>

      {error && (
        <ErrorState title="Failed to Save Preferences" message={error} onRetry={() => setError(null)} />
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="space-y-4 rounded-xl border border-[#252C3A] bg-[#151A24] p-5">
          <h3 className="text-sm font-semibold text-[#F5F5F7]">Profile Settings</h3>
          <div>
            <label className="mb-1.5 block text-xs text-[#969EAD]">Display Name</label>
            <input
              type="text"
              value={preferences.displayName}
              onChange={(e) =>
                setPreferences((p) => ({ ...p, displayName: e.target.value }))
              }
              className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-xs text-[#969EAD]">Email</label>
            <input
              type="email"
              value={preferences.email}
              onChange={(e) => setPreferences((p) => ({ ...p, email: e.target.value }))}
              className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-xs text-[#969EAD]">Workspace Role</label>
            <input
              type="text"
              value={preferences.role}
              onChange={(e) => setPreferences((p) => ({ ...p, role: e.target.value }))}
              className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
            />
          </div>
        </section>

        <section className="space-y-4 rounded-xl border border-[#252C3A] bg-[#151A24] p-5">
          <h3 className="text-sm font-semibold text-[#F5F5F7]">
            Appearance & Notifications
          </h3>
          <label className="flex items-center justify-between rounded-lg border border-[#252C3A] bg-[#10131B] px-3.5 py-2.5 text-xs">
            <span>Compact Layout Mode</span>
            <input
              type="checkbox"
              checked={preferences.compactMode}
              onChange={(e) =>
                setPreferences((p) => ({ ...p, compactMode: e.target.checked }))
              }
              className="accent-[#8B7CFF]"
            />
          </label>
          <label className="flex items-center justify-between rounded-lg border border-[#252C3A] bg-[#10131B] px-3.5 py-2.5 text-xs">
            <span>UI Transitions & Animations</span>
            <input
              type="checkbox"
              checked={preferences.animationsEnabled}
              onChange={(e) =>
                setPreferences((p) => ({ ...p, animationsEnabled: e.target.checked }))
              }
              className="accent-[#8B7CFF]"
            />
          </label>
          <label className="flex items-center justify-between rounded-lg border border-[#252C3A] bg-[#10131B] px-3.5 py-2.5 text-xs">
            <span>Reminder Alerts</span>
            <input
              type="checkbox"
              checked={preferences.reminderNotifications}
              onChange={(e) =>
                setPreferences((p) => ({ ...p, reminderNotifications: e.target.checked }))
              }
              className="accent-[#8B7CFF]"
            />
          </label>

          <div className="space-y-3 rounded-lg border border-[#252C3A] bg-[#10131B] p-3.5 text-xs">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Bell className="h-3.5 w-3.5 text-[#8B7CFF]" />
                <span className="font-medium text-[#F5F5F7]">Windows Desktop Notifications</span>
              </div>
              <span
                data-testid="desktop-notif-status"
                className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${
                  desktopPermission === 'granted'
                    ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                    : desktopPermission === 'denied'
                    ? 'border-rose-500/30 bg-rose-500/10 text-rose-300'
                    : 'border-amber-500/30 bg-amber-500/10 text-amber-300'
                }`}
              >
                {desktopPermission === 'granted'
                  ? 'Enabled'
                  : desktopPermission === 'denied'
                  ? 'Blocked'
                  : desktopPermission === 'unsupported'
                  ? 'Unsupported'
                  : 'Not Enabled'}
              </span>
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={handleEnableDesktopNotifications}
                disabled={desktopPermission === 'granted' || desktopPermission === 'unsupported'}
                className="rounded-lg bg-[#8B7CFF] px-3 py-1.5 text-xs font-medium text-white transition hover:bg-[#7A69F5] disabled:cursor-not-allowed disabled:opacity-40"
              >
                Enable Notifications
              </button>
              <button
                type="button"
                onClick={handleTestDesktopNotification}
                disabled={desktopPermission !== 'granted'}
                className="rounded-lg border border-[#252C3A] bg-[#151A24] px-3 py-1.5 text-xs text-[#F5F5F7] transition hover:border-[#8B7CFF] disabled:cursor-not-allowed disabled:opacity-40"
              >
                Test Notification
              </button>
            </div>

            {desktopPermission === 'denied' && (
              <p className="text-[11px] text-rose-300">
                Browser notifications are blocked. Click the lock/site-settings icon next to your browser address bar, set Notifications to &ldquo;Allow&rdquo;, and reload this page.
              </p>
            )}

            {desktopStatusMsg && (
              <p className="text-[11px] text-[#6EA8FE]">{desktopStatusMsg}</p>
            )}
          </div>
        </section>

        <section className="space-y-4 rounded-xl border border-[#252C3A] bg-[#151A24] p-5">
          <h3 className="text-sm font-semibold text-[#F5F5F7]">Voice Preferences</h3>
          <label className="flex items-center justify-between rounded-lg border border-[#252C3A] bg-[#10131B] px-3.5 py-2.5 text-xs">
            <span>Enable Voice Input</span>
            <input
              type="checkbox"
              checked={preferences.voiceInputEnabled}
              onChange={(e) =>
                setPreferences((p) => ({ ...p, voiceInputEnabled: e.target.checked }))
              }
              className="accent-[#8B7CFF]"
            />
          </label>
          <label className="flex items-center justify-between rounded-lg border border-[#252C3A] bg-[#10131B] px-3.5 py-2.5 text-xs">
            <span>Enable Voice Output (TTS)</span>
            <input
              type="checkbox"
              checked={preferences.voiceOutputEnabled}
              onChange={(e) =>
                setPreferences((p) => ({ ...p, voiceOutputEnabled: e.target.checked }))
              }
              className="accent-[#8B7CFF]"
            />
          </label>
          <div>
            <label className="mb-1.5 flex justify-between text-xs text-[#969EAD]">
              <span>Speech Rate</span>
              <span className="font-mono text-[#F5F5F7]">{preferences.speechRate}x</span>
            </label>
            <input
              type="range"
              min="0.7"
              max="1.5"
              step="0.1"
              value={preferences.speechRate}
              onChange={(e) =>
                setPreferences((p) => ({ ...p, speechRate: Number(e.target.value) }))
              }
              className="w-full accent-[#8B7CFF]"
            />
          </div>
        </section>

        <section className="space-y-4 rounded-xl border border-[#252C3A] bg-[#151A24] p-5">
          <div className="flex items-center gap-2">
            <Shield className="h-4 w-4 text-[#8B7CFF]" />
            <h3 className="text-sm font-semibold text-[#F5F5F7]">AI & Security Settings</h3>
          </div>
          <div className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3.5 py-2.5 text-xs text-[#969EAD]">
            AI Provider: <span className="text-[#F5F5F7]">{preferences.aiModelLabel}</span>
            <p className="mt-1 text-[11px]">
              API credentials are managed strictly on the backend and never stored in browser storage.
            </p>
          </div>
          <label className="flex items-center justify-between rounded-lg border border-[#252C3A] bg-[#10131B] px-3.5 py-2.5 text-xs">
            <span>Require Confirmation for Sensitive Actions</span>
            <input
              type="checkbox"
              checked={preferences.confirmSensitiveActions}
              onChange={(e) =>
                setPreferences((p) => ({ ...p, confirmSensitiveActions: e.target.checked }))
              }
              className="accent-[#8B7CFF]"
            />
          </label>
        </section>
      </div>
    </form>
  )
}
