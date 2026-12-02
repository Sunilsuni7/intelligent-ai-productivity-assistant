import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import App from '../App'
import { authService } from '../services/authService'
import { chatService } from '../services/chatService'
import { taskService } from '../services/taskService'
import { reminderService } from '../services/reminderService'
import { documentService } from '../services/documentService'
import { pcMonitorService } from '../services/pcMonitorService'
import { analyticsService } from '../services/analyticsService'
import { notificationService } from '../services/notificationService'

vi.mock('../services/authService', () => ({
  authService: {
    register: vi.fn().mockResolvedValue({
      access_token: 'mock-jwt-token',
      token_type: 'bearer',
      expires_in: 3600,
      user: {
        id: 1,
        email: 'alex@example.com',
        display_name: 'Alex Morgan',
        role: 'Productivity Owner',
        is_active: true,
      },
    }),
    login: vi.fn().mockResolvedValue({
      access_token: 'mock-jwt-token',
      token_type: 'bearer',
      expires_in: 3600,
      user: {
        id: 1,
        email: 'alex@example.com',
        display_name: 'Alex Morgan',
        role: 'Productivity Owner',
        is_active: true,
      },
    }),
    logout: vi.fn().mockResolvedValue({ success: true }),
    getMe: vi.fn().mockResolvedValue({
      id: 1,
      email: 'alex@example.com',
      display_name: 'Alex Morgan',
      role: 'Productivity Owner',
      is_active: true,
    }),
  },
}))

vi.mock('../services/chatService', () => ({
  chatService: {
    checkHealth: vi.fn().mockResolvedValue({
      status: 'ok',
      database: 'ok',
      database_dialect: 'sqlite',
      gemini_configured: true,
    }),
    getHistory: vi.fn().mockResolvedValue([]),
    clearHistory: vi.fn().mockResolvedValue({ success: true }),
    createSession: vi.fn().mockResolvedValue({ id: 'session-1', title: 'New Conversation' }),
    sendMessage: vi.fn().mockResolvedValue({
      success: true,
      message: 'Mocked assistant reply',
      tool: 'none',
      status: 'SUCCESS',
    }),
  },
}))

vi.mock('../services/taskService', () => ({
  taskService: {
    list: vi.fn().mockResolvedValue([]),
    create: vi.fn().mockResolvedValue({ id: 101, title: 'Test Vitest Task', priority: 'medium', status: 'pending' }),
    update: vi.fn().mockResolvedValue({}),
    remove: vi.fn().mockResolvedValue({ success: true }),
  },
}))

vi.mock('../services/reminderService', () => ({
  reminderService: {
    list: vi.fn().mockResolvedValue([]),
    create: vi.fn().mockResolvedValue({ id: 201, title: 'Team Sync', reminder_date: '2026-12-02', reminder_time: '09:00', status: 'pending' }),
    update: vi.fn().mockResolvedValue({}),
    remove: vi.fn().mockResolvedValue({ success: true }),
  },
}))

vi.mock('../services/documentService', () => ({
  documentService: {
    list: vi.fn().mockResolvedValue([]),
    upload: vi.fn().mockResolvedValue({
      id: 301,
      session_id: 'default',
      filename: 'notes.txt',
      file_type: 'txt',
      file_size: 256,
      indexed_at: '2026-12-02T12:00:00Z',
      status: 'INDEXED',
    }),
    summarize: vi.fn().mockResolvedValue({ document_id: 301, summary: '• Mocked document summary' }),
    extractKeyPoints: vi.fn().mockResolvedValue({ document_id: 301, key_points: '- Topic: Phase 7' }),
    ask: vi.fn().mockResolvedValue({
      document_id: 301,
      question: 'What is the topic?',
      answer: 'The topic is Phase 7.',
      references: ['Section 1 (Chunk 1)'],
    }),
    askMulti: vi.fn().mockResolvedValue({
      document_ids: [301],
      question: 'Compare',
      answer: 'Combined answer.',
      references: ['notes.txt — Section 1 (Chunk 1)'],
    }),
    remove: vi.fn().mockResolvedValue({ success: true, deleted_id: 301 }),
  },
}))

