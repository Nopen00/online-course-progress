import { useEffect } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../common/api'
import { Empty, Pager, Status, useLoad } from '../common/ui'
import { CourseFilters, MetaError, PeriodInfo, SavedFilters, fromParams, toParams, useMeta, useRetryAll } from './filters'

const KEYS = ['current_id', 'category_id', 'course_id', 'q', 'sort', 'order', 'page']
const COLS = [
  ['course_id', '강좌 ID'], ['course_name', '강좌명'], ['category_name', '교육 분야'], ['enrolled_count', '등록'],
  ['started_count', '시작'], ['midpoint_count', '중간'], ['completed_count', '완료'], ['completion_rate_pct', '이수율(%)'],
]

export default function Courses() {
  const [sp, setSp] = useSearchParams()
  const cond = fromParams(sp, KEYS)
  const metaRes = useMeta()
  const { meta } = metaRes
  const res = useLoad(() => api('/courses', { ...toParams(cond), page: cond.page || 1, size: 20 }), [sp.toString()])
  const set = (patch) => setSp(toParams({ ...cond, page: 1, ...patch }))
  const { retry, tick } = useRetryAll(res, metaRes)
  const d = res.data
  const scrollKey = `scroll:${sp.toString()}`

  // 상세에서 돌아오면 스크롤 위치 복원
  useEffect(() => {
    if (!res.loading && d) window.scrollTo(0, Number(sessionStorage.getItem(scrollKey) || 0))
  }, [res.loading, d, scrollKey])

  return (
    <>
      <h1>강좌 목록</h1>
      <section className="card">
        <MetaError error={metaRes.error} onRetry={retry} />
        <div className="filters">
          {meta && <CourseFilters meta={meta} value={cond} onChange={(v) => set(v)} />}
          <label>
            검색 (ID·강좌명)
            <input defaultValue={cond.q || ''} onKeyDown={(e) => e.key === 'Enter' && set({ q: e.target.value || null })} onBlur={(e) => e.target.value !== (cond.q || '') && set({ q: e.target.value || null })} />
          </label>
        </div>
        <SavedFilters cond={toParams({ ...cond, page: null })} onLoad={(v) => setSp(toParams({ ...v, page: null }))} reloadKey={tick} />
      </section>
      <Status {...res} reload={retry}>
        {d?.state === 'NO_RESULT' && <Empty>반영된 결과가 없습니다. (강좌 기준 목록만 표시합니다)</Empty>}
        <PeriodInfo period={d?.period} />
        {d?.state === 'NO_MATCH' ? <Empty>조건에 맞는 데이터가 없습니다.</Empty> : d && (
          <section className="card">
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    {COLS.map(([k, label]) => (
                      <th key={k} className={k.endsWith('count') || k.endsWith('pct') ? 'num' : ''} aria-sort={cond.sort === k ? (cond.order === 'desc' ? 'descending' : 'ascending') : 'none'}>
                        <button onClick={() => set({ sort: k, order: cond.sort === k && cond.order !== 'desc' ? 'desc' : 'asc', page: cond.page })}>
                          {label}{(cond.sort || 'course_id') === k ? (cond.order === 'desc' ? ' ▼' : ' ▲') : ''}
                        </button>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {d.items.map((c) => (
                    <tr key={c.course_id}>
                      <td>{c.course_id}</td>
                      <td><Link to={`/courses/${c.course_id}?${new URLSearchParams(toParams({ current_id: d.period?.current_id })).toString()}`} onClick={() => sessionStorage.setItem(scrollKey, String(window.scrollY))}>{c.course_name}</Link></td>
                      <td>{c.category_name}</td>
                      <td className="num">{c.enrolled_count}</td>
                      <td className="num">{c.started_count}</td>
                      <td className="num">{c.midpoint_count}</td>
                      <td className="num">{c.completed_count}</td>
                      <td className="num">{c.rate_label}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager page={d.page} size={d.size} total={d.total} onPage={(p) => set({ page: p })} />
          </section>
        )}
      </Status>
    </>
  )
}
