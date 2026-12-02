import { useState, useMemo } from 'react'
import { History, Search, RefreshCw } from 'lucide-react'
import EmptyState from '../components/EmptyState'
import { useApp } from '../context/AppContext'

export default function ActivityHistory() {
  const { activityLogs, refreshActivity } = useApp()
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')

  const filtered = useMemo(() => {
    return activityLogs.filter((log) => {
      const matchesSearch =
        (log.tool || '').toLowerCase().includes(search.toLowerCase()) ||
        (log.prompt || '').toLowerCase().includes(search.toLowerCase())
      const matchesStatus = statusFilter === 'all' || log.status === statusFilter
      return matchesSearch && matchesStatus
    })
  }, [activityLogs, search, statusFilter])

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-lg font-semibold text-[#F5F5F7]">Activity History</h2>
          <p className="text-xs text-[#969EAD]">
            Persisted audit trail of AI tool executions, statuses, and durations.
          </p>
        </div>
        <button
          type="button"
          onClick={refreshActivity}
          className="inline-flex items-center gap-1.5 rounded-lg border border-[#252C3A] bg-[#151A24] px-3 py-1.5 text-xs text-[#F5F5F7] transition hover:border-[#8B7CFF]"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      <div className="grid grid-cols-1 gap-3 rounded-xl border border-[#252C3A] bg-[#151A24] p-4 sm:grid-cols-3">
        <div className="relative sm:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#969EAD]" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by tool name or arguments..."
            className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] py-2 pl-9 pr-3 text-xs text-[#F5F5F7] placeholder:text-[#969EAD] focus:border-[#8B7CFF] focus:outline-none"
          />
        </div>

        <select
          aria-label="Filter by execution status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
        >
          <option value="all">All Statuses</option>
          <option value="SUCCESS">SUCCESS</option>
          <option value="ERROR">ERROR</option>
          <option value="PENDING_CONFIRMATION">PENDING_CONFIRMATION</option>
          <option value="CANCELLED">CANCELLED</option>
        </select>
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          icon={History}
          title="No tool executions recorded"
          description="Commands executed through the AI Assistant will be logged here with timestamps and durations."
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-[#252C3A] bg-[#151A24]">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#252C3A] bg-[#10131B] text-[#969EAD]">
                <tr>
                  <th className="px-4 py-3 font-medium">Timestamp</th>
                  <th className="px-4 py-3 font-medium">Tool</th>
                  <th className="px-4 py-3 font-medium">Arguments</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Duration</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#252C3A]">
                {filtered.map((log) => (
                  <tr key={log.id} className="hover:bg-[#10131B]/50">
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-[#969EAD]">
                      {log.timestamp || '—'}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-[#6EA8FE]">
                      {log.tool}
                    </td>
                    <td className="max-w-xs truncate px-4 py-3 font-mono text-[#F5F5F7]">
                      {log.prompt || '{}'}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <span
                        className={`rounded px-2 py-0.5 font-mono text-[11px] ${
                          log.status === 'SUCCESS'
                            ? 'bg-emerald-500/10 text-emerald-400'
                            : log.status === 'ERROR'
                            ? 'bg-rose-500/10 text-rose-400'
                            : 'bg-amber-500/10 text-amber-300'
                        }`}
                      >
                        {log.status}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-[#969EAD]">
                      {log.duration}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
