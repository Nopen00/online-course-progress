import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../common/api'
import { FieldError, Logo } from '../common/ui'

const FIELDS = [
  ['login_id', '아이디 (영문 소문자·숫자·_ 4~20자)', 'text', 'username'],
  ['display_name', '표시 이름(2~50자)', 'text', 'name'],
  ['email', '이메일', 'email', 'email'],
  ['phone', '휴대전화 (선택, 숫자 10~11자리)', 'tel', 'tel'],
  ['password', '비밀번호 (12~128자)', 'password', 'new-password'],
  ['password_confirm', '비밀번호 확인', 'password', 'new-password'],
]

export default function Signup() {
  const [form, setForm] = useState(Object.fromEntries(FIELDS.map(([k]) => [k, ''])))
  const [error, setError] = useState(null)
  const nav = useNavigate()
  async function submit(e) {
    e.preventDefault()
    setError(null)
    try {
      await api('/auth/signup', { ...form, phone: form.phone || null })
      alert('가입되었습니다. 로그인해 주세요.')
      nav('/login')
    } catch (err) {
      setError(err)
    }
  }
  return (
    <main className="auth-page">
      <form className="card auth-card" onSubmit={submit}>
        <h1><Logo /></h1>
        <h2>회원가입</h2>
        {FIELDS.map(([k, label, type, ac]) => (
          <label key={k}>
            {label}
            <input type={type} autoComplete={ac} value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} required={k !== 'phone'} aria-invalid={error?.field === k} />
            <FieldError error={error} field={k} />
          </label>
        ))}
        {error && !FIELDS.some(([k]) => k === error.field) && <FieldError error={error} />}
        <button className="primary">가입</button>
        <p className="muted"><Link to="/login">로그인으로</Link></p>
      </form>
    </main>
  )
}
