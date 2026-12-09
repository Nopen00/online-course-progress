import { useEffect, useState } from 'react'
import { api } from '../common/api'
import { useLoad } from '../common/ui'

// 공통 메타(기간·분야·강좌) 로드. 실패해도 reload로 다시 불러올 수 있다.
export function useMeta() {
  const r = useLoad(() => api('/meta'), [])
  return { meta: r.data, error: r.error, loading: r.loading, reload: r.reload }
}

// 화면 '다시 시도' 한 번으로 본문·조건 목록·저장 조건을 함께 다시 불러온다 (서버 복구 뒤 오류 문구가 남지 않게)
export function useRetryAll(res, metaRes) {
  const [tick, setTick] = useState(0)
  const retry = () => { res.reload(); metaRes.reload(); setTick((t) => t + 1) }
  return { retry, tick }
}

export function MetaError({ error, onRetry }) {
  if (!error) return null
  return <p className="field-error" role="alert">조건 목록을 불러오지 못했습니다. <button onClick={onRetry}>다시 시도</button></p>
}

export function PeriodSelect({ meta, value, onChange, label = '등록 기간' }) {
  return (
    <label>
      {label}
      <select value={value ?? ''} onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}>
        {meta.periods.length === 0 && <option value="">반영된 결과 없음</option>}
        {meta.periods.map((p, i) => (
          <option key={p.current_id} value={i === 0 && value == null ? '' : p.current_id}>{p.label}{i === 0 ? ' · 최근' : ''}</option>
        ))}
      </select>
    </label>
  )
}

export function CourseFilters({ meta, value, onChange }) {
  const courses = meta.courses.filter((c) => !value.category_id || c.category_id === value.category_id)
  return (
    <>
      <PeriodSelect meta={meta} value={value.current_id} onChange={(v) => onChange({ ...value, current_id: v })} />
      <label>
        교육 분야
        <select value={value.category_id || ''} onChange={(e) => onChange({ ...value, category_id: e.target.value || null, course_id: null })}>
          <option value="">전체</option>
          {meta.categories.map((c) => <option key={c.category_id} value={c.category_id}>{c.category_name}</option>)}
        </select>
      </label>
      <label>
        강좌
        <select value={value.course_id || ''} onChange={(e) => onChange({ ...value, course_id: e.target.value || null })}>
          <option value="">전체</option>
          {courses.map((c) => <option key={c.course_id} value={c.course_id}>{c.course_id} {c.course_name}</option>)}
        </select>
      </label>
    </>
  )
}

// URL 검색 파라미터 ↔ 조건 객체 (뒤로 가기 시 조건 복원)
export function fromParams(sp, keys) {
  const o = {}
  for (const k of keys) {
    const v = sp.get(k)
    o[k] = v == null || v === '' ? null : ['current_id', 'page'].includes(k) ? Number(v) : v
  }
  return o
}

export function toParams(o) {
  return Object.fromEntries(Object.entries(o).filter(([, v]) => v != null && v !== ''))
}

export function PeriodInfo({ period }) {
  if (!period) return null
  return (
    <p className="muted">
      기준 기간 {period.period_start} ~ {period.period_end}(미포함) · 판정 시각 {period.as_of_at} · 현재 결과 업로드 {period.uploaded_at} · Pin {period.pin_name} · 단위: 명 · <span className="badge">가상 데이터</span>
    </p>
  )
}

// 조회 조건 저장·불러오기·삭제 (T12: 대시보드·강좌 목록, 계정별)
export function SavedFilters({ cond, onLoad, reloadKey }) {
  const [list, setList] = useState([])
  const [name, setName] = useState('')
  const refresh = () => api('/filters/list').then(setList, () => {})
  useEffect(() => { refresh() }, [reloadKey])
  async function save() {
    if (!name.trim()) return
    await api('/filters/save', { name, conditions: cond }).catch((e) => alert(e.message))
    setName('')
    refresh()
  }
  return (
    <div className="row">
      <select aria-label="저장된 조건" defaultValue="" onChange={(e) => { const f = list.find((x) => x.id === Number(e.target.value)); if (f) onLoad(f.conditions) }}>
        <option value="">저장된 조건 불러오기</option>
        {list.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
      </select>
      <input aria-label="조건 이름" placeholder="조건 이름" value={name} onChange={(e) => setName(e.target.value)} style={{ width: 160 }} />
      <button onClick={save}>현재 조건 저장</button>
      {list.length > 0 && (
        <select aria-label="저장된 조건 삭제" defaultValue="" onChange={async (e) => { if (e.target.value) { await api('/filters/delete', { id: Number(e.target.value) }); refresh() } }}>
          <option value="">조건 삭제…</option>
          {list.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
        </select>
      )}
    </div>
  )
}
