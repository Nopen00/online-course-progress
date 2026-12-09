import { useEffect, useState } from 'react'
import { api } from '../common/api'
import { Empty, FieldError, Pager, Status, useLoad } from '../common/ui'

const COLS = ['course_id', 'course_name', 'enrolled_count', 'started_count', 'midpoint_count', 'completed_count', 'completion_rate_pct']

async function downloadErrors(uploadId) {
  const res = await api('/results/errors-csv', { upload_id: uploadId }, { raw: true })
  const url = URL.createObjectURL(await res.blob())
  const a = Object.assign(document.createElement('a'), { href: url, download: `upload_${uploadId}_errors.csv` })
  a.click()
  URL.revokeObjectURL(url)
}

// T01: 검증 오류는 업로드별로 DB에 보관하고, 다운로드 권한 관리자가 이 목록에서 받는다
function ErrorUploads({ tick }) {
  const [page, setPage] = useState(1)
  const res = useLoad(() => api('/results/error-uploads', { page, size: 10 }), [page, tick])
  const d = res.data
  if (res.error?.status === 403) return null
  return (
    <section className="card">
      <h2>오류 업로드 내역</h2>
      <Status {...res}>
        {d && d.total === 0 ? <Empty>검증 오류가 저장된 업로드가 없습니다.</Empty> : d && (
          <>
            <div className="table-wrap">
              <table>
                <thead><tr><th>업로드 시각</th><th>Pin</th><th>파일</th><th>등록 기간</th><th className="num">오류</th><th></th></tr></thead>
                <tbody>
                  {d.items.map((u) => (
                    <tr key={u.upload_id}>
                      <td>{u.uploaded_at}</td><td>{u.pin_name}</td><td>{u.file_name}</td>
                      <td>{u.period_start ? `${u.period_start} ~ ${u.period_end}` : '—'}</td>
                      <td className="num">{u.error_count}건</td>
                      <td><button onClick={() => downloadErrors(u.upload_id).catch((e) => alert(e.message))}>오류 행 CSV</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager page={d.page} size={d.size} total={d.total} onPage={setPage} />
          </>
        )}
      </Status>
    </section>
  )
}

function Uploader({ onApplied, onUploaded }) {
  const [pin, setPin] = useState('course_progress')
  const [file, setFile] = useState(null)
  const [pins, setPins] = useState([])
  const [preview, setPreview] = useState(null)
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => { api('/results/pins').then(setPins, () => {}) }, [])

  async function doPreview(e) {
    e.preventDefault()
    setBusy(true)
    setMsg(null)
    setPreview(null)
    const fd = new FormData()
    fd.append('result_type', 'course_progress')
    fd.append('pin_name', pin)
    fd.append('file', file)
    try {
      setPreview(await api('/results/preview', fd))
      onUploaded()
    } catch (err) {
      setMsg({ err })
    } finally {
      setBusy(false)
    }
  }
  async function apply() {
    setBusy(true)
    try {
      const r = await api('/results/apply', { upload_id: preview.upload_id })
      // 같은 내용 재업로드는 결과가 바뀌지 않으므로 성공색(초록)이 아닌 빨강으로 표시
      setMsg({ ok: `${r.result} (${r.row_count}행)`, same: r.result === "이미 반영됨" })
      setPreview(null)
      onApplied()
    } catch (err) {
      setMsg({ err })
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className="card">
      <h2>Excel 업로드</h2>
      <form className="filters" onSubmit={doPreview}>
        <label>결과 종류<select value="course_progress" disabled><option>course_progress</option></select></label>
        <label>
          출력 Pin 이름
          <input list="pin-list" value={pin} onChange={(e) => setPin(e.target.value)} maxLength={100} required />
          <datalist id="pin-list">{pins.map((p) => <option key={p} value={p} />)}</datalist>
        </label>
        <label>xlsx 파일<input type="file" accept=".xlsx" onChange={(e) => setFile(e.target.files[0])} required /></label>
        <button className="primary" disabled={busy || !file}>미리보기</button>
      </form>
      <p className="muted">기준 기간과 업로드 시각은 서버가 파일에서 읽어 확정합니다. 미리보기만으로는 현재 결과가 바뀌지 않습니다.</p>
      <FieldError error={msg?.err} />
      {msg?.ok && <p className={msg.same ? "field-error" : "ok"} role="status">{msg.ok}</p>}
      {preview && (
        <div className="card">
          <p>
            기간 <b>{preview.period_start} ~ {preview.period_end}</b> · 판정 시각 <b>{preview.as_of_at}</b> · 전체 {preview.row_count}행 · 오류 <b>{preview.error_count}</b>건
          </p>
          <div className="table-wrap">
            <table>
              <thead><tr><th>행</th>{COLS.map((c) => <th key={c}>{c}</th>)}</tr></thead>
              <tbody>{preview.head.map((r) => <tr key={r.row}><td>{r.row}</td>{COLS.map((c) => <td key={c}>{r[c]}</td>)}</tr>)}</tbody>
            </table>
          </div>
          {preview.error_count > 0 ? (
            <>
              <table>
                <thead><tr><th>행</th><th>열</th><th>사유</th></tr></thead>
                <tbody>{preview.errors.map((e, i) => <tr key={i}><td>{e.row}</td><td>{e.field}</td><td>{e.reason}</td></tr>)}</tbody>
              </table>
              <p className="muted">오류는 저장되었고 아래 "오류 업로드 내역"에서 CSV로 받을 수 있습니다. 오류를 고친 뒤 다시 업로드하세요.</p>
            </>
          ) : (
            <button className="primary" onClick={apply} disabled={busy}>반영</button>
          )}
        </div>
      )}
    </section>
  )
}

export default function Results() {
  const [q, setQ] = useState({ page: 1, course_id: '' })
  const [tick, setTick] = useState(0)
  const res = useLoad(() => api('/results/current', { ...q, size: 30, course_id: q.course_id || null }), [q, tick])
  const d = res.data
  return (
    <>
      <h1>전처리 결과 관리</h1>
      <Uploader onApplied={() => setTick((t) => t + 1)} onUploaded={() => setTick((t) => t + 1)} />
      <section className="card">
        <h2>현재 결과</h2>
        <div className="filters">
          <label>강좌 ID<input value={q.course_id} onChange={(e) => setQ({ page: 1, course_id: e.target.value.trim() })} placeholder="예: C001" /></label>
        </div>
        <Status {...res}>
          {d && d.total === 0 ? <Empty>반영된 결과가 없습니다.</Empty> : d && (
            <>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Pin</th><th>분야</th><th>강좌</th><th>등록 기간</th><th>판정 시각</th><th className="num">등록/시작/중간/완료</th><th className="num">이수율</th><th>현재 파일 · 업로드 시각</th></tr></thead>
                  <tbody>
                    {d.items.map((r, i) => (
                      <tr key={i}>
                        <td>{r.pin_name}</td><td>{r.category_name}</td><td>{r.course_id} {r.course_name}</td>
                        <td>{r.period_start} ~ {r.period_end}</td><td>{r.as_of_at}</td>
                        <td className="num">{r.enrolled_count}/{r.started_count}/{r.midpoint_count}/{r.completed_count}</td>
                        <td className="num">{r.completion_rate_pct ?? '계산 불가'}</td>
                        <td>{r.file_name}<br /><span className="muted">{r.uploaded_at}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pager page={d.page} size={d.size} total={d.total} onPage={(p) => setQ({ ...q, page: p })} />
            </>
          )}
        </Status>
      </section>
      <ErrorUploads tick={tick} />
    </>
  )
}
