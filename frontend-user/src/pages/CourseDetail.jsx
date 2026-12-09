import { useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api } from '../common/api'
import { FieldError, Status, useLoad } from '../common/ui'
import { PeriodInfo } from './filters'
import art from '../assets/course-illustration.svg'

export const STAGES = [['START', '시작'], ['MIDPOINT', '중간'], ['COMPLETE', '완료']]

export default function CourseDetail() {
  const { courseId } = useParams()
  const [sp] = useSearchParams()
  const nav = useNavigate()
  const currentId = sp.get('current_id') ? Number(sp.get('current_id')) : null
  const res = useLoad(() => api('/courses/detail', { course_id: courseId, current_id: currentId }), [courseId, currentId])
  const [req, setReq] = useState({ stage: 'START', reason: '' })
  const [msg, setMsg] = useState(null)
  const d = res.data

  async function submit(e) {
    e.preventDefault()
    try {
      await api('/requests/create', { course_id: courseId, ...req })
      setReq({ stage: 'START', reason: '' })
      setMsg({ ok: '점검 요청을 접수했습니다. 점검 요청 메뉴에서 처리 상태를 확인할 수 있습니다.' })
    } catch (err) {
      setMsg({ err })
    }
  }

  return (
    <>
      <div className="row"><button onClick={() => nav(-1)}>← 목록으로</button></div>
      <Status {...res}>
        {d && (
          <>
            <h1>{d.course_id} {d.course_name}</h1>
            <PeriodInfo period={d.period} />
            <div className="grid2">
              <section className="card">
                <img className="course-art" src={art} alt="" />
                <dl className="info">
                  <dt>교육 분야</dt><dd>{d.category_name} ({d.category_id})</dd>
                  <dt>등록 기간</dt><dd>{d.period ? `${d.period.period_start} ~ ${d.period.period_end}` : '-'}</dd>
                  <dt>판정 시각</dt><dd>{d.period?.as_of_at || '-'}</dd>
                  <dt>유효 등록</dt><dd>{d.enrolled_count}명</dd>
                  <dt>시작</dt><dd>{d.started_count}명</dd>
                  <dt>중간</dt><dd>{d.midpoint_count}명</dd>
                  <dt>완료</dt><dd>{d.completed_count}명</dd>
                  <dt>이수율</dt><dd><b>{d.rate_label}{d.completion_rate_pct && '%'}</b></dd>
                </dl>
              </section>
              <section className="card">
                <h2>운영 메모</h2>
                {d.memos.length === 0 ? <p className="muted">등록된 메모가 없습니다.</p> : (
                  <ul>{d.memos.map((m, i) => <li key={i}><span className="badge">{m.status}</span> [{m.stage}] {m.content}</li>)}</ul>
                )}
                <form onSubmit={submit} className="card">
                  <h2>점검 요청</h2>
                  <label>
                    학습 단계
                    <select value={req.stage} onChange={(e) => setReq({ ...req, stage: e.target.value })}>
                      {STAGES.map(([v, l]) => <option key={v} value={v}>{l} ({v})</option>)}
                    </select>
                  </label>
                  <label>
                    사유
                    <textarea rows={3} maxLength={1000} value={req.reason} onChange={(e) => setReq({ ...req, reason: e.target.value })} required />
                  </label>
                  <FieldError error={msg?.err} />
                  {msg?.ok && <p className="ok">{msg.ok}</p>}
                  <button className="primary">요청</button>
                </form>
              </section>
            </div>
          </>
        )}
      </Status>
    </>
  )
}
