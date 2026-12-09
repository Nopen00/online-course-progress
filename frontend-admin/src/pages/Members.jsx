import { useState } from 'react'
import { api } from '../common/api'
import { FieldError, Pager, Status, useLoad } from '../common/ui'

export const ROLES = { SUPER: '최고 관리자', MIDDLE: '중간 관리자', GENERAL: '일반 관리자', USER: '사용자' }
const FIELDS = [
  ['login_id', '아이디'], ['display_name', '표시 이름(2~50자)'], ['email', '이메일'], ['phone', '휴대전화(선택)'],
  ['password', '비밀번호(12~128자)'], ['password_confirm', '비밀번호 확인'],
]
const EMPTY = Object.fromEntries(FIELDS.map(([k]) => [k, '']))

function Detail({ id, onChanged, onDeleted }) {
  const res = useLoad(() => api('/members/detail', { id }), [id])
  const [form, setForm] = useState(null)
  const [msg, setMsg] = useState(null)
  const d = res.data
  const call = async (path, body) => {
    setMsg(null)
    try {
      await api(path, { id, ...body })
      setMsg({ ok: '저장했습니다.' })
      setForm(null)
      res.reload()
      onChanged()
    } catch (err) {
      setMsg({ err })
    }
  }
  return (
    <section className="card">
      <Status {...res}>
        {d && (
          <>
            <h2>{d.login_id} 상세</h2>
            <dl className="info">
              <dt>표시 이름</dt><dd>{d.display_name}</dd><dt>이메일</dt><dd>{d.email}</dd><dt>휴대전화</dt><dd>{d.phone || '-'}</dd>
              <dt>역할</dt><dd>{ROLES[d.role]}</dd><dt>상태</dt><dd>{d.is_active ? '활성' : '비활성'}</dd>
              <dt>가입일</dt><dd>{d.created_at}</dd><dt>등록 경로</dt><dd>{d.signup_source}</dd>
            </dl>
            {form ? (
              <form className="card" onSubmit={(e) => { e.preventDefault(); call('/members/update', { ...form, phone: form.phone || null }) }}>
                <label>표시 이름<input value={form.display_name} onChange={(e) => setForm({ ...form, display_name: e.target.value })} /></label>
                <label>이메일<input value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
                <label>휴대전화<input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></label>
                <div className="row"><button className="primary">저장</button><button type="button" onClick={() => setForm(null)}>취소</button></div>
              </form>
            ) : (
              <div className="row">
                <button onClick={() => setForm({ display_name: d.display_name, email: d.email, phone: d.phone || '' })}>정보 수정</button>
                <button onClick={() => call('/members/status', { is_active: !d.is_active })}>{d.is_active ? '비활성화' : '활성화'}</button>
                <select aria-label="역할 변경" value="" onChange={(e) => e.target.value && call('/members/role', { role: e.target.value })}>
                  <option value="">역할 변경…</option>
                  {Object.entries(ROLES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
                <button className="danger" onClick={async () => {
                  if (!confirm(`${d.login_id} 회원을 삭제할까요? 목록과 로그인에서 제외되고 작업 이력은 남습니다.`)) return
                  try {
                    await api('/members/delete', { id })
                    onDeleted()
                  } catch (err) {
                    setMsg({ err })
                  }
                }}>삭제</button>
              </div>
            )}
            <FieldError error={msg?.err} />
            {msg?.ok && <p className="ok">{msg.ok}</p>}
            <h2>작업 이력</h2>
            {d.history.length === 0 ? <p className="muted">이력이 없습니다.</p> : (
              <ul className="muted">{d.history.map((h, i) => <li key={i}>{h.at} · {h.actor} · {h.action} · {h.detail}</li>)}</ul>
            )}
          </>
        )}
      </Status>
    </section>
  )
}

export default function Members() {
  const [q, setQ] = useState({ q: '', role: '', is_active: '', page: 1 })
  const [sel, setSel] = useState(null)
  const [create, setCreate] = useState(null)
  const [err, setErr] = useState(null)
  const res = useLoad(() => api('/members/list', { ...q, role: q.role || null, is_active: q.is_active === '' ? null : q.is_active === 'true' }), [q])
  const d = res.data
  async function submitCreate(e) {
    e.preventDefault()
    try {
      await api('/members/create', { ...create, phone: create.phone || null })
      setCreate(null)
      setErr(null)
      res.reload()
    } catch (x) {
      setErr(x)
    }
  }
  return (
    <>
      <h1>회원 관리</h1>
      <section className="card">
        <div className="filters">
          <label>아이디·표시 이름<input value={q.q} onChange={(e) => setQ({ ...q, q: e.target.value, page: 1 })} /></label>
          <label>역할<select value={q.role} onChange={(e) => setQ({ ...q, role: e.target.value, page: 1 })}><option value="">전체</option>{Object.entries(ROLES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
          <label>상태<select value={q.is_active} onChange={(e) => setQ({ ...q, is_active: e.target.value, page: 1 })}><option value="">전체</option><option value="true">활성</option><option value="false">비활성</option></select></label>
          <button onClick={() => setCreate(create ? null : EMPTY)}>신규 회원 등록</button>
        </div>
        {create && (
          <form className="card" onSubmit={submitCreate}>
            <h2>신규 회원(사용자) 등록</h2>
            {FIELDS.map(([k, label]) => (
              <label key={k}>{label}<input type={k.startsWith('password') ? 'password' : 'text'} autoComplete="new-password" value={create[k]} onChange={(e) => setCreate({ ...create, [k]: e.target.value })} required={k !== 'phone'} /></label>
            ))}
            <FieldError error={err} />
            <button className="primary">등록</button>
          </form>
        )}
      </section>
      {/* 상세는 아이디를 눌렀을 때만 오른쪽에 열리므로 그 전에는 목록이 전체 폭을 쓴다 */}
      <div className={sel ? 'grid2' : undefined}>
        <section className="card">
          <Status {...res}>
            {d && (
              <>
                <div className="table-wrap"><table>
                  <thead><tr><th>아이디</th><th>표시 이름</th><th>역할</th><th>상태</th><th>가입일</th></tr></thead>
                  <tbody>
                    {d.items.map((u) => (
                      <tr key={u.id}>
                        <td><button onClick={() => setSel(u.id)}>{u.login_id}</button></td>
                        <td>{u.display_name}</td><td>{ROLES[u.role]}</td><td>{u.is_active ? '활성' : '비활성'}</td><td>{u.created_at}</td>
                      </tr>
                    ))}
                  </tbody>
                </table></div>
                <Pager page={d.page} size={d.size} total={d.total} onPage={(p) => setQ({ ...q, page: p })} />
              </>
            )}
          </Status>
        </section>
        {sel && <Detail id={sel} onChanged={res.reload} onDeleted={() => { setSel(null); res.reload() }} />}
      </div>
    </>
  )
}
