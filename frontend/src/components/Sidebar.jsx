import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  Bot,
  CheckSquare,
  Bell,
  FileText,
  Brain,
  Cpu,
  BarChart3,
  History,
  Settings,
  PanelLeftClose,
  PanelLeftOpen,
  X,
  Sparkles,
  LogOut,
} from 'lucide-react'
import { cn } from '../utils/cn'
import { useApp } from '../context/AppContext'
import { useAuth } from '../context/AuthContext'

export const NAV_ITEMS = [
  { label: 'Dashboard', path: '/', icon: LayoutDashboard },
  { label: 'AI Assistant', path: '/assistant', icon: Bot },
  { label: 'Tasks', path: '/tasks', icon: CheckSquare },
  { label: 'Reminders', path: '/reminders', icon: Bell },
  { label: 'Documents', path: '/documents', icon: FileText },
  { label: 'Personal Memory', path: '/memory', icon: Brain },
  { label: 'PC Monitoring', path: '/monitoring', icon: Cpu },
  { label: 'Analytics', path: '/analytics', icon: BarChart3 },
  { label: 'Activity History', path: '/activity', icon: History },
  { label: 'Settings', path: '/settings', icon: Settings },
]

export default function Sidebar({ collapsed, onToggleCollapse, mobileOpen, onCloseMobile }) {
  const { preferences } = useApp()
  const { user, logout } = useAuth()

  const displayName = user?.display_name || preferences.displayName || 'User'
  const role = user?.role || preferences.role || 'Member'
  const initials = displayName
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase()

  const renderLinks = () => (
    <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4" aria-label="Main navigation">
      {NAV_ITEMS.map((item) => {
        const Icon = item.icon
        return (
          <NavLink
            key={item.path}
            to={item.path}
            end={item.path === '/'}
            onClick={onCloseMobile}
            title={collapsed ? item.label : undefined}
            className={({ isActive }) =>
              cn(
                'group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-all duration-150',
                isActive
                  ? 'border border-[#8B7CFF]/30 bg-[#8B7CFF]/12 text-[#F5F5F7]'
                  : 'border border-transparent text-[#969EAD] hover:bg-[#151A24] hover:text-[#F5F5F7]',
                collapsed && 'justify-center px-2'
              )
            }
          >
            {({ isActive }) => (
              <>
                <Icon
                  className={cn(
                    'h-4 w-4 shrink-0 transition-colors',
                    isActive ? 'text-[#8B7CFF]' : 'text-[#969EAD] group-hover:text-[#F5F5F7]'
                  )}
                />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </>
            )}
          </NavLink>
        )
      })}
    </nav>
  )

  return (
    <>
      {/* Mobile Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 backdrop-blur-xs lg:hidden"
          onClick={onCloseMobile}
        />
      )}

      {/* Sidebar Container */}
      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-50 flex flex-col border-r border-[#252C3A] bg-[#10131B] transition-all duration-200 lg:static',
          collapsed ? 'lg:w-[72px]' : 'lg:w-64',
          mobileOpen ? 'w-64 translate-x-0' : '-translate-x-full lg:translate-x-0'
        )}
      >
        {/* Brand Header */}
        <div className="flex h-16 items-center justify-between border-b border-[#252C3A] px-4">
          <div className={cn('flex items-center gap-2.5 overflow-hidden', collapsed && 'justify-center')}>
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#8B7CFF]/40 bg-[#8B7CFF]/15 text-[#8B7CFF]">
              <Sparkles className="h-4 w-4" />
            </div>
            {!collapsed && (
              <div className="truncate">
                <p className="text-sm font-semibold tracking-tight text-[#F5F5F7]">AssistantOS</p>
                <p className="text-[11px] text-[#969EAD]">AI Workspace</p>
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="hidden rounded-lg p-1.5 text-[#969EAD] transition hover:bg-[#151A24] hover:text-[#F5F5F7] lg:inline-flex"
          >
            {collapsed ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
          </button>

          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className="rounded-lg p-1.5 text-[#969EAD] transition hover:bg-[#151A24] hover:text-[#F5F5F7] lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {renderLinks()}

        {/* User Profile Footer */}
        <div className="border-t border-[#252C3A] p-3">
          <div
            className={cn(
              'flex items-center gap-3 rounded-lg border border-[#252C3A] bg-[#151A24] p-2.5',
              collapsed && 'justify-center p-2'
            )}
          >
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#6EA8FE]/15 text-xs font-semibold text-[#6EA8FE]">
              {initials}
            </div>
            {!collapsed && (
              <div className="min-w-0 flex-1">
                <p className="truncate text-xs font-medium text-[#F5F5F7]">
                  {displayName}
                </p>
                <p className="truncate text-[11px] text-[#969EAD]">{role}</p>
              </div>
            )}
            <button
              type="button"
              onClick={logout}
              title="Sign out"
              aria-label="Sign out"
              className="rounded-lg p-1.5 text-[#969EAD] transition hover:bg-[#10131B] hover:text-rose-400"
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </aside>
    </>
  )
}
