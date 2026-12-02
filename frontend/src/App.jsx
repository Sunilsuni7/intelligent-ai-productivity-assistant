import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import { AppProvider } from './context/AppContext'
import ProtectedRoute from './components/ProtectedRoute'
import DesktopNotificationBridge from './components/DesktopNotificationBridge'
import MainLayout from './layouts/MainLayout'
import Login from './pages/Login'
import Register from './pages/Register'
import ForgotPassword from './pages/ForgotPassword'
import Dashboard from './pages/Dashboard'
import AIAssistant from './pages/AIAssistant'
import Tasks from './pages/Tasks'
import Reminders from './pages/Reminders'
import Documents from './pages/Documents'
import Memory from './pages/Memory'
import PCMonitoring from './pages/PCMonitoring'
import Analytics from './pages/Analytics'
import ActivityHistory from './pages/ActivityHistory'
import Settings from './pages/Settings'

export default function App() {
  return (
    <AuthProvider>
      <AppProvider>
        <BrowserRouter>
          <DesktopNotificationBridge />
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route path="/forgot-password" element={<ForgotPassword />} />

            <Route
              element={
                <ProtectedRoute>
                  <MainLayout />
                </ProtectedRoute>
              }
            >
              <Route path="/" element={<Dashboard />} />
              <Route path="/assistant" element={<AIAssistant />} />
              <Route path="/tasks" element={<Tasks />} />
              <Route path="/reminders" element={<Reminders />} />
              <Route path="/documents" element={<Documents />} />
              <Route path="/memory" element={<Memory />} />
              <Route path="/monitoring" element={<PCMonitoring />} />
              <Route path="/analytics" element={<Analytics />} />
              <Route path="/activity" element={<ActivityHistory />} />
              <Route path="/settings" element={<Settings />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AppProvider>
    </AuthProvider>
  )
}
