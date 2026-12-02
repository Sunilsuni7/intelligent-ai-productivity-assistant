import { useState, useEffect, useCallback, useRef } from 'react'
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts'
import {
  CheckCircle2,
  AlertTriangle,
  Bot,
  FileText,
  Cpu,
  RefreshCw,
  Bell,
  TrendingUp,
} from 'lucide-react'
import ChartCard from '../components/ChartCard'
import DashboardCard from '../components/DashboardCard'
import EmptyState from '../components/EmptyState'
import LoadingSpinner from '../components/LoadingSpinner'
import ErrorState from '../components/ErrorState'
import { analyticsService } from '../services/analyticsService'

const TOOLTIP_STYLE = {
  backgroundColor: '#10131B',
  borderColor: '#252C3A',
  borderRadius: '8px',
  color: '#F5F5F7',
  fontSize: '12px',
}

export default function Analytics() {
  const [range, setRange] = useState('7d')
  const [customStart, setCustomStart] = useState('')
  const [customEnd, setCustomEnd] = useState('')
  const [refreshIntervalMs, setRefreshIntervalMs] = useState(30000)
  const [dashboard, setDashboard] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)
  const [lastUpdated, setLastUpdated] = useState(null)
  const isFetchingRef = useRef(false)

  const loadDashboard = useCallback(
    async ({ silent = false } = {}) => {
      if (range === 'custom' && (!customStart || !customEnd)) {
        return
      }
      if (isFetchingRef.current) return
      isFetchingRef.current = true
      if (!silent) setIsLoading(true)
      try {
        const res = await analyticsService.getDashboard({
          range,
          startDate: customStart,
          endDate: customEnd,
        })
        setDashboard(res)
        setLastUpdated(res?.last_updated || new Date().toISOString())
        setError(null)
      } catch (err) {
        setError(err.message || 'Unable to load analytics from backend.')
      } finally {
        isFetchingRef.current = false
        if (!silent) setIsLoading(false)
      }
    },
    [range, customStart, customEnd]
  )

  useEffect(() => {
    loadDashboard()
  }, [loadDashboard])

  useEffect(() => {
    if (!refreshIntervalMs) return
    const timer = setInterval(() => {
      loadDashboard({ silent: true })
    }, refreshIntervalMs)
    return () => clearInterval(timer)
  }, [refreshIntervalMs, loadDashboard])

  const prod = dashboard?.productivity
  const ai = dashboard?.ai_usage
  const docs = dashboard?.documents
  const pc = dashboard?.pc_performance

  const hasTaskActivity = Boolean(prod?.total_tasks > 0)
  const hasToolUsage = Boolean(ai?.top_tools?.length > 0)
  const hasDocTypes = Boolean(docs?.by_file_type?.length > 0)
  const hasPcHistory = Boolean(pc?.monitoring_available && pc?.history?.length > 0)

  const reminderBreakdown = prod?.reminders
    ? [
        { name: 'Completed', count: prod.reminders.completed },
        { name: 'Upcoming', count: prod.reminders.upcoming },
        { name: 'Overdue', count: prod.reminders.overdue },
        { name: 'Dismissed', count: prod.reminders.dismissed },
      ]
    : []

  return (
    <div className="space-y-6">
      {/* Header & Controls */}
      <div className="flex flex-col justify-between gap-3 lg:flex-row lg:items-center">
        <div>
          <h2 className="text-lg font-semibold text-[#F5F5F7]">Productivity Analytics</h2>
          <p className="text-xs text-[#969EAD]">
            Real-time intelligence across tasks, reminders, AI assistant, documents, and PC telemetry.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {[
            { key: 'today', label: 'Today' },
            { key: '7d', label: 'Last 7 days' },
            { key: '30d', label: 'Last 30 days' },
            { key: 'custom', label: 'Custom' },
          ].map((opt) => (
            <button
              key={opt.key}
              type="button"
              onClick={() => setRange(opt.key)}
              className={`rounded-lg border px-2.5 py-1.5 text-xs transition ${
                range === opt.key
                  ? 'border-[#8B7CFF] bg-[#8B7CFF]/15 text-[#F5F5F7]'
                  : 'border-[#252C3A] bg-[#151A24] text-[#969EAD] hover:text-[#F5F5F7]'
              }`}
            >
              {opt.label}
            </button>
          ))}

          <select
            value={refreshIntervalMs}
            onChange={(e) => setRefreshIntervalMs(Number(e.target.value))}
            aria-label="Analytics refresh interval"
            className="rounded-lg border border-[#252C3A] bg-[#151A24] px-2.5 py-1.5 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
          >
            <option value={10000}>10s auto</option>
            <option value={30000}>30s auto</option>
            <option value={60000}>60s auto</option>
            <option value={0}>Paused</option>
          </select>

          <button
            type="button"
            onClick={() => loadDashboard()}
            disabled={isLoading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#252C3A] bg-[#151A24] px-3 py-1.5 text-xs text-[#F5F5F7] transition hover:border-[#8B7CFF] disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {range === 'custom' && (
        <div className="flex flex-wrap items-center gap-2 rounded-xl border border-[#252C3A] bg-[#151A24] p-3 text-xs">
          <span className="text-[#969EAD]">Custom Range:</span>
          <input
            type="date"
            value={customStart}
            onChange={(e) => setCustomStart(e.target.value)}
            aria-label="Start date"
            className="rounded-lg border border-[#252C3A] bg-[#10131B] px-2.5 py-1 text-[#F5F5F7]"
          />
          <span className="text-[#969EAD]">to</span>
          <input
            type="date"
            value={customEnd}
            onChange={(e) => setCustomEnd(e.target.value)}
            aria-label="End date"
            className="rounded-lg border border-[#252C3A] bg-[#10131B] px-2.5 py-1 text-[#F5F5F7]"
          />
          <button
            type="button"
            onClick={() => loadDashboard()}
            disabled={!customStart || !customEnd}
            className="rounded-lg bg-[#8B7CFF] px-3 py-1 font-medium text-white disabled:opacity-40"
          >
            Apply
          </button>
        </div>
      )}

      {lastUpdated && (
        <p className="text-[11px] text-[#969EAD]">
          Range: {dashboard?.start_date} to {dashboard?.end_date} • Last updated:{' '}
          {new Date(lastUpdated).toLocaleString()}
        </p>
      )}

      {error && (
        <ErrorState
          title="Analytics Unavailable"
          message={error}
          onRetry={() => loadDashboard()}
        />
      )}

      {isLoading && !dashboard ? (
        <div className="flex h-64 items-center justify-center rounded-xl border border-[#252C3A] bg-[#151A24]">
          <LoadingSpinner label="Loading analytics..." />
        </div>
      ) : (
        <>
          {/* Overview KPI Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
            <DashboardCard
              title="Completion Rate"
              value={`${prod?.completion_rate ?? 0}%`}
              subtitle={`${prod?.completed_tasks ?? 0} of ${prod?.total_tasks ?? 0} tasks`}
              icon={TrendingUp}
              accent="primary"
            />
            <DashboardCard
              title="Completed Tasks"
              value={prod?.completed_tasks ?? 0}
              subtitle={`${prod?.in_progress_tasks ?? 0} in progress`}
              icon={CheckCircle2}
              accent="success"
            />
            <DashboardCard
              title="Overdue Tasks"
              value={prod?.overdue_tasks ?? 0}
              subtitle={`${prod?.pending_tasks ?? 0} pending total`}
              icon={AlertTriangle}
              accent="warning"
            />
            <DashboardCard
              title="AI Usage"
              value={ai?.total_tool_invocations ?? 0}
              subtitle={`${ai?.total_interactions ?? 0} chat turns • ${ai?.successful_executions ?? 0} ok`}
              icon={Bot}
              accent="secondary"
            />
            <DashboardCard
              title="Documents"
              value={docs?.total_documents ?? 0}
              subtitle={`${docs?.summarized_documents ?? 0} summarized • ${docs?.qa_activity ?? 0} Q&A`}
              icon={FileText}
              accent="primary"
            />
            <DashboardCard
              title="PC Avg CPU / RAM"
              value={
                pc?.monitoring_available && pc?.averages?.cpu_percent != null
                  ? `${pc.averages.cpu_percent}% / ${pc.averages.ram_percent}%`
                  : 'No Data'
              }
              subtitle={
                pc?.monitoring_available
                  ? `${pc.snapshot_count} snapshots • Peak CPU ${pc.peaks?.cpu_percent ?? 0}%`
                  : 'Connect PC agent to record'
              }
              icon={Cpu}
              accent="secondary"
            />
          </div>

          {/* Charts Grid */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <ChartCard
              title="Daily Productivity Trend"
              subtitle="Completed tasks & focus score over selected range"
              badge="Live DB"
            >
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={prod?.daily_trend || []}>
                    <defs>
                      <linearGradient id="analyticsProd" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#8B7CFF" stopOpacity={0.3} />
                        <stop offset="95%" stopColor="#8B7CFF" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid stroke="#252C3A" strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="day" stroke="#969EAD" fontSize={11} tickLine={false} axisLine={false} />
                    <YAxis stroke="#969EAD" fontSize={11} tickLine={false} axisLine={false} allowDecimals={false} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Area
                      type="monotone"
                      dataKey="completed"
                      name="Completed Tasks"
                      stroke="#8B7CFF"
                      strokeWidth={2}
                      fill="url(#analyticsProd)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Task Status & Priority Distribution"
              subtitle="Current task breakdown (no fabricated counts)"
              badge="Live DB"
            >
              {!hasTaskActivity ? (
                <EmptyState
                  icon={CheckCircle2}
                  title="No tasks recorded yet"
                  description="Create tasks to see status and priority breakdowns."
                  className="py-12"
                />
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={prod?.priority_distribution || []}>
                      <CartesianGrid stroke="#252C3A" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="name" stroke="#969EAD" fontSize={11} tickLine={false} axisLine={false} />
                      <YAxis stroke="#969EAD" fontSize={11} tickLine={false} axisLine={false} allowDecimals={false} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Bar dataKey="count" name="Tasks" fill="#6EA8FE" radius={[6, 6, 0, 0]} barSize={40} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </ChartCard>

            <ChartCard
              title="Reminder Statistics"
              subtitle={`Completion rate: ${prod?.reminders?.completion_rate ?? 0}%`}
              badge="Live DB"
            >
              {!prod?.reminders?.total ? (
                <EmptyState
                  icon={Bell}
                  title="No reminders recorded"
                  description="Schedule reminders to track completion and overdue metrics."
                  className="py-12"
                />
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={reminderBreakdown}>
                      <CartesianGrid stroke="#252C3A" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="name" stroke="#969EAD" fontSize={11} tickLine={false} axisLine={false} />
                      <YAxis stroke="#969EAD" fontSize={11} tickLine={false} axisLine={false} allowDecimals={false} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Bar dataKey="count" name="Reminders" fill="#8B7CFF" radius={[6, 6, 0, 0]} barSize={40} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </ChartCard>

            <ChartCard
              title="AI Tool Usage"
              subtitle={`Success: ${ai?.successful_executions ?? 0} • Failed: ${ai?.failed_executions ?? 0} • Confirmations: ${ai?.confirmation_required_actions ?? 0}`}
              badge="Live Audit"
            >
              {!hasToolUsage ? (
                <EmptyState
                  icon={Bot}
                  title="No AI tool invocations in range"
                  description="Use the AI Assistant to see your most frequent tools."
                  className="py-12"
                />
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={ai?.top_tools || []}>
                      <CartesianGrid stroke="#252C3A" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="tool" stroke="#969EAD" fontSize={10} tickLine={false} axisLine={false} />
                      <YAxis stroke="#969EAD" fontSize={11} tickLine={false} axisLine={false} allowDecimals={false} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Bar dataKey="count" name="Invocations" fill="#8B7CFF" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </ChartCard>

            <ChartCard
              title="Document Intelligence Activity"
              subtitle={`Processed: ${docs?.processed_documents ?? 0} • Key Points: ${docs?.key_points_extracted ?? 0} • Q&A: ${docs?.qa_activity ?? 0}`}
              badge="Live DB"
            >
              {!hasDocTypes ? (
                <EmptyState
                  icon={FileText}
                  title="No documents uploaded yet"
                  description="Upload PDF, DOCX, or TXT files to track document analytics."
                  className="py-12"
                />
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={docs?.by_file_type || []}>
                      <CartesianGrid stroke="#252C3A" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="file_type" stroke="#969EAD" fontSize={11} tickLine={false} axisLine={false} />
                      <YAxis stroke="#969EAD" fontSize={11} tickLine={false} axisLine={false} allowDecimals={false} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Bar dataKey="count" name="Documents" fill="#6EA8FE" radius={[6, 6, 0, 0]} barSize={44} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </ChartCard>

            <ChartCard
              title="PC CPU & RAM History"
              subtitle={
                pc?.monitoring_available
                  ? `Avg CPU ${pc.averages.cpu_percent}% (Peak ${pc.peaks.cpu_percent}%) • Avg RAM ${pc.averages.ram_percent}% (Peak ${pc.peaks.ram_percent}%)`
                  : 'Historical snapshots from Local PC Agent'
              }
              badge={pc?.agent_connected ? 'Agent Connected' : 'Historical'}
            >
              {!hasPcHistory ? (
                <EmptyState
                  icon={Cpu}
                  title="No PC performance snapshots"
                  description="Connect the Local PC Agent on PC Monitoring to record CPU & RAM history."
                  className="py-12"
                />
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={pc?.history || []}>
                      <CartesianGrid stroke="#252C3A" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="label" stroke="#969EAD" fontSize={10} tickLine={false} axisLine={false} />
                      <YAxis domain={[0, 100]} stroke="#969EAD" fontSize={11} unit="%" tickLine={false} axisLine={false} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Area
                        type="monotone"
                        dataKey="cpu_percent"
                        name="CPU %"
                        stroke="#8B7CFF"
                        fill="#8B7CFF"
                        fillOpacity={0.2}
                      />
                      <Area
                        type="monotone"
                        dataKey="ram_percent"
                        name="RAM %"
                        stroke="#6EA8FE"
                        fill="#6EA8FE"
                        fillOpacity={0.15}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}
            </ChartCard>
          </div>
        </>
      )}
    </div>
  )
}