vi.mock('../services/pcMonitorService', () => ({
  pcMonitorService: {
    getStatus: vi.fn().mockResolvedValue({ state: 'disconnected', connected: false }),
    connect: vi.fn().mockResolvedValue({ state: 'connected', connected: true }),
    disconnect: vi.fn().mockResolvedValue({ state: 'disconnected', connected: false }),
    getMetrics: vi.fn().mockResolvedValue({
      agent: { state: 'connected', connected: true },
      metrics: {
        collected_at: '2026-12-02T14:00:00Z',
        os: { name: 'Windows', release: '11', architecture: 'AMD64' },
        cpu: { percent: 24.5, logical_cores: 8, physical_cores: 4 },
        memory: { percent: 52.0, used_gb: 8.3, available_gb: 7.7, total_gb: 16.0 },
        disk: { path: 'C:\\', percent: 60.0, used_gb: 300, free_gb: 200, total_gb: 500 },
        battery: { available: true, percent: 88.0, power_plugged: true, status: 'Charging / Plugged In' },
        uptime: { seconds: 3660, formatted: '1h 1m' },
        network: { connected: true, active_interfaces: ['Wi-Fi'], bytes_sent_mb: 12.5, bytes_recv_mb: 44.2 },
        warnings: [],
      },
      history: [
        { id: 1, cpu_percent: 24.5, ram_percent: 52.0, recorded_at: '2026-12-02T14:00:00Z' },
      ],
    }),
    getProcesses: vi.fn().mockResolvedValue({
      total_inspected: 1,
      permission_restricted_count: 2,
      processes: [
        {
          pid: 4567,
          name: 'code.exe',
          cpu_percent: 31.2,
          memory_percent: 12.4,
          memory_mb: 640.0,
          status: 'running',
          high_resource: true,
        },
      ],
    }),
    executeAction: vi.fn().mockResolvedValue({ success: true, message: "Launched approved application 'notepad'." }),
    terminateProcess: vi.fn().mockResolvedValue({ success: true, message: "Sent termination signal to 'code.exe' (PID 4567)." }),
  },
}))

vi.mock('../services/memoryService', () => ({
  memoryService: {
    list: vi.fn().mockResolvedValue([]),
    create: vi.fn().mockResolvedValue({ id: 1, content: 'test' }),
    remove: vi.fn().mockResolvedValue({ success: true }),
  },
}))

vi.mock('../services/activityService', () => ({
  activityService: {
    list: vi.fn().mockResolvedValue([]),
  },
}))

vi.mock('../services/analyticsService', () => ({
  analyticsService: {
    getOverview: vi.fn().mockResolvedValue({
      total_tasks: 0,
      completed_tasks: 0,
      pending_tasks: 0,
      upcoming_reminders: 0,
      productivity_score: 0,
    }),
    getProductivity: vi.fn().mockResolvedValue({
      series: [{ day: 'Mon', productivity: 0, completed: 0, aiQueries: 0 }],
    }),
    getDashboard: vi.fn().mockResolvedValue({
      range: '7d',
      start_date: '2026-11-26',
      end_date: '2026-12-02',
      last_updated: '2026-12-02T14:25:00Z',
      productivity: {
        total_tasks: 4,
        completed_tasks: 3,
        pending_tasks: 1,
        in_progress_tasks: 0,
        overdue_tasks: 1,
        completion_rate: 75.0,
        priority_distribution: [
          { name: 'urgent', count: 1 },
          { name: 'high', count: 2 },
          { name: 'medium', count: 1 },
          { name: 'low', count: 0 },
        ],
        daily_trend: [{ date: '2026-12-02', day: 'Wed', completed: 3, created: 4, productivity: 75 }],
        reminders: { total: 2, completed: 1, upcoming: 1, overdue: 0, dismissed: 0, completion_rate: 50.0 },
      },
      ai_usage: {
        total_interactions: 5,
        total_tool_invocations: 6,
        successful_executions: 5,
        failed_executions: 1,
        confirmation_required_actions: 0,
        top_tools: [{ tool: 'create_task', count: 4, success: 4, failed: 0 }],
      },
      documents: {
        total_documents: 2,
        processed_documents: 2,
        summarized_documents: 1,
        key_points_extracted: 1,
        qa_activity: 2,
        by_file_type: [{ file_type: 'PDF', count: 2 }],
      },
      pc_performance: {
        monitoring_available: true,
        agent_connected: false,
        snapshot_count: 3,
        averages: { cpu_percent: 28.5, ram_percent: 54.0 },
        peaks: { cpu_percent: 45.0, ram_percent: 62.0 },
        history: [{ recorded_at: '2026-12-02T14:20:00Z', label: '14:20:00', cpu_percent: 28.5, ram_percent: 54.0 }],
      },
    }),
  },
}))

