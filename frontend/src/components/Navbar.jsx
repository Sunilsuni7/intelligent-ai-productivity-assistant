import { useState, useRef, useEffect } from 'react'
import { Menu, RefreshCw, Bot, Bell, Check, CheckCheck, X } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import { NAV_ITEMS } from './Sidebar'
import { useApp } from '../context/AppContext'

export default function Navbar({ onOpenMobile }) {
  const { pathname } = useLocation()
  const {
    backendStatus,
    refreshHealth,
    notifications,
    unreadCount,
    markNotificationRead,
    markAllNotificationsRead,
    dismissNotification,
  } = useApp()

  const [notifOpen, setNotifOpen] = useState(false)
  const dropdownRef = useRef(null)

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target)) {
        setNotifOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  const activeItem = NAV_ITEMS.find((item) =>
    item.path === '/' ? pathname === '/' : pathname.startsWith(item.path)
  )

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-[#252C3A] bg-[#090B10]/90 px-4 backdrop-blur-md sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobile}
          aria-label="Open navigation menu"
          className="rounded-lg border border-[#252C3A] bg-[#151A24] p-2 text-[#969EAD] transition hover:text-[#F5F5F7] lg:hidden"
        >
          <Menu className="h-4 w-4" />
        </button>
        <div>
          <h1 className="text-base font-semibold tracking-tight text-[#F5F5F7]">
            {activeItem?.label || 'Workspace'}
          </h1>
          <p className="hidden text-xs text-[#969EAD] sm:block">
            Intelligent AI Personal Computer Assistant
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2.5">
        {/* Notifications Bell */}
        <div className="relative" ref={dropdownRef}>
          <button
            type="button"
            onClick={() => setNotifOpen((o) => !o)}
            aria-label="Notifications"
            className="relative rounded-lg border border-[#252C3A] bg-[#151A24] p-2 text-[#969EAD] transition hover:border-[#8B7CFF] hover:text-[#F5F5F7]"
          >
            <Bell className="h-4 w-4" />
            {unreadCount > 0 && (
              <span
                data-testid="notification-badge"
                className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#8B7CFF] px-1 text-[10px] font-semibold text-white"
              >
                {unreadCount > 9 ? '9+' : unreadCount}
              </span>
            )}
          </button>

          {notifOpen && (
            <div className="absolute right-0 mt-2 w-80 rounded-xl border border-[#252C3A] bg-[#151A24] shadow-2xl">
              <div className="flex items-center justify-between border-b border-[#252C3A] px-4 py-3">
                <span className="text-xs font-semibold text-[#F5F5F7]">
                  Notifications ({unreadCount} unread)
                </span>
                {unreadCount > 0 && (
                  <button
                    type="button"
                    onClick={markAllNotificationsRead}
                    className="inline-flex items-center gap-1 text-[11px] text-[#6EA8FE] hover:underline"
                  >
                    <CheckCheck className="h-3 w-3" />
                    Mark all read
                  </button>
                )}
              </div>

              <div className="max-h-72 divide-y divide-[#252C3A] overflow-y-auto">
                {notifications.length === 0 ? (
                  <p className="px-4 py-6 text-center text-xs text-[#969EAD]">
                    No active notifications.
                  </p>
                ) : (
                  notifications.map((n) => (
                    <div
                      key={n.id}
                      className={`flex items-start justify-between gap-2 px-4 py-3 text-xs ${
                        n.is_read ? 'opacity-70' : 'bg-[#8B7CFF]/5'
                      }`}
                    >
                      <div className="min-w-0 flex-1">
                        <p className="font-medium text-[#F5F5F7]">{n.title}</p>
                        <p className="mt-0.5 text-[11px] text-[#969EAD]">{n.message}</p>
                      </div>
                      <div className="flex shrink-0 items-center gap-1">
                        {!n.is_read && (
                          <button
                            type="button"
                            onClick={() => markNotificationRead(n.id)}
                            title="Mark as read"
                            aria-label={`Mark ${n.title} read`}
                            className="rounded p-1 text-[#969EAD] hover:bg-[#10131B] hover:text-[#6EA8FE]"
                          >
                            <Check className="h-3 w-3" />
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => dismissNotification(n.id)}
                          title="Dismiss"
                          aria-label={`Dismiss ${n.title}`}
                          className="rounded p-1 text-[#969EAD] hover:bg-[#10131B] hover:text-rose-400"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>

        <button
          type="button"
          onClick={refreshHealth}
          title="Check backend connection"
          className="inline-flex items-center gap-2 rounded-lg border border-[#252C3A] bg-[#151A24] px-3 py-1.5 text-xs text-[#969EAD] transition hover:border-[#343E52] hover:text-[#F5F5F7]"
        >
          <span
            className={`h-2 w-2 rounded-full ${
              backendStatus.online ? 'bg-emerald-400' : 'bg-amber-400'
            }`}
          />
          <span className="hidden sm:inline">
            {backendStatus.online ? 'API Online' : 'API Offline'}
          </span>
          <RefreshCw className="h-3 w-3 opacity-70" />
        </button>

        <Link
          to="/assistant"
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#8B7CFF] px-3 py-1.5 text-xs font-medium text-white transition hover:bg-[#7A69F5]"
        >
          <Bot className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Ask AI</span>
        </Link>
      </div>
    </header>
  )
}
