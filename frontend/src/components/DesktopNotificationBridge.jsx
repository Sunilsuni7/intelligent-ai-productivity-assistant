import { useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { useApp } from '../context/AppContext'
import {
  checkAndDeliverDueReminders,
  getDesktopPermissionState,
} from '../services/desktopNotificationManager'

const POLL_INTERVAL_MS = 15000

export default function DesktopNotificationBridge() {
  const { isAuthenticated } = useAuth()
  const { preferences, refreshNotifications } = useApp()
  const navigate = useNavigate()
  const inFlightRef = useRef(false)

  useEffect(() => {
    if (!isAuthenticated || !preferences.reminderNotifications) {
      return undefined
    }

    const runCheck = async () => {
      if (inFlightRef.current) return
      if (getDesktopPermissionState() !== 'granted') return
      inFlightRef.current = true
      try {
        await checkAndDeliverDueReminders({
          onNavigateToReminder: (item) => {
            navigate(`/reminders?highlight=${item.id}`)
          },
          onDelivered: () => {
            refreshNotifications()
          },
        })
      } catch {
        // Ignore transient polling failures
      } finally {
        inFlightRef.current = false
      }
    }

    runCheck()
    const timer = setInterval(runCheck, POLL_INTERVAL_MS)

    const handleWake = () => {
      runCheck()
    }
    document.addEventListener('visibilitychange', handleWake)
    window.addEventListener('focus', handleWake)

    return () => {
      clearInterval(timer)
      document.removeEventListener('visibilitychange', handleWake)
      window.removeEventListener('focus', handleWake)
    }
  }, [isAuthenticated, preferences.reminderNotifications, navigate, refreshNotifications])

  return null
}
