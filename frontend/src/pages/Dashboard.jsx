import { Link } from 'react-router-dom'
import {
  CheckSquare,
  CheckCircle2,
  Clock,
  Bell,
  TrendingUp,
  Bot,
  Plus,
  FileText,
  Cpu,
  ArrowUpRight,
  AlertTriangle,
  Calendar,
} from 'lucide-react'
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts'
import DashboardCard from '../components/DashboardCard'
import ChartCard from '../components/ChartCard'
import EmptyState from '../components/EmptyState'
import LoadingSpinner from '../components/LoadingSpinner'
import ErrorState from '../components/ErrorState'
import { useApp } from '../context/AppContext'

export default function Dashboard() {
  const {
    tasks,
    reminders,
    activityLogs,
    analyticsOverview,
    productivitySeries,
    dataLoading,
    dataError,
    refreshAll,
    preferences,
  } = useApp()

  const todayStr = new Date().toISOString().slice(0, 10)
  const totalTasks = analyticsOverview?.total_tasks ?? tasks.length
  const completedTasks =
    analyticsOverview?.completed_tasks ?? tasks.filter((t) => t.status === 'completed').length
  const pendingTasks =
    analyticsOverview?.pending_tasks ?? tasks.filter((t) => t.status === 'pending').length
  const overdueTasks =
    analyticsOverview?.overdue_tasks ??
    tasks.filter((t) => t.status !== 'completed' && t.dueDate && t.dueDate < todayStr).length
  const upcomingCount =
    analyticsOverview?.upcoming_reminders ??
    reminders.filter((r) => r.status === 'pending').length
  const productivityScore =
    analyticsOverview?.productivity_score ??
    (totalTasks > 0 ? Math.round((completedTasks / totalTasks) * 100) : 0)
  const todaySchedule = analyticsOverview?.today_schedule || []

  const todayFormatted = new Date().toLocaleDateString(undefined, {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
    year: 'numeric',
  })

  return (
    <div className="space-y-6">
      {dataError && (
        <ErrorState
          title="Backend Sync Error"
          message={dataError}
          onRetry={refreshAll}
        />
      )}

      {/* Welcome Banner */}
      <div className="flex flex-col justify-between gap-4 rounded-xl border border-[#252C3A] bg-[#151A24] p-6 sm:flex-row sm:items-center">
        <div>
          <p className="font-mono text-xs uppercase tracking-wider text-[#8B7CFF]">
            {todayFormatted}
          </p>
          <h2 className="mt-1 text-xl font-semibold text-[#F5F5F7]">
            Welcome back, {preferences.displayName}
          </h2>
          <p className="mt-1 text-sm text-[#969EAD]">
            You have {pendingTasks} pending {pendingTasks === 1 ? 'task' : 'tasks'},{' '}
            {overdueTasks} overdue, and {upcomingCount} upcoming{' '}
            {upcomingCount === 1 ? 'reminder' : 'reminders'}.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            to="/assistant"
            className="inline-flex items-center gap-2 rounded-lg bg-[#8B7CFF] px-4 py-2 text-xs font-medium text-white transition hover:bg-[#7A69F5]"
          >
            <Bot className="h-4 w-4" />
            Open AI Assistant
          </Link>
          <Link
            to="/tasks"
            className="inline-flex items-center gap-2 rounded-lg border border-[#252C3A] bg-[#10131B] px-4 py-2 text-xs font-medium text-[#F5F5F7] transition hover:border-[#6EA8FE]"
          >
            <Plus className="h-4 w-4" />
            New Task
          </Link>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <DashboardCard
          title="Total Tasks"
          value={totalTasks}
          subtitle="Persisted in database"
          icon={CheckSquare}
          accent="primary"
        />
        <DashboardCard
          title="Pending"
          value={pendingTasks}
          subtitle="Awaiting action"
          icon={Clock}
          accent="warning"
        />
        <DashboardCard
          title="Completed"
          value={completedTasks}
          subtitle="Finished tasks"
          icon={CheckCircle2}
          accent="success"
        />
        <DashboardCard
          title="Overdue"
          value={overdueTasks}
          subtitle="Past due date"
          icon={AlertTriangle}
          accent="warning"
        />
        <DashboardCard
          title="Upcoming Reminders"
          value={upcomingCount}
          subtitle="Scheduled alerts"
          icon={Bell}
          accent="secondary"
        />
        <DashboardCard
          title="Completion Rate"
          value={`${productivityScore}%`}
          subtitle="Task completion"
          icon={TrendingUp}
          accent="primary"
        />
      </div>

      {/* Charts + Today's Schedule & Recent Activity */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <ChartCard
          title="Weekly Productivity Summary"
          subtitle="7-day database activity & task completion"
          badge="Live API"
          className="lg:col-span-2"
        >
          {dataLoading && productivitySeries.length === 0 ? (
            <div className="flex h-64 items-center justify-center">
              <LoadingSpinner label="Loading productivity metrics..." />
            </div>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={productivitySeries}>
                  <defs>
                    <linearGradient id="scoreFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#8B7CFF" stopOpacity={0.3} />
                      <stop offset="95%" stopColor="#8B7CFF" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="#252C3A" strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="day" stroke="#969EAD" fontSize={12} tickLine={false} axisLine={false} />
                  <YAxis stroke="#969EAD" fontSize={12} tickLine={false} axisLine={false} domain={[0, 100]} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#10131B',
                      borderColor: '#252C3A',
                      borderRadius: '8px',
                      color: '#F5F5F7',
                      fontSize: '12px',
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="productivity"
                    stroke="#8B7CFF"
                    strokeWidth={2}
                    fill="url(#scoreFill)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <div className="space-y-6">
          {/* Today's Schedule */}
          <div className="rounded-xl border border-[#252C3A] bg-[#151A24] p-5">
            <div className="flex items-center justify-between">
              <h3 className="flex items-center gap-2 text-sm font-semibold text-[#F5F5F7]">
                <Calendar className="h-4 w-4 text-[#8B7CFF]" />
                Today&apos;s Schedule
              </h3>
              <Link to="/reminders" className="text-xs text-[#6EA8FE] hover:underline">
                Calendar
              </Link>
            </div>
            <div className="mt-3 space-y-2">
              {todaySchedule.length === 0 ? (
                <p className="py-4 text-center text-xs text-[#969EAD]">
                  Nothing scheduled for today.
                </p>
              ) : (
                todaySchedule.slice(0, 5).map((item) => (
                  <div
                    key={`${item.type}-${item.id}`}
                    className="flex items-center justify-between rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs"
                  >
                    <span className="truncate text-[#F5F5F7]">{item.title}</span>
                    <span className="ml-2 shrink-0 font-mono text-[11px] text-[#6EA8FE]">
                      {item.time}
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="rounded-xl border border-[#252C3A] bg-[#151A24] p-5">
            <h3 className="text-sm font-semibold text-[#F5F5F7]">Quick Actions</h3>
            <div className="mt-3 grid grid-cols-2 gap-2.5">
              <Link
                to="/assistant"
                className="flex items-center justify-between rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2.5 text-xs font-medium text-[#F5F5F7] transition hover:border-[#8B7CFF]"
              >
                <span className="flex items-center gap-2">
                  <Bot className="h-3.5 w-3.5 text-[#8B7CFF]" />
                  AI Chat
                </span>
                <ArrowUpRight className="h-3.5 w-3.5 text-[#969EAD]" />
              </Link>
              <Link
                to="/reminders"
                className="flex items-center justify-between rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2.5 text-xs font-medium text-[#F5F5F7] transition hover:border-[#6EA8FE]"
              >
                <span className="flex items-center gap-2">
                  <Bell className="h-3.5 w-3.5 text-[#6EA8FE]" />
                  Reminder
                </span>
                <ArrowUpRight className="h-3.5 w-3.5 text-[#969EAD]" />
              </Link>
              <Link
                to="/documents"
                className="flex items-center justify-between rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2.5 text-xs font-medium text-[#F5F5F7] transition hover:border-[#8B7CFF]"
              >
                <span className="flex items-center gap-2">
                  <FileText className="h-3.5 w-3.5 text-[#8B7CFF]" />
                  Docs
                </span>
                <ArrowUpRight className="h-3.5 w-3.5 text-[#969EAD]" />
              </Link>
              <Link
                to="/monitoring"
                className="flex items-center justify-between rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2.5 text-xs font-medium text-[#F5F5F7] transition hover:border-[#6EA8FE]"
              >
                <span className="flex items-center gap-2">
                  <Cpu className="h-3.5 w-3.5 text-[#6EA8FE]" />
                  PC Monitor
                </span>
                <ArrowUpRight className="h-3.5 w-3.5 text-[#969EAD]" />
              </Link>
            </div>
          </div>

          <div className="rounded-xl border border-[#252C3A] bg-[#151A24] p-5">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-[#F5F5F7]">Recent Assistant Activity</h3>
              <Link to="/activity" className="text-xs text-[#6EA8FE] hover:underline">
                View all
              </Link>
            </div>
            <div className="mt-3 space-y-2.5">
              {activityLogs.length === 0 ? (
                <EmptyState
                  icon={Bot}
                  title="No tool runs yet"
                  description="Send a command in AI Assistant to record live tool activity."
                  className="py-6"
                />
              ) : (
                activityLogs.slice(0, 4).map((log) => (
                  <div
                    key={log.id}
                    className="flex items-center justify-between rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs"
                  >
                    <span className="truncate font-mono text-[#F5F5F7]">{log.tool}</span>
                    <span className="text-[#969EAD]">{log.status}</span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
