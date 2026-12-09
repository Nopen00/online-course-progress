import { useState } from 'react'
import { api } from '../common/api'
import { Empty, FieldError, Pager, Status, useLoad } from '../common/ui'

const STATUS = ['접수', '진행 중', '완료']
const STAGES = ['START', 'MIDPOINT', 'COMPLETE']

function MemoForm({ admins, initial, onSave, onCancel }) {
  const [f, setF] = useState(initial)
  const [error, setError] = useState(null)
  async function submit(e) {
    e.preventDefault()
    try {
      await onSave({ ...f, assignee_id: Number(f.assignee_id) })
    } catch (x) {
      setError(x)
    }
  }
  return (
    <form className="card" onSubmit={submit}>
      <div className="filters">
        <label>강좌 ID<input value={f.course_id} disabled={!!f.id} onChange={(e) => setF({ ...f, course_id: e.target.value.trim() })} required /></label>
        <label>단계<select value={f.stage} disabled={!!f.id} onChange={(e) => setF({ ...f, stage: e.target.value })}>{STAGES.map((s) => <option key={s}>{s}</option>)}</select></label>
        <label>담당자<select value={f.assignee_id} onChange={(e) => setF({ ...f, assignee_id: e.target.value })} required><option value="">선택</option>{admins.map((a) => <option key={a.id} value={a.id}>{a.display_name} ({a.login_id})</option>)}</select></label>
        <label>상태<select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>{STATUS.map((s) => <option key={s}>{s}</option>)}</select></label>
      </div>
      <label>메모<textarea rows={3} maxLength={2000} value={f.content} onChange={(e) => setF({ ...f, content: e.target.value })} required /></label>
      <FieldError error={error} />
      <div className="row"><button className="primary">저장</button><button type="button" onClick={onCancel}>취소</button></div>
    </form>
  )
}

export default function Memos() {
  const [q, setQ] = useState({ course_id: '', status: '', page: 1 })
  const [edit, setEdit] = useState(null)
  const admins = useLoad(() => api('/admins'), [])
  const res = useLoad(() => api('/memos/list', { ...q, course_id: q.course_id || null, status: q.status || null, size: 20 }), [q])
  const d = res.data
  async function save(f) {
    await api(f.id ? '/memos/update' : '/memos/create', f)
    setEdit(null)
    res.reload()
  }
  return (
    <>
      <h1>운영 메모</h1>
      <section className="card filters">
        <label>강좌 ID<input value={q.course_id} onChange={(e) => setQ({ ...q, course_id: e.target.value.trim(), page: 1 })} /></label>
        <label>상태<select value={q.status} onChange={(e) => setQ({ ...q, status: e.target.value, page: 1 })}><option value="">전체</option>{STATUS.map((s) => <option key={s}>{s}</option>)}</select></label>
        <button onClick={() => setEdit({ course_id: '', stage: 'START', content: '', assignee_id: '', status: '접수' })}>새 메모</button>
      </section>
      {edit && admins.data && <MemoForm key={edit.id || 'new'} admins={admins.data} initial={edit} onSave={save} onCancel={() => setEdit(null)} />}
      <Status {...res}>
        {d && d.total === 0 && <Empty>메모가 없습니다.</Empty>}
        {d && d.total > 0 && (
          <section className="card">
            <table>
              <thead><tr><th>강좌·단계</th><th>메모</th><th>담당자</th><th>상태</th><th>수정 시각</th><th></th></tr></thead>
              <tbody>
                {d.items.map((m) => (
                  <tr key={m.id}>
                    <td>{m.course_id} · {m.stage}</td><td>{m.content}</td><td>{m.assignee}</td><td><span className="badge">{m.status}</span></td><td>{m.updated_at}</td>
                    <td><button onClick={() => setEdit(m)}>수정</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Pager page={d.page} size={d.size} total={d.total} onPage={(p) => setQ({ ...q, page: p })} />
          </section>
        )}
      </Status>
    </>
  )
}
