import { useState } from 'react'
import { api } from '../common/api'
import { Empty, FieldError, Pager } from '../common/ui'

const TABS = {
  courses: { label: '강좌 기준(master.csv)', dates: [['loaded_at', '적재일']], filters: [['course_id', '강좌 ID(일치)'], ['category_id', '분야 ID(일치)'], ['course_name', '강좌명(부분)'], ['category_name', '분야명(부분)']] },
  enrollments: { label: '등록(enrollments.csv)', dates: [['enrolled_at', '등록 시각']], filters: [['enrollment_id', '등록 ID(일치)'], ['learner_id', '학습자 ID(일치)'], ['course_id', '강좌 ID(일치)']] },
  events: { label: '학습 이벤트(learning_events.csv)', dates: [['event_at', '이벤트 시각'], ['updated_at', '수정 시각']], filters: [['event_id', '이벤트 ID(일치)'], ['enrollment_id', '등록 ID(일치)'], ['stage', '단계(일치)']] },
}
const BLANK = { date_field: null, date_from: '', date_to: '', filters: {} }

export default function RawData() {
  const [file, setFile] = useState('enrollments')
  const [q, setQ] = useState(BLANK)
  const [out, setOut] = useState(null)
  const [error, setError] = useState(null)
  const tab = TABS[file]
  async function search(page = 1) {
    setError(null)
    try {
      setOut(await api('/raw/search', { file, ...q, date_from: q.date_from || null, date_to: q.date_to || null, page, size: 20 }))
    } catch (e) {
      setError(e)
      setOut(null)
    }
  }
  return (
    <>
      <h1>별도 데이터 관리</h1>
      <div className="row" role="tablist">
        {Object.entries(TABS).map(([k, t]) => (
          <button key={k} role="tab" aria-selected={file === k} className={file === k ? 'primary' : ''} onClick={() => { setFile(k); setQ(BLANK); setOut(null) }}>{t.label}</button>
        ))}
      </div>
      <form className="card" onSubmit={(e) => { e.preventDefault(); search(1) }}>
        <div className="filters">
          {tab.dates.length > 1 && (
            <label>날짜 기준<select value={q.date_field || tab.dates[0][0]} onChange={(e) => setQ({ ...q, date_field: e.target.value })}>{tab.dates.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
          )}
          <label>시작일<input type="date" value={q.date_from} onChange={(e) => setQ({ ...q, date_from: e.target.value })} /></label>
          <label>종료일(포함)<input type="date" value={q.date_to} onChange={(e) => setQ({ ...q, date_to: e.target.value })} /></label>
          {tab.filters.map(([k, l]) => (
            <label key={k}>{l}<input value={q.filters[k] || ''} onChange={(e) => setQ({ ...q, filters: { ...q.filters, [k]: e.target.value } })} /></label>
          ))}
          <button className="primary">조회</button>
        </div>
        <p className="muted">날짜 기준: {tab.dates.map((d) => d[1]).join(' / ')}. 원본 DB는 조회만 합니다(적재는 backend/scripts/load_raw.py).</p>
      </form>
      <FieldError error={error} />
      {out && (out.total === 0 ? <Empty>조건에 맞는 데이터가 없습니다.</Empty> : (
        <section className="card">
          <p className="muted">조회 건수 {out.total.toLocaleString()}건</p>
          <div className="table-wrap">
            <table>
              <thead><tr>{out.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
              <tbody>{out.items.map((r, i) => <tr key={i}>{out.columns.map((c) => <td key={c}>{r[c]}</td>)}</tr>)}</tbody>
            </table>
          </div>
          <Pager page={out.page} size={out.size} total={out.total} onPage={search} />
        </section>
      ))}
    </>
  )
}
