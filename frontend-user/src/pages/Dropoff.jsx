import { useState } from 'react'
import { api } from '../common/api'
import { Empty, FieldError, Status } from '../common/ui'
import { PeriodInfo, PeriodSelect, useMeta } from './filters'

const ROWS = [
  ['before_start', '시작 전 이탈 (등록−시작)÷등록'],
  ['before_midpoint', '중간 전 이탈 (시작−중간)÷시작'],
  ['before_complete', '완료 전 이탈 (중간−완료)÷중간'],
]

export default function Dropoff() {
  const metaRes = useMeta()
  const { meta } = metaRes
  const [f, setF] = useState({ current_id: null, course_a: 'C001', course_b: 'C002' })
  const [out, setOut] = useState(null)
  const [error, setError] = useState(null)
  async function run(e) {
    e.preventDefault()
    setError(null)
    try {
      setOut(await api('/dropoff', f))
    } catch (err) {
      setError(err)
    }
  }
  if (!meta) return <Status {...metaRes} />
  if (!meta.periods.length) return <Empty>반영된 결과가 없습니다.</Empty>
  const courseSel = (k, label) => (
    <label>
      {label}
      <select value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })}>
        {meta.courses.map((c) => <option key={c.course_id} value={c.course_id}>{c.course_id} {c.course_name}</option>)}
      </select>
    </label>
  )
  return (
    <>
      <h1>단계 이탈률 비교</h1>
      <form className="card" onSubmit={run}>
        <div className="filters">
          <PeriodSelect meta={meta} value={f.current_id} onChange={(v) => setF({ ...f, current_id: v })} />
          {courseSel('course_a', '강좌 A')}
          {courseSel('course_b', '강좌 B')}
        </div>
        <FieldError error={error} />
        <button className="primary">비교</button>
      </form>
      {out?.state === 'OK' && (
        <section className="card">
          <PeriodInfo period={out.period} />
          <table>
            <thead><tr><th>단계</th>{out.courses.map((c) => <th key={c.course_id} className="num">{c.course_id} {c.course_name || ''}</th>)}</tr></thead>
            <tbody>
              {ROWS.map(([k, label]) => (
                <tr key={k}><td>{label}</td>{out.courses.map((c) => <td key={c.course_id} className="num">{c[k] != null ? `${c[k]}%` : '계산 불가'}</td>)}</tr>
              ))}
              <tr><td>등록 / 시작 / 중간 / 완료</td>{out.courses.map((c) => <td key={c.course_id} className="num">{c.enrolled_count} / {c.started_count} / {c.midpoint_count} / {c.completed_count}</td>)}</tr>
            </tbody>
          </table>
        </section>
      )}
    </>
  )
}
