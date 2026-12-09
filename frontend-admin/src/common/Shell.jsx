import { useEffect, useState } from 'react'
import { NavLink } from 'react-router-dom'
import { api } from './api'
import { Logo } from './ui'

// 공통 헤더: 로고 + 서비스명 + 권한 있는 메뉴 + 사용자 + 로그아웃
export default function Shell({ user, onLogout, paths, children }) {
  const [menus, setMenus] = useState([])
  useEffect(() => {
    api('/menus/mine').then(setMenus, () => setMenus([]))
  }, [user.role])
  async function logout() {
    await api('/auth/logout').catch(() => {})
    onLogout()
  }
  return (
    <>
      <header className="top">
        <Logo />
        <nav aria-label="메뉴">
          {menus.filter((m) => paths[m.code]).map((m) => (
            <NavLink key={m.code} to={paths[m.code]} end={paths[m.code] === '/'}>{m.name}</NavLink>
          ))}
          <NavLink to="/me">내 정보</NavLink>
        </nav>
        <span className="who">
          {user.display_name} <button onClick={logout}>로그아웃</button>
        </span>
      </header>
      <main className="page">{children}</main>
      <footer className="foot">표시된 수치는 교육용 <b>가상 데이터</b>입니다.</footer>
    </>
  )
}
