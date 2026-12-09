import { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { api } from './common/api'
import Login from './common/Login'
import Me from './common/Me'
import Shell from './common/Shell'
import Actions from './pages/Actions'
import Members from './pages/Members'
import Memos from './pages/Memos'
import Permissions from './pages/Permissions'
import RawData from './pages/RawData'
import Results from './pages/Results'

const PATHS = { members: '/members', permissions: '/permissions', results: '/results', rawdata: '/rawdata', actions: '/actions', memos: '/memos' }

export default function App() {
  const [user, setUser] = useState(undefined)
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
            <Route path="/" element={<Navigate to="/results" replace />} />
            <Route path="/members" element={<Members />} />
            <Route path="/permissions" element={<Permissions user={user} />} />
            <Route path="/results" element={<Results />} />
            <Route path="/rawdata" element={<RawData />} />
            <Route path="/actions" element={<Actions />} />
            <Route path="/memos" element={<Memos />} />
            <Route path="/me" element={<Me user={user} onChange={setUser} />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Shell>
      ) : (
        <Routes>
          <Route path="*" element={<Login onLogin={setUser} />} />
        </Routes>
      )}
    </BrowserRouter>
  )
}
