import { useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../common/api'
import { Bars, Empty, Status, useLoad } from '../common/ui'
import { CourseFilters, MetaError, PeriodInfo, SavedFilters, fromParams, toParams, useMeta, useRetryAll } from './filters'

const KEYS = ['current_id', 'category_id', 'course_id']

export default function Dashboard() {
  const [sp, setSp] = useSearchParams()
  const cond = fromParams(sp, KEYS)
  const metaRes = useMeta()
  const { meta } = metaRes
  const nav = useNavigate()
  const res = useLoad(() => api('/dashboard', cond), [sp.toString()])
  const { retry, tick } = useRetryAll(res, metaRes)
  const d = res.data
  const qs = new URLSearchParams(toParams({ ...cond, current_id: cond.current_id ?? d?.period?.current_id })).toString()

  return (
    <>
      <h1>대시보드</h1>
      <section className="card">
        <MetaError error={metaRes.error} onRetry={retry} />
        {meta && (
          <div className="filters"><CourseFilters meta={meta} value={cond} onChange={(v) => setSp(toParams(v))} /></div>
        )}
        <SavedFilters cond={toParams(cond)} onLoad={(c) => setSp(toParams(c))} reloadKey={tick} />
      </section>
      <Status {...res} reload={retry}>
        {d?.state === 'NO_RESULT' && <Empty>반영된 결과가 없습니다.</Empty>}
        {d?.state === 'NO_MATCH' && <><PeriodInfo period={d.period} /><Empty>조건에 맞는 데이터가 없습니다.</Empty></>}
        {d?.state === 'OK' && (
          <>
            <PeriodInfo period={d.period} />
            <div className="kpis">
              <div className="card kpi">
                <span className="muted">완료한 유효 등록 수</span>
                <span className="num">{d.kpi.completed_count.toLocaleString()}명</span>
              </div>
              <div className="card kpi lead">
                <span className="muted">이수율 (완료 ÷ 유효 등록)</span>
                <span className="num">{d.kpi.rate_label}{d.kpi.completion_rate_pct && '%'}</span>
                <span className="muted">분모: 유효 등록 {d.kpi.enrolled_count.toLocaleString()}명</span>
              </div>
            </div>
            <div className="grid2">
              <section className="card">
                <h2>강좌별 이수율</h2>
                <Bars unit="%" max={100}
                  items={d.course_rates.map((c) => ({ key: c.course_id, label: `${c.course_id} ${c.course_name}`, value: c.completion_rate_pct ? Number(c.completion_rate_pct) : null, text: c.rate_label, id: c.course_id }))}
                  onPick={(i) => nav(`/courses/${i.id}?${qs}`)} />
              </section>
              <section className="card">
                <h2>단계별 도달 인원 (유효 등록 {d.kpi.enrolled_count.toLocaleString()}명 중)</h2>
                <Bars unit="명" quiet items={d.stages.map((s) => ({ key: s.stage, label: `${s.label} (${s.stage})`, value: s.count, text: s.count.toLocaleString() }))}
                  onPick={() => nav(`/courses?${qs}`)} />
                <p className="muted">막대를 누르면 같은 조건의 강좌 목록으로 이동합니다.</p>
              </section>
            </div>
          </>
        )}
      </Status>
    </>
  )
}