vi.mock('../services/preferenceService', () => ({
  preferenceService: {
    get: vi.fn().mockResolvedValue({
      session_id: 'user-1',
      display_name: 'Alex Morgan',
      email: 'alex@example.com',
      role: 'Productivity Owner',
      compact_mode: false,
      animations_enabled: true,
      voice_input_enabled: true,
      voice_output_enabled: false,
      speech_rate: 1.0,
      confirm_sensitive_actions: true,
      reminder_notifications: true,
      activity_alerts: true,
    }),
    update: vi.fn().mockResolvedValue({}),
  },
}))

vi.mock('../services/notificationService', () => ({
  notificationService: {
    list: vi.fn().mockResolvedValue({
      unread_count: 1,
      notifications: [
        {
          id: 1,
          source_type: 'task',
          source_id: 1,
          title: 'Overdue Task: Sample',
          message: 'Was due yesterday.',
          is_read: false,
          is_dismissed: false,
        },
      ],
    }),
    markRead: vi.fn().mockResolvedValue({ success: true }),
    markAllRead: vi.fn().mockResolvedValue({ success: true }),
    dismiss: vi.fn().mockResolvedValue({ success: true }),
    getDueReminders: vi.fn().mockResolvedValue({ checked_at: '2026-12-02T21:35:00+05:30', due_reminders: [] }),
    markDesktopDelivered: vi.fn().mockResolvedValue({ success: true, desktop_delivered: true }),
  },
}))

vi.mock('../services/calendarService', () => ({
  calendarService: {
    getItems: vi.fn().mockResolvedValue({ items: [] }),
  },
}))

