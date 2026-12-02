import { useState, useEffect, useCallback } from 'react'
import {
  Cpu,
  HardDrive,
  MemoryStick,
  Battery,
  Monitor,
  Wifi,
  WifiOff,
  Server,
  RefreshCw,
  Clock,
  Power,
  Search,
  AlertTriangle,
  Play,
  FolderOpen,
  XCircle,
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
import ConfirmationDialog from '../components/ConfirmationDialog'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import LoadingSpinner from '../components/LoadingSpinner'
import { useApp } from '../context/AppContext'
import { pcMonitorService } from '../services/pcMonitorService'

export default function PCMonitoring() {
  const { backendStatus } = useApp()

  const [agentState, setAgentState] = useState('disconnected') // disconnected | connecting | connected | error
  const [lastUpdated, setLastUpdated] = useState(null)
  const [metrics, setMetrics] = useState(null)
  const [history, setHistory] = useState([])
  const [processData, setProcessData] = useState({
    processes: [],
    permission_restricted_count: 0,
    total_inspected: 0,
  })
  const [search, setSearch] = useState('')
  const [sortBy, setSortBy] = useState('cpu')
  const [refreshIntervalMs, setRefreshIntervalMs] = useState(10000)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState(null)
  const [actionMsg, setActionMsg] = useState(null)
  const [pendingAction, setPendingAction] = useState(null)
  const [pendingTerminate, setPendingTerminate] = useState(null)

  const fetchLiveData = useCallback(
    async ({ silent = false } = {}) => {
      if (!silent) setIsLoading(true)
      try {
        const [metricsRes, procRes] = await Promise.all([
          pcMonitorService.getMetrics(),
          pcMonitorService.getProcesses({ search, sortBy, limit: 50 }),
        ])
        setMetrics(metricsRes.metrics)
        setHistory(Array.isArray(metricsRes.history) ? metricsRes.history : [])
        setProcessData(
          procRes || { processes: [], permission_restricted_count: 0, total_inspected: 0 }
        )
        setAgentState('connected')
        setLastUpdated(metricsRes.metrics?.collected_at || new Date().toISOString())
        setError(null)
      } catch (err) {
        if (err.status === 503) {
          setAgentState('disconnected')
          setMetrics(null)
        } else {
          setAgentState('error')
          setError(err.message || 'Failed to read telemetry from local PC agent.')
        }
      } finally {
        if (!silent) setIsLoading(false)
      }
    },
    [search, sortBy]
  )

  useEffect(() => {
    let active = true
    async function initStatus() {
      try {
        const st = await pcMonitorService.getStatus()
        if (!active) return
        if (st?.connected) {
          setAgentState('connected')
          setLastUpdated(st.last_updated || null)
          await fetchLiveData()
        } else {
          setAgentState(st?.state || 'disconnected')
        }
      } catch {
        if (active) setAgentState('disconnected')
      }
    }
    initStatus()
    return () => {
      active = false
    }
  }, [fetchLiveData])

  useEffect(() => {
    if (agentState !== 'connected' || !refreshIntervalMs) return
    const timer = setInterval(() => {
      fetchLiveData({ silent: true })
    }, refreshIntervalMs)
    return () => clearInterval(timer)
  }, [agentState, refreshIntervalMs, fetchLiveData])

  const handleConnect = async () => {
    setError(null)
    setActionMsg(null)
    setAgentState('connecting')
    try {
      const st = await pcMonitorService.connect()
      if (st?.connected) {
        setAgentState('connected')
        await fetchLiveData()
      } else {
        setAgentState('error')
        setError(st?.error || 'Unable to pair local PC agent.')
      }
    } catch (err) {
      setAgentState('error')
      setError(err.message || 'Unable to start local PC agent.')
    }
  }

  const handleDisconnect = async () => {
    setError(null)
    setActionMsg(null)
    try {
      await pcMonitorService.disconnect()
      setAgentState('disconnected')
      setMetrics(null)
      setProcessData({ processes: [], permission_restricted_count: 0, total_inspected: 0 })
    } catch (err) {
      setError(err.message || 'Failed to disconnect local PC agent.')
    }
  }

  const confirmActionExecution = async () => {
    if (!pendingAction) return
    const req = pendingAction
    setPendingAction(null)
    setError(null)
    try {
      const res = await pcMonitorService.executeAction({
        action: req.action,
        params: req.params,
        confirm: true,
      })
      setActionMsg(res.message || 'Action completed.')
    } catch (err) {
      setError(err.message || 'Local action failed.')
    }
  }

  const confirmProcessTerminate = async () => {
    if (!pendingTerminate) return
    const proc = pendingTerminate
    setPendingTerminate(null)
    setError(null)
    try {
      const res = await pcMonitorService.terminateProcess({
        pid: proc.pid,
        processName: proc.name,
        confirm: true,
      })
      setActionMsg(res.message || `Terminated ${proc.name} (PID ${proc.pid}).`)
      await fetchLiveData({ silent: true })
    } catch (err) {
      setError(err.message || 'Process termination rejected.')
    }
  }

  const chartData = history.map((h) => ({
    time: new Date(h.recorded_at).toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    }),
    cpu: h.cpu_percent ?? 0,
    ram: h.ram_percent ?? 0,
  }))

  const isConnected = agentState === 'connected'

  return (
    <div className="space-y-6">
      {/* Header & Agent Controls */}
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-lg font-semibold text-[#F5F5F7]">PC Monitoring</h2>
          <p className="text-xs text-[#969EAD]">
            Loopback-only (<code className="text-[#6EA8FE]">127.0.0.1</code>) hardware telemetry,
            running processes, and allowlisted local actions.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            data-testid="agent-status-badge"
            className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs ${
              isConnected
                ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                : agentState === 'connecting'
                ? 'border-[#6EA8FE]/30 bg-[#6EA8FE]/10 text-[#6EA8FE]'
                : agentState === 'error'
                ? 'border-rose-500/30 bg-rose-500/10 text-rose-300'
                : 'border-amber-500/30 bg-amber-500/10 text-amber-300'
            }`}
          >
            {isConnected ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
            <span>
              Local Agent:{' '}
              {agentState === 'connected'
                ? 'Connected'
                : agentState === 'connecting'
                ? 'Connecting...'
                : agentState === 'error'
                ? 'Error'
                : 'Disconnected'}
            </span>
          </div>

          {isConnected ? (
            <>
              <select
                value={refreshIntervalMs}
                onChange={(e) => setRefreshIntervalMs(Number(e.target.value))}
                aria-label="Refresh interval"
                className="rounded-lg border border-[#252C3A] bg-[#151A24] px-2.5 py-1.5 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
              >
                <option value={5000}>5s refresh</option>
                <option value={10000}>10s refresh</option>
                <option value={30000}>30s refresh</option>
                <option value={0}>Paused</option>
              </select>

              <button
                type="button"
                onClick={() => fetchLiveData()}
                disabled={isLoading}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#252C3A] bg-[#151A24] px-3 py-1.5 text-xs text-[#F5F5F7] transition hover:border-[#8B7CFF] disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? 'animate-spin' : ''}`} />
                Refresh
              </button>

              <button
                type="button"
                onClick={handleDisconnect}
                className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-xs text-rose-300 transition hover:bg-rose-500/20"
              >
                <Power className="h-3.5 w-3.5" />
                Disconnect
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={handleConnect}
              disabled={agentState === 'connecting'}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#8B7CFF] px-3.5 py-1.5 text-xs font-medium text-white transition hover:bg-[#7A69F5] disabled:opacity-50"
            >
              <Power className="h-3.5 w-3.5" />
              {agentState === 'connecting' ? 'Connecting...' : 'Connect Agent'}
            </button>
          )}
        </div>
      </div>

      {lastUpdated && (
        <p className="text-[11px] text-[#969EAD]">
          Last updated: {new Date(lastUpdated).toLocaleString()}
        </p>
      )}

      {actionMsg && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-300">
          {actionMsg}
        </div>
      )}

      {error && (
        <ErrorState
          title="PC Monitoring Error"
          message={error}
          onRetry={() => (isConnected ? fetchLiveData() : handleConnect())}
        />
      )}

      {metrics?.warnings?.length > 0 && (
        <div className="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>{metrics.warnings.join(' | ')}</div>
        </div>
      )}

      {isLoading && !metrics && <LoadingSpinner label="Fetching local system telemetry..." />}

      {/* System Overview */}
      <div className="space-y-3">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-[#969EAD]">
          System Overview
        </h3>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <DashboardCard
            title="CPU Usage"
            value={
              isConnected && metrics?.cpu?.percent != null
                ? `${metrics.cpu.percent}%`
                : 'Unavailable'
            }
            subtitle={
              isConnected && metrics?.cpu
                ? `${metrics.cpu.physical_cores} physical / ${metrics.cpu.logical_cores} logical cores`
                : 'Connect local agent to stream CPU %'
            }
            icon={Cpu}
            accent="primary"
          />
          <DashboardCard
            title="RAM Usage"
            value={
              isConnected && metrics?.memory?.percent != null
                ? `${metrics.memory.percent}%`
                : 'Unavailable'
            }
            subtitle={
              isConnected && metrics?.memory
                ? `${metrics.memory.used_gb} GB used / ${metrics.memory.available_gb} GB free (${metrics.memory.total_gb} GB)`
                : 'Connect local agent to stream memory'
            }
            icon={MemoryStick}
            accent="secondary"
          />
          <DashboardCard
            title="Disk Usage"
            value={
              isConnected && metrics?.disk?.percent != null
                ? `${metrics.disk.percent}%`
                : 'Unavailable'
            }
            subtitle={
              isConnected && metrics?.disk
                ? `${metrics.disk.free_gb} GB free of ${metrics.disk.total_gb} GB (${metrics.disk.path})`
                : 'Connect local agent to stream storage'
            }
            icon={HardDrive}
            accent="primary"
          />
          <DashboardCard
            title="Battery Status"
            value={
              !isConnected || !metrics
                ? 'Unavailable'
                : metrics.battery?.available
                ? `${metrics.battery.percent}%`
                : 'No Battery'
            }
            subtitle={
              isConnected && metrics?.battery
                ? metrics.battery.status
                : 'Connect local agent for power telemetry'
            }
            icon={Battery}
            accent="warning"
          />
          <DashboardCard
            title="Network Status"
            value={
              !isConnected || !metrics
                ? 'Unavailable'
                : metrics.network?.connected
                ? 'Connected'
                : 'Offline'
            }
            subtitle={
              isConnected && metrics?.network
                ? `Sent ${metrics.network.bytes_sent_mb} MB • Recv ${metrics.network.bytes_recv_mb} MB`
                : 'Connect local agent for network state'
            }
            icon={Wifi}
            accent={metrics?.network?.connected ? 'success' : 'warning'}
          />
          <DashboardCard
            title="Uptime & OS"
            value={
              isConnected && metrics?.uptime ? metrics.uptime.formatted : 'Unavailable'
            }
            subtitle={
              isConnected && metrics?.os
                ? `${metrics.os.name} ${metrics.os.release} (${metrics.os.architecture})`
                : 'Requires paired local device'
            }
            icon={Clock}
            accent="secondary"
          />
        </div>
      </div>

      {/* Performance History Charts */}
      <div className="rounded-xl border border-[#252C3A] bg-[#151A24] p-5">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-[#F5F5F7]">CPU & RAM History</h3>
            <p className="text-xs text-[#969EAD]">
              Rolling telemetry window (retained up to 60 snapshots per user)
            </p>
          </div>
        </div>
        {chartData.length === 0 ? (
          <EmptyState
            icon={Monitor}
            title="No live telemetry history yet"
            description="Connect the local PC agent to record real CPU and RAM samples."
            className="py-8"
          />
        ) : (
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#252C3A" />
                <XAxis dataKey="time" stroke="#969EAD" fontSize={11} />
                <YAxis domain={[0, 100]} stroke="#969EAD" fontSize={11} unit="%" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#10131B',
                    borderColor: '#252C3A',
                    fontSize: '12px',
                    color: '#F5F5F7',
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="cpu"
                  name="CPU %"
                  stroke="#8B7CFF"
                  fill="#8B7CFF"
                  fillOpacity={0.2}
                />
                <Area
                  type="monotone"
                  dataKey="ram"
                  name="RAM %"
                  stroke="#6EA8FE"
                  fill="#6EA8FE"
                  fillOpacity={0.15}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Controlled Local PC Actions */}
      <div className="rounded-xl border border-[#252C3A] bg-[#151A24] p-5">
        <div className="mb-3">
          <h3 className="text-sm font-semibold text-[#F5F5F7]">Controlled Local Actions</h3>
          <p className="text-xs text-[#969EAD]">
            Only explicitly allowlisted actions are permitted. Each action requires confirmation.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <button
            type="button"
            disabled={!isConnected}
            onClick={() =>
              setPendingAction({
                label: 'Open Notepad',
                description: 'Launch Notepad (notepad.exe) on your local Windows machine?',
                action: 'open_app',
                params: { app_name: 'notepad' },
              })
            }
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] transition hover:border-[#8B7CFF] disabled:opacity-40"
          >
            <Play className="h-3.5 w-3.5 text-[#8B7CFF]" />
            Open Notepad
          </button>
          <button
            type="button"
            disabled={!isConnected}
            onClick={() =>
              setPendingAction({
                label: 'Open Calculator',
                description: 'Launch Calculator (calc.exe) on your local Windows machine?',
                action: 'open_app',
                params: { app_name: 'calculator' },
              })
            }
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] transition hover:border-[#8B7CFF] disabled:opacity-40"
          >
            <Play className="h-3.5 w-3.5 text-[#6EA8FE]" />
            Open Calculator
          </button>
          <button
            type="button"
            disabled={!isConnected}
            onClick={() =>
              setPendingAction({
                label: 'Open Downloads Folder',
                description: 'Open your approved Downloads folder in File Explorer?',
                action: 'open_folder',
                params: { folder: 'downloads' },
              })
            }
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#252C3A] bg-[#10131B] px-3 py-2 text-xs text-[#F5F5F7] transition hover:border-[#8B7CFF] disabled:opacity-40"
          >
            <FolderOpen className="h-3.5 w-3.5 text-emerald-400" />
            Open Downloads
          </button>
        </div>
      </div>

      {/* Running Process Monitor */}
      <div className="rounded-xl border border-[#252C3A] bg-[#151A24] p-5">
        <div className="mb-4 flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div>
            <h3 className="text-sm font-semibold text-[#F5F5F7]">Running Process Monitor</h3>
            <p className="text-xs text-[#969EAD]">
              {processData.permission_restricted_count > 0
                ? `${processData.permission_restricted_count} system-protected processes restricted by OS permissions.`
                : 'Inspect CPU and memory consumption across running processes.'}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#969EAD]" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search name or PID..."
                aria-label="Search processes"
                className="rounded-lg border border-[#252C3A] bg-[#10131B] py-1.5 pl-8 pr-3 text-xs text-[#F5F5F7] placeholder:text-[#969EAD] focus:border-[#8B7CFF] focus:outline-none"
              />
            </div>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              aria-label="Sort processes by"
              className="rounded-lg border border-[#252C3A] bg-[#10131B] px-2.5 py-1.5 text-xs text-[#F5F5F7] focus:border-[#8B7CFF] focus:outline-none"
            >
              <option value="cpu">Sort: CPU %</option>
              <option value="memory">Sort: Memory %</option>
              <option value="name">Sort: Name</option>
              <option value="pid">Sort: PID</option>
            </select>
          </div>
        </div>

        {!isConnected ? (
          <EmptyState
            icon={Monitor}
            title="Process monitor offline"
            description="Connect the local PC agent to inspect running processes."
            className="py-8"
          />
        ) : processData.processes.length === 0 ? (
          <EmptyState
            icon={Search}
            title="No matching processes"
            description="Try adjusting your process search filter."
            className="py-8"
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#252C3A] text-[11px] uppercase text-[#969EAD]">
                <tr>
                  <th className="py-2 pr-3">Process</th>
                  <th className="py-2 pr-3">PID</th>
                  <th className="py-2 pr-3">CPU %</th>
                  <th className="py-2 pr-3">Memory</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#252C3A]/60 text-[#F5F5F7]">
                {processData.processes.map((proc) => (
                  <tr key={proc.pid} className="hover:bg-[#10131B]/60">
                    <td className="py-2 pr-3 font-medium">
                      <span>{proc.name}</span>
                      {proc.high_resource && (
                        <span className="ml-2 rounded bg-rose-500/15 px-1.5 py-0.5 text-[10px] text-rose-300">
                          High
                        </span>
                      )}
                    </td>
                    <td className="py-2 pr-3 font-mono text-[#969EAD]">{proc.pid}</td>
                    <td className="py-2 pr-3 font-mono">{proc.cpu_percent}%</td>
                    <td className="py-2 pr-3 font-mono">
                      {proc.memory_percent}% ({proc.memory_mb} MB)
                    </td>
                    <td className="py-2 pr-3 capitalize text-[#969EAD]">{proc.status}</td>
                    <td className="py-2 text-right">
                      <button
                        type="button"
                        onClick={() => setPendingTerminate(proc)}
                        aria-label={`Terminate ${proc.name} PID ${proc.pid}`}
                        className="inline-flex items-center gap-1 rounded border border-[#252C3A] px-2 py-1 text-[11px] text-[#969EAD] transition hover:border-rose-500/40 hover:text-rose-400"
                      >
                        <XCircle className="h-3 w-3" />
                        End
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Hosted Backend Server Metrics */}
      <div className="space-y-3">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-[#969EAD]">
          Hosted API Server Status
        </h3>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <DashboardCard
            title="Backend API"
            value={backendStatus.online ? 'Online' : 'Offline'}
            subtitle="FastAPI service health"
            icon={Server}
            accent={backendStatus.online ? 'success' : 'warning'}
          />
          <DashboardCard
            title="Database"
            value={backendStatus.database}
            subtitle="Server persistence layer"
            icon={HardDrive}
            accent="secondary"
          />
          <DashboardCard
            title="Gemini Integration"
            value={backendStatus.geminiConfigured ? 'Configured' : 'Not Configured'}
            subtitle="Server-side LLM status"
            icon={Cpu}
            accent="primary"
          />
        </div>
      </div>

      <ConfirmationDialog
        isOpen={Boolean(pendingAction)}
        onClose={() => setPendingAction(null)}
        onConfirm={confirmActionExecution}
        variant="warning"
        title={pendingAction?.label || 'Confirm Local Action'}
        message={pendingAction?.description || ''}
        confirmLabel="Run Action"
        cancelLabel="Cancel"
      />

      <ConfirmationDialog
        isOpen={Boolean(pendingTerminate)}
        onClose={() => setPendingTerminate(null)}
        onConfirm={confirmProcessTerminate}
        variant="danger"
        title="Confirm Process Termination"
        message={
          pendingTerminate
            ? `Are you sure you want to terminate "${pendingTerminate.name}" (PID ${pendingTerminate.pid})? Unsaved work in that process may be lost.`
            : ''
        }
        confirmLabel="Terminate Process"
        cancelLabel="Cancel"
      />
    </div>
  )
}
