import { useState } from 'react'
import { api } from '../common/api'
import { Empty, FieldError, Pager, Status, useLoad } from '../common/ui'

const NEXT = { 접수: ['검토 중'], '검토 중': ['완료', '보류'], 보류: ['검토 중'], 완료: [], 취소: [] } // 취소 = 사용자가 접수 상태에서 취소(T10)

function Handle({ item, onDone }) {
  const [reason, setReason] = useState('')
  const [error, setError] = useState(null)
  async function go(to) {
    setError(null)
    try {
      await api('/actions/transition', { id: item.id, version: item.version, to, reason: reason || null })
      setReason('')
      onDone()
    } catch (e) {
      setError(e)
    }
  }
  if (!NEXT[item.status].length) return <span className="muted">{item.status === '취소' ? '사용자 취소' : '처리 완료'}</span>
  return (
    <div className="row">
      <input placeholder="처리 사유 (완료·보류 필수)" value={reason} onChange={(e) => setReason(e.target.value)} style={{ width: 200 }} />
      {NEXT[item.status].map((to) => <button key={to} onClick={() => go(to)}>{to}</button>)}
      <FieldError error={error} />
    </div>
  )
}

export default function Actions() {
  const [q, setQ] = useState({ status: '', course_id: '', page: 1 })
  const res = useLoad(() => api('/actions/list', { ...q, status: q.status || null, course_id: q.course_id || null, size: 20 }), [q])
  const d = res.data
  return (
    <>
      <h1>조치 요청 관리</h1>
      <section className="card filters">
        <label>상태<select value={q.status} onChange={(e) => setQ({ ...q, status: e.target.value, page: 1 })}><option value="">전체</option>{Object.keys(NEXT).map((s) => <option key={s}>{s}</option>)}</select></label>
        <label>강좌 ID<input value={q.course_id} onChange={(e) => setQ({ ...q, course_id: e.target.value.trim(), page: 1 })} /></label>
      </section>
      <Status {...res}>
        {d && d.total === 0 && <Empty>요청이 없습니다.</Empty>}
        {d && d.total > 0 && (
          <section className="card">
            <div className="table-wrap">
              <table>
                <thead><tr><th>번호</th><th>요청자</th><th>강좌·단계</th><th>사유</th><th>상태</th><th>처리자·시각·사유</th><th>처리</th></tr></thead>
                <tbody>
                  {d.items.map((x) => (
                    <tr key={x.id}>
                      <td>{x.id}</td><td>{x.requester}</td><td>{x.course_id} · {x.stage}</td><td>{x.reason}</td>
                      <td><span className="badge">{x.status}</span></td>
                      <td className="muted">{x.handler ? `${x.handler} · ${x.handled_at} · ${x.handle_reason || '-'}` : '-'}</td>
                      <td><Handle item={x} onDone={res.reload} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager page={d.page} size={d.size} total={d.total} onPage={(p) => setQ({ ...q, page: p })} />
          </section>
        )}
      </Status>
    </>
  )
}
