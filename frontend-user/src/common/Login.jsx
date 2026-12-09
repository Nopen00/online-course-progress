import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from './api'
import { FieldError, Logo } from './ui'

// 사용자·관리자 프런트 공통 로그인 화면 (같은 모양, R05)
export default function Login({ onLogin, signupLink }) {
  const [form, setForm] = useState({ login_id: '', password: '' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      onLogin(await api('/auth/login', form))
    } catch (err) {
      setError(err)
      if (err.code === 'WRONG_SIDE') alert(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-page">
      <form className="card auth-card" onSubmit={submit}>
        <h1><Logo /></h1>
        <label>
          아이디
          <input autoComplete="username" value={form.login_id} onChange={(e) => setForm({ ...form, login_id: e.target.value })} required />
        </label>
        <label>
          비밀번호
          <input type="password" autoComplete="current-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required />
        </label>
        <FieldError error={error} />
        <button className="primary" disabled={busy}>로그인</button>
        {signupLink && <p className="muted">계정이 없나요? <Link to="/signup">회원가입</Link></p>}
      </form>
    </main>
  )
}
