import { notificationService } from './notificationService'

const STORAGE_PREFIX = 'assistantos_desktop_notified:'
const CHANNEL_NAME = 'assistantos_desktop_notifications'
const deliveredMemorySet = new Set()

let broadcastChannel = null
if (typeof window !== 'undefined' && 'BroadcastChannel' in window) {
  try {
    broadcastChannel = new BroadcastChannel(CHANNEL_NAME)
    broadcastChannel.onmessage = (event) => {
      if (event?.data?.occurrenceKey) {
        deliveredMemorySet.add(event.data.occurrenceKey)
      }
    }
  } catch {
    broadcastChannel = null
  }
}

export function isDesktopNotificationSupported() {
  return typeof window !== 'undefined' && 'Notification' in window
}

export function getDesktopPermissionState() {
  if (!isDesktopNotificationSupported()) return 'unsupported'
  return window.Notification.permission || 'default'
}

export async function requestDesktopPermission() {
  if (!isDesktopNotificationSupported()) return 'unsupported'
  if (window.Notification.permission === 'granted') return 'granted'
  if (window.Notification.permission === 'denied') return 'denied'
  try {
    return await window.Notification.requestPermission()
  } catch {
    return getDesktopPermissionState()
  }
}

export function sendTestDesktopNotification() {
  if (!isDesktopNotificationSupported()) {
    return { ok: false, reason: 'Desktop notifications are not supported in this browser.' }
  }
  if (window.Notification.permission !== 'granted') {
    return { ok: false, reason: 'Desktop notification permission is not granted.' }
  }
  const notif = new window.Notification('AssistantOS — Test Notification', {
    body: 'Windows desktop notifications are active for your scheduled reminders.',
    tag: `assistantos-test-${Date.now()}`,
  })
  notif.onclick = () => {
    try {
      window.focus()
      notif.close()
    } catch {
      // Ignore focus errors
    }
  }
  return { ok: true }
}

function claimOccurrenceLock(occurrenceKey) {
  if (!occurrenceKey || deliveredMemorySet.has(occurrenceKey)) {
    return false
  }
  try {
    const storageKey = `${STORAGE_PREFIX}${occurrenceKey}`
    if (localStorage.getItem(storageKey)) {
      deliveredMemorySet.add(occurrenceKey)
      return false
    }
    localStorage.setItem(storageKey, String(Date.now()))
  } catch {
    // Fallback to in-memory + backend DB persistence if localStorage is restricted
  }
  deliveredMemorySet.add(occurrenceKey)
  try {
    broadcastChannel?.postMessage({ occurrenceKey })
  } catch {
    // Ignore broadcast errors
  }
  return true
}

export async function checkAndDeliverDueReminders({
  onNavigateToReminder,
  onDelivered,
} = {}) {
  if (!isDesktopNotificationSupported() || window.Notification.permission !== 'granted') {
    return { checked: false, deliveredCount: 0 }
  }

  const res = await notificationService.getDueReminders()
  const dueList = Array.isArray(res?.due_reminders) ? res.due_reminders : []
  let deliveredCount = 0

  for (const item of dueList) {
    const key = item.occurrence_key || `reminder_due:${item.id}:${item.reminder_date}:${item.reminder_time}`
    if (!claimOccurrenceLock(key)) {
      continue
    }

    try {
      await notificationService.markDesktopDelivered(item.notification_id)
    } catch {
      // Still show once per claimed lock; backend will catch up on next sync
    }

    try {
      const notif = new window.Notification(`AssistantOS — ${item.title}`, {
        body: item.message || `Scheduled for ${item.reminder_date} at ${item.reminder_time}.`,
        tag: key,
      })
      notif.onclick = () => {
        try {
          window.focus()
          notif.close()
        } catch {
          // Ignore focus errors
        }
        if (onNavigateToReminder) {
          onNavigateToReminder(item)
        }
      }
      deliveredCount += 1
    } catch {
      // Ignore browser Notification constructor errors
    }
  }

  if (deliveredCount > 0 && onDelivered) {
    onDelivered(deliveredCount)
  }
  return { checked: true, deliveredCount, checkedAt: res?.checked_at }
}
