import { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { api } from './common/api'
import Login from './common/Login'
import Me from './common/Me'
import Shell from './common/Shell'
import Compare from './pages/Compare'
import CourseDetail from './pages/CourseDetail'
import Courses from './pages/Courses'
import Dashboard from './pages/Dashboard'
import Dropoff from './pages/Dropoff'
import Requests from './pages/Requests'
import Signup from './pages/Signup'

const PATHS = { dashboard: '/', courses: '/courses', compare: '/compare', requests: '/requests', dropoff: '/dropoff' }

export default function App() {
  const [user, setUser] = useState(undefined) // undefined = 확인 중
  useEffect(() => {
    api('/auth/me').then(setUser, () => setUser(null))
    const expired = () => setUser(null)
    window.addEventListener('auth:expired', expired)
    return () => window.removeEventListener('auth:expired', expired)
  }, [])
  if (user === undefined) return <p className="muted page">확인 중…</p>
  return (
    <BrowserRouter>
      {user ? (
        <Shell user={user} onLogout={() => setUser(null)} paths={PATHS}>
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/courses" element={<Courses />} />
            <Route path="/courses/:courseId" element={<CourseDetail />} />
            <Route path="/compare" element={<Compare />} />
            <Route path="/dropoff" element={<Dropoff />} />
            <Route path="/requests" element={<Requests />} />
            <Route path="/me" element={<Me user={user} onChange={setUser} />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Shell>
      ) : (
        <Routes>
          <Route path="/signup" element={<Signup />} />
          <Route path="*" element={<Login onLogin={setUser} signupLink />} />
        </Routes>
      )}
    </BrowserRouter>
  )
}
