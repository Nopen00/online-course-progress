import { useCallback, useEffect, useState } from 'react'
import logo from '../assets/edu-logo.png'

export const SERVICE = '온라인 강좌 수강 진도 분석'

export function Logo() {
  return (
    <span className="brand">
      <img src={logo} alt="EDU" className="logo" />
      <span>{SERVICE}</span>
    </span>
  )
}

// 비동기 로드 + 로딩/오류/다시 시도 상태
export function useLoad(fn, deps) {
  const [state, setState] = useState({ loading: true, error: null, data: null })
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(fn, deps)
  const reload = useCallback(() => {
    setState((s) => ({ ...s, loading: true, error: null }))
    run().then((data) => setState({ loading: false, error: null, data }), (error) => setState({ loading: false, error, data: null }))
  }, [run])
  useEffect(reload, [reload])
  return { ...state, reload }
}

export function Status({ loading, error, reload, children }) {
  if (loading) return <p className="muted">불러오는 중…</p>
  if (error)
    return (
      <div className="notice error" role="alert">
        데이터를 불러오지 못했습니다. ({error.message}) <button onClick={reload}>다시 시도</button>
      </div>
    )
  return children
}

export function Empty({ children }) {
  return <div className="notice">{children}</div>
}

// 가로 막대 차트: items = [{key, label, value, text}], 클릭 가능
export function Bars({ items, max, onPick, unit = '', quiet = false }) {
  const top = max ?? Math.max(1, ...items.map((i) => i.value || 0))
  return (
    <ul className={quiet ? 'bars quiet' : 'bars'}>
      {items.map((i) => (
        <li key={i.key}>
          <button className="bar-row" onClick={() => onPick?.(i)} title={`${i.label}: ${i.text}`}>
            <span className="bar-label">{i.label}</span>
            <span className="bar-track">
              <span className="bar-fill" style={{ width: `${((i.value || 0) / top) * 100}%` }} />
            </span>
            <span className="bar-value">
              {i.text}
              {i.value != null && unit}
            </span>
          </button>
        </li>
      ))}
    </ul>
  )
}

export function FieldError({ error, field }) {
  if (!error) return null
  if (field && error.field !== field) return null
  return (
    <p className="field-error" role="alert">
      {error.message}
    </p>
  )
}

export function Pager({ page, size, total, onPage }) {
  const last = Math.max(1, Math.ceil(total / size))
  return (
    <div className="pager">
      <button disabled={page <= 1} onClick={() => onPage(page - 1)}>이전</button>
      <span>
        {page} / {last} (총 {total}건)
      </span>
      <button disabled={page >= last} onClick={() => onPage(page + 1)}>다음</button>
    </div>
  )
}
