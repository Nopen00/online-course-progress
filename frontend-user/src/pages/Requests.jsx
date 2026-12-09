import { useState } from 'react'
import { api } from '../common/api'
import { Empty, FieldError, Pager, Status, useLoad } from '../common/ui'
import { STAGES } from './CourseDetail'

// T10: 접수 상태일 때만 단계·사유 수정과 취소
function EditReceived({ item, onDone }) {
  const [f, setF] = useState({ stage: item.stage, reason: item.reason })
  const [error, setError] = useState(null)
  async function call(path, body) {
    setError(null)
    try {
      onDone(await api(path, { id: item.id, version: item.version, ...body }))
    } catch (err) {
      setError(err)
    }
  }
  return (
    <form className="card" onSubmit={(e) => { e.preventDefault(); call('/requests/update', f) }}>
      <p className="muted">접수 상태라 수정하거나 취소할 수 있습니다. 검토가 시작되면 바꿀 수 없습니다.</p>
      <label>단계<select value={f.stage} onChange={(e) => setF({ ...f, stage: e.target.value })}>
        {STAGES.map(([v, l]) => <option key={v} value={v}>{l} ({v})</option>)}
      </select></label>
      <label>사유<textarea rows={3} maxLength={1000} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} required /></label>
      <FieldError error={error} />
      <div className="row">
        <button className="primary">수정 저장</button>
        <button type="button" className="danger" onClick={() => confirm('이 요청을 취소할까요?') && call('/requests/cancel', {})}>요청 취소</button>
      </div>
    </form>
  )
}

export default function Requests() {
  const [page, setPage] = useState(1)
  const [open, setOpen] = useState(null)
  const res = useLoad(() => api('/requests/list', { page, size: 20 }), [page])
  const d = res.data
  return (
    <>
      <h1>점검 요청</h1>
      <p className="muted">강좌 상세 화면에서 요청을 등록합니다. 본인이 등록한 요청만 보입니다.</p>
      <Status {...res}>
        {d && d.total === 0 && <Empty>등록한 점검 요청이 없습니다.</Empty>}
        {d && d.total > 0 && (
          <section className="card">
            <table>
              <thead><tr><th>번호</th><th>강좌</th><th>단계</th><th>상태</th><th>요청 시각</th></tr></thead>
              <tbody>
                {d.items.map((q) => (
                  <tr key={q.id}>
                    <td><button onClick={() => setOpen(open?.id === q.id ? null : q)}>{q.id}</button></td>
                    <td>{q.course_id}</td><td>{q.stage}</td><td><span className="badge">{q.status}</span></td><td>{q.created_at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Pager page={d.page} size={d.size} total={d.total} onPage={setPage} />
          </section>
        )}
        {open && (
          <section className="card">
            <h2>요청 #{open.id} 상세</h2>
            <dl className="info">
              <dt>강좌·단계</dt><dd>{open.course_id} · {open.stage}</dd>
              <dt>사유</dt><dd>{open.reason}</dd>
              <dt>상태</dt><dd>{open.status}</dd>
              <dt>처리자</dt><dd>{open.handler || '-'}</dd>
              <dt>처리 시각</dt><dd>{open.handled_at || '-'}</dd>
              <dt>처리 사유</dt><dd>{open.handle_reason || '-'}</dd>
            </dl>
            {open.status === '접수' && <EditReceived key={open.version} item={open} onDone={(x) => { setOpen(x); res.reload() }} />}
          </section>
        )}
      </Status>
    </>
  )
}