describe('AssistantOS Frontend & Auth', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    sessionStorage.clear()
    window.history.pushState({}, '', '/')
  })

  it('redirects unauthenticated users to /login and signs in', async () => {
    const user = userEvent.setup()
    render(<App />)

    expect(await screen.findByRole('heading', { name: /Sign in to AssistantOS/i })).toBeInTheDocument()

    await user.type(screen.getByPlaceholderText('you@example.com'), 'alex@example.com')
    await user.type(screen.getByPlaceholderText('Enter your password'), 'StrongPass1!')
    await user.click(screen.getByRole('button', { name: /Sign In/i }))

    expect(await screen.findByText(/Welcome back/i)).toBeInTheDocument()
    expect(authService.login).toHaveBeenCalledWith({
      email: 'alex@example.com',
      password: 'StrongPass1!',
    })
  })

  it('navigates across all 10 protected pages and logs out', async () => {
    sessionStorage.setItem('assistant_auth_token', 'mock-jwt-token')
    const user = userEvent.setup()
    render(<App />)

    expect(await screen.findByText(/Welcome back/i)).toBeInTheDocument()

    const navChecks = [
      { link: 'AI Assistant', heading: 'General Workspace' },
      { link: 'Tasks', heading: 'Tasks Management' },
      { link: 'Reminders', heading: 'Calendar & Reminders' },
      { link: 'Documents', heading: 'Document Intelligence' },
      { link: 'Personal Memory', heading: 'Personal Memory' },
      { link: 'PC Monitoring', heading: 'PC Monitoring' },
      { link: 'Analytics', heading: 'Productivity Analytics' },
      { link: 'Activity History', heading: 'Activity History' },
      { link: 'Settings', heading: 'Profile & Settings' },
    ]

    for (const item of navChecks) {
      await user.click(screen.getByRole('link', { name: item.link }))
      expect(await screen.findByRole('heading', { name: item.heading, level: 2 })).toBeInTheDocument()
    }

    await user.click(screen.getByRole('button', { name: /Sign out/i }))
    expect(await screen.findByRole('heading', { name: /Sign in to AssistantOS/i })).toBeInTheDocument()
  })

  it('validates and creates a task via taskService when authenticated', async () => {
    sessionStorage.setItem('assistant_auth_token', 'mock-jwt-token')
    const user = userEvent.setup()
    taskService.list
      .mockResolvedValueOnce([])
      .mockResolvedValueOnce([
        { id: 101, title: 'Test Vitest Task', priority: 'medium', status: 'pending', category: 'General' },
      ])

    render(<App />)
    await screen.findByText(/Welcome back/i)

    await user.click(screen.getByRole('link', { name: 'Tasks' }))
    await user.click(screen.getByRole('button', { name: /Add Task/i }))

    const dialog = screen.getByRole('dialog', { name: /Create New Task/i })
    await user.click(within(dialog).getByRole('button', { name: /Create Task/i }))
    expect(screen.getByText(/Task title is required/i)).toBeInTheDocument()

    await user.type(screen.getByPlaceholderText(/Finalize quarterly roadmap/i), 'Test Vitest Task')
    await user.click(within(dialog).getByRole('button', { name: /Create Task/i }))

    await waitFor(() => {
      expect(taskService.create).toHaveBeenCalledWith(
        expect.objectContaining({ title: 'Test Vitest Task', priority: 'medium' })
      )
    })
    expect(await screen.findByText('Test Vitest Task')).toBeInTheDocument()
  })

  it('validates and creates a reminder via reminderService when authenticated', async () => {
    sessionStorage.setItem('assistant_auth_token', 'mock-jwt-token')
    const user = userEvent.setup()
    reminderService.list
      .mockResolvedValueOnce([])
      .mockResolvedValueOnce([
        { id: 201, title: 'Team Sync', reminder_date: '2026-12-02', reminder_time: '09:00', status: 'pending' },
      ])

    render(<App />)
    await screen.findByText(/Welcome back/i)

    await user.click(screen.getByRole('link', { name: 'Reminders' }))
    await user.click(screen.getByRole('button', { name: /^Add$/i }))
    expect(screen.getByText(/Title, date, and time are all required/i)).toBeInTheDocument()

    await user.type(screen.getByPlaceholderText(/Reminder title/i), 'Team Sync')
    await user.click(screen.getByRole('button', { name: /^Add$/i }))

    await waitFor(() => {
      expect(reminderService.create).toHaveBeenCalledWith(
        expect.objectContaining({ title: 'Team Sync' })
      )
    })
    expect(await screen.findByText('Team Sync')).toBeInTheDocument()
  })

  it('sends a message in AI Assistant via chatService when authenticated', async () => {
    sessionStorage.setItem('assistant_auth_token', 'mock-jwt-token')
    const user = userEvent.setup()
    render(<App />)
    await screen.findByText(/Welcome back/i)

    await user.click(screen.getByRole('link', { name: 'AI Assistant' }))
    const input = screen.getByLabelText('Chat message input')
    await user.type(input, 'Hello assistant')
    await user.click(screen.getByRole('button', { name: 'Send message' }))

    expect(await screen.findByText('Mocked assistant reply')).toBeInTheDocument()
    expect(chatService.sendMessage).toHaveBeenCalledWith(
      expect.objectContaining({ message: 'Hello assistant', source: 'text' })
    )
  })

  it('retries a failed chat request without duplicating user messages', async () => {
    sessionStorage.setItem('assistant_auth_token', 'mock-jwt-token')
    const user = userEvent.setup()

    chatService.sendMessage
      .mockRejectedValueOnce({ status: 503, message: 'Temporary upstream failure' })
      .mockResolvedValueOnce({
        success: true,
        message: 'Recovered assistant reply',
        tool: 'none',
        status: 'SUCCESS',
      })

    render(<App />)
    await screen.findByText(/Welcome back/i)

    await user.click(screen.getByRole('link', { name: 'AI Assistant' }))
    const input = screen.getByLabelText('Chat message input')
    await user.type(input, 'Retry test prompt')
    await user.click(screen.getByRole('button', { name: 'Send message' }))

    expect(await screen.findByText('Temporary upstream failure')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /^Retry$/i }))

    expect(await screen.findByText('Recovered assistant reply')).toBeInTheDocument()
    expect(screen.queryByText('Temporary upstream failure')).not.toBeInTheDocument()
    expect(screen.getAllByText('Retry test prompt', { selector: 'p' })).toHaveLength(1)
    expect(chatService.sendMessage).toHaveBeenCalledTimes(2)
  })

  it('displays navbar notifications and toggles calendar month/week views', async () => {
    sessionStorage.setItem('assistant_auth_token', 'mock-jwt-token')
    const user = userEvent.setup()
    render(<App />)

    expect(await screen.findByTestId('notification-badge')).toHaveTextContent('1')
    await user.click(screen.getByRole('button', { name: 'Notifications' }))
    expect(await screen.findByText('Overdue Task: Sample')).toBeInTheDocument()

    await user.click(screen.getByRole('link', { name: 'Reminders' }))
    await user.click(screen.getByRole('button', { name: 'Week' }))
    expect(await screen.findByText(/Week of/i)).toBeInTheDocument()
  })

  it('uploads, summarizes, extracts key points, asks Q&A, and confirms document deletion', async () => {
    sessionStorage.setItem('assistant_auth_token', 'mock-jwt-token')
    const user = userEvent.setup()
    render(<App />)

    await screen.findByText(/Welcome back/i)
    await user.click(screen.getByRole('link', { name: 'Documents' }))
    const fileInput = document.querySelector('input[type="file"]')
    const validFile = new File(['Phase 7 notes'], 'notes.txt', { type: 'text/plain' })
    await user.upload(fileInput, validFile)

    expect(await screen.findByText('notes.txt')).toBeInTheDocument()
    expect(await screen.findByText(/"notes\.txt" uploaded and indexed successfully\./i)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Summarize/i }))
    expect(await screen.findByText('• Mocked document summary')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Key Points/i }))
    expect(await screen.findByText('- Topic: Phase 7')).toBeInTheDocument()

    const qInput = screen.getByPlaceholderText(/Ask a question about notes\.txt/i)
    await user.type(qInput, 'What is the topic?')
    await user.click(screen.getByRole('button', { name: /^Ask$/i }))
    expect(await screen.findByText(/The topic is Phase 7\./i)).toBeInTheDocument()
    expect(await screen.findByText(/Sources: Section 1 \(Chunk 1\)/i)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Delete notes.txt' }))
    expect(await screen.findByText(/Are you sure you want to permanently delete/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Delete Document' }))
    await waitFor(() => {
      expect(documentService.remove).toHaveBeenCalledWith(301)
    })
  })

  it('handles voice recognition, error state, duplicate prevention, and TTS controls', async () => {
    sessionStorage.setItem('assistant_auth_token', 'mock-jwt-token')
    const user = userEvent.setup()

    const mockSpeak = vi.fn()
    const mockCancel = vi.fn()
    window.speechSynthesis = { speak: mockSpeak, cancel: mockCancel }
    window.SpeechSynthesisUtterance = function Utterance(text) {
      this.text = text
      this.rate = 1
    }

    let recognitionInstance = null
    window.SpeechRecognition = class MockRecognition {
      constructor() {
        recognitionInstance = this
      }
      start() {}
      stop() {}
    }

    chatService.sendMessage.mockClear()
    chatService.sendMessage.mockResolvedValue({
      success: true,
      message: 'Voice reply received',
      tool: 'none',
      status: 'SUCCESS',
    })

    render(<App />)
    await screen.findByText(/Welcome back/i)
    await user.click(screen.getByRole('link', { name: 'AI Assistant' }))

    // Start voice recognition -> simulate duplicate final results -> only 1 submit
    await user.click(screen.getByRole('button', { name: 'Start voice input' }))
    expect(await screen.findByTestId('voice-preview')).toBeInTheDocument()

    recognitionInstance.onresult({
      results: [[{ transcript: 'Show my tasks' }]],
    })
    // Set isFinal = true and trigger twice rapidly
    const finalEvent = { results: [Object.assign([{ transcript: 'Show my tasks' }], { isFinal: true })] }
    recognitionInstance.onresult(finalEvent)
    recognitionInstance.onresult(finalEvent)

    expect(await screen.findByText('Voice reply received')).toBeInTheDocument()
    expect(chatService.sendMessage).toHaveBeenCalledTimes(1)

    // Test TTS Play & Stop buttons
    const playBtn = screen.getAllByRole('button', { name: 'Play response' }).slice(-1)[0]
    await user.click(playBtn)
    expect(mockSpeak).toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Stop speech' }))
    expect(mockCancel).toHaveBeenCalled()

    // Test microphone permission denied error
    await user.click(screen.getByRole('button', { name: 'Start voice input' }))
    recognitionInstance.onerror({ error: 'not-allowed' })
    expect(await screen.findByText(/Microphone permission denied/i)).toBeInTheDocument()
  })

  it('renders PC Monitoring disconnected state, connects agent, displays live metrics, and confirms actions', async () => {
    sessionStorage.setItem('assistant_auth_token', 'mock-jwt-token')
    const user = userEvent.setup()
    render(<App />)

    await screen.findByText(/Welcome back/i)
    await user.click(screen.getByRole('link', { name: 'PC Monitoring' }))

    // Disconnected by default: no fake live metrics
    expect(await screen.findByTestId('agent-status-badge')).toHaveTextContent(/Disconnected/i)
    expect(screen.getAllByText('Unavailable').length).toBeGreaterThanOrEqual(4)

    // Connect Agent
    await user.click(screen.getByRole('button', { name: /Connect Agent/i }))
    expect(await screen.findByTestId('agent-status-badge')).toHaveTextContent(/Connected/i)
    expect(await screen.findByText('24.5%')).toBeInTheDocument()
    expect(await screen.findByText('52%')).toBeInTheDocument()
    expect(await screen.findByText('code.exe')).toBeInTheDocument()

    // Confirm allowlisted action
    await user.click(screen.getByRole('button', { name: /Open Notepad/i }))
    expect(await screen.findByText(/Launch Notepad/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /Run Action/i }))
    await waitFor(() => {
      expect(pcMonitorService.executeAction).toHaveBeenCalledWith({
        action: 'open_app',
        params: { app_name: 'notepad' },
        confirm: true,
      })
    })

    // Confirm process termination
    await user.click(screen.getByRole('button', { name: 'Terminate code.exe PID 4567' }))
    expect(await screen.findByText(/Confirm Process Termination/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Terminate Process' }))
    await waitFor(() => {
      expect(pcMonitorService.terminateProcess).toHaveBeenCalledWith({
        pid: 4567,
        processName: 'code.exe',
        confirm: true,
      })
    })

    // Disconnect
    await user.click(screen.getByRole('button', { name: /Disconnect/i }))
    expect(await screen.findByTestId('agent-status-badge')).toHaveTextContent(/Disconnected/i)
  })

  it('renders Analytics dashboard with date filters, real metrics, refresh, and error/empty handling', async () => {
    sessionStorage.setItem('assistant_auth_token', 'mock-jwt-token')
    const user = userEvent.setup()
    render(<App />)

    await screen.findByText(/Welcome back/i)
    await user.click(screen.getByRole('link', { name: 'Analytics' }))

    expect(await screen.findByText('75%')).toBeInTheDocument()
    expect(await screen.findByText('28.5% / 54%')).toBeInTheDocument()

    // Switch date filter to Today
    await user.click(screen.getByRole('button', { name: 'Today' }))
    await waitFor(() => {
      expect(analyticsService.getDashboard).toHaveBeenCalledWith(
        expect.objectContaining({ range: 'today' })
      )
    })

    // Manual refresh
    await user.click(screen.getByRole('button', { name: /Refresh/i }))
    await waitFor(() => {
      expect(analyticsService.getDashboard).toHaveBeenCalledTimes(3)
    })

    // Error state
    analyticsService.getDashboard.mockRejectedValueOnce(new Error('Analytics timeout'))
    await user.click(screen.getByRole('button', { name: 'Last 30 days' }))
    expect(await screen.findByText('Analytics timeout')).toBeInTheDocument()
  })

  it('manages desktop notification permissions in Settings and delivers due reminders without duplicates', async () => {
    sessionStorage.setItem('assistant_auth_token', 'mock-jwt-token')
    localStorage.clear()
    const user = userEvent.setup()

    const notifSpy = vi.fn()
    class MockNotification {
      static permission = 'default'
      static requestPermission = vi.fn().mockImplementation(async () => {
        MockNotification.permission = 'granted'
        return 'granted'
      })
      constructor(title, options) {
        notifSpy(title, options)
        this.onclick = null
        this.close = vi.fn()
      }
    }
    window.Notification = MockNotification

    notificationService.getDueReminders.mockResolvedValue({
      checked_at: '2026-12-02T21:35:00+05:30',
      due_reminders: [
        {
          id: 77,
          notification_id: 501,
          title: 'Food',
          reminder_date: '2026-12-02',
          reminder_time: '20:31',
          occurrence_key: 'reminder_due:77:2026-12-02:20:31',
          message: 'Scheduled for 2026-12-02 at 20:31.',
        },
      ],
    })

    render(<App />)
    await screen.findByText(/Welcome back/i)
    await user.click(screen.getByRole('link', { name: 'Settings' }))

    expect(await screen.findByTestId('desktop-notif-status')).toHaveTextContent('Not Enabled')
    await user.click(screen.getByRole('button', { name: 'Enable Notifications' }))
    expect(await screen.findByTestId('desktop-notif-status')).toHaveTextContent('Enabled')

    // Test Notification button
    await user.click(screen.getByRole('button', { name: 'Test Notification' }))
    expect(notifSpy).toHaveBeenCalledWith(
      'AssistantOS — Test Notification',
      expect.objectContaining({ body: expect.stringContaining('active') })
    )

    // Focus triggers centralized due-reminder check -> fires once and marks delivered
    window.dispatchEvent(new Event('focus'))
    await waitFor(() => {
      expect(notificationService.markDesktopDelivered).toHaveBeenCalledWith(501)
    })
    expect(notifSpy).toHaveBeenCalledWith(
      'AssistantOS — Food',
      expect.objectContaining({ tag: 'reminder_due:77:2026-12-02:20:31' })
    )

    // Second focus must NOT duplicate the same occurrence
    const callsBefore = notifSpy.mock.calls.length
    window.dispatchEvent(new Event('focus'))
    await new Promise((r) => setTimeout(r, 50))
    expect(notifSpy.mock.calls.length).toBe(callsBefore)
  })
})
