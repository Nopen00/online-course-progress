import { useState } from 'react'
import { api } from '../common/api'
import { Empty, FieldError, Status } from '../common/ui'
import { PeriodSelect, useMeta } from './filters'

export default function Compare() {
  const metaRes = useMeta()
  const { meta } = metaRes
  const [f, setF] = useState({ course_id: 'C001', current_a: null, current_b: null })
  const [out, setOut] = useState(null)
  const [error, setError] = useState(null)
  // 기본값(T07): 선택 기간(b) = 가장 최근 결과, 비교 기간(a) = 같은 길이의 다른 기간 (화면에 보이는 값과 실제 값이 어긋나지 않게)
  const ps = meta?.periods ?? []
  const len = (p) => new Date(p.period_end) - new Date(p.period_start)
  const b = f.current_b ?? ps[0]?.current_id
  const pb = ps.find((p) => p.current_id === b)
  const a = f.current_a ?? ps.find((p) => p.current_id !== b && pb && len(p) === len(pb))?.current_id ?? ps[1]?.current_id
  async function run(e) {
    e.preventDefault()
    setError(null)
    setOut(null)
    try {
      setOut(await api('/compare', { ...f, current_a: a, current_b: b }))
    } catch (err) {
      setError(err)
    }
  }
  if (!meta) return <Status {...metaRes} />
  if (meta.periods.length < 2) return <Empty>비교하려면 등록 기간 결과가 2개 이상 반영되어야 합니다.</Empty>
  return (
    <>
      <h1>기간 비교</h1>
      <form className="card" onSubmit={run}>
        <div className="filters">
          <label>
            강좌
            <select value={f.course_id} onChange={(e) => setF({ ...f, course_id: e.target.value })}>
              {meta.courses.map((c) => <option key={c.course_id} value={c.course_id}>{c.course_id} {c.course_name}</option>)}
            </select>
          </label>
          <PeriodSelect meta={meta} label="선택 기간" value={b} onChange={(v) => setF({ ...f, current_b: v })} />
          <PeriodSelect meta={meta} label="비교 기간" value={a} onChange={(v) => setF({ ...f, current_a: v })} />
        </div>
        <p className="muted">반영된 기간 중 선택 기간과 길이가 같은 비교 기간을 고르세요. 차이는 나중 기간 − 앞 기간(%p)입니다.</p>
        <FieldError error={error} />
        <button className="primary" disabled={!a || !b}>비교</button>
      </form>
      {out && (
        <section className="card">
          <table>
            <thead><tr><th>구분</th><th>등록 기간</th><th>판정 시각</th><th className="num">이수율</th><th>비고</th></tr></thead>
            <tbody>
              {[['앞 기간', out.before], ['나중 기간', out.after]].map(([label, x]) => (
                <tr key={label}>
                  <td>{label}</td><td>{x.period.period_start} ~ {x.period.period_end}</td><td>{x.period.as_of_at}</td>
                  <td className="num">{x.completion_rate_pct ? `${x.completion_rate_pct}%` : ''}</td><td>{x.note}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>차이: <b>{out.diff_pp != null ? `${Number(out.diff_pp) > 0 ? '+' : ''}${out.diff_pp}%p` : '—'}</b></p>
          <p className="muted">마지막 관측 시각(적재된 학습 이벤트, 갱신 파일 포함): {out.last_observed_at}</p>
        </section>
      )}
    </>
  )
}
