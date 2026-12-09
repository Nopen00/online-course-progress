import { useState } from 'react'
import { api } from '../common/api'
import { FieldError, Pager, Status, useLoad } from '../common/ui'
import { ROLES } from './Members'

const ACTIONS = { view: '조회', create: '등록', update: '수정', download: '다운로드', apply: '파일 반영' }
const PERM_ROLES = ['MIDDLE', 'GENERAL'] // 사용자 화면은 권한 관리 대상 아님(T02)
const SUB_ROLE_LABEL = { GENERAL: '일반 관리자', USER: '사용자 회원 계정' }

export default function Permissions({ user }) {
  const menus = useLoad(() => api('/menus/list'), [])
  const perms = useLoad(() => api('/permissions/list'), [])
  const dels = useLoad(() => api('/delegations/list'), [])
  const admins = useLoad(() => api('/admins'), [])
  const [hp, setHp] = useState(1)
  const hist = useLoad(() => api('/permissions/history', { page: hp, size: 10 }), [hp, perms.data, dels.data, menus.data])
  const [error, setError] = useState(null)
  const [del, setDel] = useState({ grantee_id: '', sub_role: 'USER', menu_code: 'members', action: 'update' })
  const has = (role, menu, action) => perms.data?.some((p) => p.role === role && p.menu_code === menu && p.action === action)
  const run = async (path, body, reload) => {
    setError(null)
    try {
      await api(path, body)
      reload()
    } catch (e) {
      setError(e)
    }
  }
  return (
    <>
      <h1>권한·메뉴 관리</h1>
      <FieldError error={error} />
      <section className="card">
        <h2>메뉴 (비활성 = 해당 메뉴 접근 회수)</h2>
        <Status {...menus}>
          {menus.data && (
            <table>
              <thead><tr><th>코드</th><th>이름</th><th>순서</th><th>활성</th></tr></thead>
              <tbody>
                {menus.data.map((m) => (
                  <tr key={m.code}>
                    <td>{m.code}</td>
                    <td><input aria-label={`${m.code} 이름`} defaultValue={m.name} onBlur={(e) => e.target.value !== m.name && run('/menus/update', { ...m, name: e.target.value }, menus.reload)} /></td>
                    <td><input aria-label={`${m.code} 순서`} type="number" style={{ width: 70 }} defaultValue={m.sort_order} onBlur={(e) => Number(e.target.value) !== m.sort_order && run('/menus/update', { ...m, sort_order: Number(e.target.value) }, menus.reload)} /></td>
                    <td><input aria-label={`${m.code} 활성`} type="checkbox" style={{ width: 'auto' }} checked={m.is_active} onChange={(e) => run('/menus/update', { ...m, is_active: e.target.checked }, menus.reload)} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Status>
      </section>
      <section className="card">
        <h2>역할별 권한 (최고 관리자는 항상 전체)</h2>
        <Status {...perms}>
          {menus.data && perms.data && (
            <div className="table-wrap">
              <table>
                <thead><tr><th>메뉴</th>{PERM_ROLES.map((r) => <th key={r}>{ROLES[r]}</th>)}</tr></thead>
                <tbody>
                  {menus.data.map((m) => (
                    <tr key={m.code}>
                      <td>{m.name}</td>
                      {PERM_ROLES.map((r) => (
                        <td key={r}>
                          {Object.entries(ACTIONS).map(([a, label]) => (
                            <label key={a} style={{ display: 'inline-flex', gap: 4, marginRight: 8 }}>
                              <input type="checkbox" style={{ width: 'auto' }} checked={has(r, m.code, a)}
                                onChange={(e) => run('/permissions/set', { role: r, menu_code: m.code, action: a, granted: e.target.checked }, perms.reload)} />
                              {label}
                            </label>
                          ))}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Status>
      </section>
      <section className="card">
        <h2>위임 범위 {user.role !== 'SUPER' && <span className="muted">(최고 관리자만 설정)</span>}</h2>
        {user.role === 'SUPER' && admins.data && menus.data && (
          <form className="filters" onSubmit={(e) => { e.preventDefault(); run('/delegations/save', { ...del, grantee_id: Number(del.grantee_id), is_valid: true }, dels.reload) }}>
            <label>위임받는 관리자<select value={del.grantee_id} onChange={(e) => setDel({ ...del, grantee_id: e.target.value })} required><option value="">선택</option>{admins.data.filter((a) => a.id !== user.id).map((a) => <option key={a.id} value={a.id}>{a.login_id} ({a.display_name})</option>)}</select></label>
            <label>대상 역할<select value={del.sub_role} onChange={(e) => setDel({ ...del, sub_role: e.target.value, menu_code: e.target.value === 'USER' ? 'members' : del.menu_code })}>{['GENERAL', 'USER'].map((r) => <option key={r} value={r}>{SUB_ROLE_LABEL[r]}</option>)}</select></label>
            <label>메뉴<select value={del.menu_code} disabled={del.sub_role === 'USER'} onChange={(e) => setDel({ ...del, menu_code: e.target.value })}>{menus.data.map((m) => <option key={m.code} value={m.code}>{m.name}</option>)}</select></label>
            <label>기능<select value={del.action} onChange={(e) => setDel({ ...del, action: e.target.value })}>{Object.entries({ ...ACTIONS, menu: '메뉴 관리' }).map(([a, l]) => <option key={a} value={a}>{l}</option>)}</select></label>
            <button className="primary">위임 추가</button>
            <p className="muted">대상 역할 = 위임받은 관리자가 다룰 수 있는 역할. '사용자 회원 계정'은 회원 관리 메뉴에서 사용자 계정을 등록·수정하는 위임이며, 사용자 화면 권한과는 관계없습니다(T02).</p>
          </form>
        )}
        <Status {...dels}>
          {dels.data && (
            <table>
              <thead><tr><th>관리자</th><th>대상 역할</th><th>메뉴</th><th>기능</th><th>유효</th></tr></thead>
              <tbody>
                {dels.data.map((x) => (
                  <tr key={x.id}>
                    <td>{x.grantee}</td><td>{SUB_ROLE_LABEL[x.sub_role] ?? ROLES[x.sub_role]}</td><td>{menus.data?.find((m) => m.code === x.menu_code)?.name ?? x.menu_code}</td><td>{{ ...ACTIONS, menu: '메뉴 관리' }[x.action] ?? x.action}</td>
                    <td><input type="checkbox" style={{ width: 'auto' }} checked={x.is_valid} disabled={user.role !== 'SUPER'} onChange={(e) => run('/delegations/save', { ...x, is_valid: e.target.checked }, dels.reload)} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Status>
      </section>
      <section className="card">
        <h2>권한 변경 이력</h2>
        <Status {...hist}>
          {hist.data && (
            <>
              <table>
                <thead><tr><th>시각</th><th>대상</th><th>메뉴</th><th>기능</th><th>변경</th><th>변경자</th></tr></thead>
                <tbody>{hist.data.items.map((h, i) => <tr key={i}><td>{h.changed_at}</td><td>{h.target}</td><td>{h.menu_code}</td><td>{h.action}</td><td>{h.change}</td><td>{h.changed_by}</td></tr>)}</tbody>
              </table>
              <Pager page={hist.data.page} size={hist.data.size} total={hist.data.total} onPage={setHp} />
            </>
          )}
        </Status>
      </section>
    </>
  )
}
