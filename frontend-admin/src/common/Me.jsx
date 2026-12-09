import { useState } from 'react'
import { api } from './api'
import { FieldError } from './ui'

export default function Me({ user, onChange }) {
  const [profile, setProfile] = useState({ display_name: user.display_name, email: user.email, phone: user.phone || '' })
  const [pw, setPw] = useState({ current_password: '', new_password: '', password_confirm: '' })
  const [msg, setMsg] = useState({})

  async function saveProfile(e) {
    e.preventDefault()
    try {
      onChange(await api('/me/update', profile))
      setMsg({ profile: '저장했습니다.' })
    } catch (err) {
      setMsg({ profileErr: err })
    }
  }
  async function savePw(e) {
    e.preventDefault()
    try {
      await api('/me/password', pw)
      setPw({ current_password: '', new_password: '', password_confirm: '' })
      setMsg({ pw: '비밀번호를 바꿨습니다.' })
    } catch (err) {
      setMsg({ pwErr: err })
    }
  }
  return (
    <div className="grid2">
      <form className="card" onSubmit={saveProfile}>
        <h2>내 정보</h2>
        <dl className="info">
          <dt>아이디</dt><dd>{user.login_id}</dd>
          <dt>역할</dt><dd>{user.role}</dd>
          <dt>상태</dt><dd>{user.is_active ? '활성' : '비활성'}</dd>
          <dt>가입일</dt><dd>{user.created_at}</dd>
          <dt>등록 경로</dt><dd>{user.signup_source}</dd>
        </dl>
        <label>표시 이름<input value={profile.display_name} onChange={(e) => setProfile({ ...profile, display_name: e.target.value })} /></label>
        <label>이메일<input type="email" value={profile.email} onChange={(e) => setProfile({ ...profile, email: e.target.value })} /></label>
        <label>휴대전화(선택)<input value={profile.phone} onChange={(e) => setProfile({ ...profile, phone: e.target.value })} /></label>
        <FieldError error={msg.profileErr} />
        {msg.profile && <p className="ok">{msg.profile}</p>}
        <button className="primary">저장</button>
      </form>
      <form className="card" onSubmit={savePw}>
        <h2>비밀번호 변경</h2>
        <label>현재 비밀번호<input type="password" autoComplete="current-password" value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} /></label>
        <label>새 비밀번호(12~128자)<input type="password" autoComplete="new-password" value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} /></label>
        <label>새 비밀번호 확인<input type="password" autoComplete="new-password" value={pw.password_confirm} onChange={(e) => setPw({ ...pw, password_confirm: e.target.value })} /></label>
        <FieldError error={msg.pwErr} />
        {msg.pw && <p className="ok">{msg.pw}</p>}
        <button className="primary">변경</button>
      </form>
    </div>
  )
}
