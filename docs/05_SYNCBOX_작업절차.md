# 05. SYNCBOX 작업 절차

- 접속: https://cluster.syncbox.co.kr (1차 프로젝트와 같은 클러스터)
- 학생용 가이드(과제 제공 자료, 공개 저장소에는 미포함): 기능 목록·주제별 순서만 있고 클릭 단위·REPORT 5절은 없음. 아래 표의 기능 이름은 가이드 기준.
- 이미 만든 것(2026-12-03):
  - LIBRARY: `영상강좌_{master,enrollments,learning_events,learning_events_update}_이태용.csv`
  - PROJECT ① `영상강의_이벤트 업데이트 정제_이태용` — 이벤트 정제(2-1~2-5) 후 Publish
  - PROJECT ② `영상강의_enrollments_이태용` — master + enrollments Join 완료, ① 결과를 받아 2-6~2-10
- 출력 Pin `course_progress`.

## 0. 정답 먼저 만들기 (완료)

`syncbox/expected_progress.py`가 SYNCBOX와 같은 규칙으로 집계한 기대 결과를 `syncbox/expected/`에 만든다. SYNCBOX Pin 결과는 이 파일과 행·값이 같아야 한다.

```powershell
backend\.venv\Scripts\python.exe syncbox\expected_progress.py
```

| 실행 | period_start ~ period_end | as_of_at | 강좌 수 | 등록/시작/중간/완료 | 이수율 | C001 |
|---|---|---|---|---|---|---|
| ① 1주차 | 11-09 00:00:00 ~ 11-16 00:00:00 | 11-23 00:00:00 | 24 | 1307/1200/925/635 | 48.58% | 53/51/39/31 · 58.49% |
| ② 2주차 | 11-16 00:00:00 ~ 11-23 00:00:00 | 11-30 00:00:00 | 24 | 1204/1120/833/540 | 44.85% | 50/49/37/23 · 46.00% |
| ③ 하루 경계 전 | 11-30 00:00:00 ~ 12-01 00:00:00 | 11-30 13:59:59 | 1 | 10/8/6/4 | 40.00% | 동일 |
| ④ 하루 경계 | 11-30 00:00:00 ~ 12-01 00:00:00 | 11-30 14:00:00 | 1 | 10/8/6/5 | 50.00% | 동일 |

- 샘플 데이터의 오류 행은 0건(`errors.csv` 헤더만). 완전 중복 `LE-CHECK-001-3`은 같은 값이라 오류가 아니라 1건으로 합쳐진다(Q10).
- ④는 갱신 파일(`learning_events_update.csv`)의 `LE-CHECK-005-3` COMPLETE 14:00:00이 들어가서 완료가 1 늘어난 것이다.
- 기간 비교(①→②) 이수율 차이: C001 −12.49%p.

## 1. LIBRARY 등록

1. 원본 3개 업로드 → 첫 결과 확인 뒤 `learning_events_update.csv` 추가(가이드). 웹 원본 DB에는 갱신 파일을 넣지 않는다(Q03).
2. 자료형(Import·Change): 첫 행 헤더. 모든 `*_id`와 `stage`, `required_stages`, 이름 열은 **문자열**, `*_at` 열은 **날짜·시간**(KST).
3. 행 수 확인: master 100 · enrollments 10,000 · learning_events 40,000 · update 1.
4. 캡처: 데이터셋 목록(이름·행 수 보이게).

## 2. PROJECT 흐름 (①: 2-1~2-5, ②: 2-6~2-10)

| 단계 | 기능 · 할 일 | 확인값 |
|---|---|---|
| 2-1 이벤트 병합 | **Append** · learning_events + update | 40,001행 |
| 2-2 최신 행 | **Deduplicate**(완전 중복) → **Rank**(`event_id`별 `updated_at` 내림차순) 1위만 · `event_id`별 `updated_at` 최대 행만 남김 (완전 중복은 1행) | 원본 고유 39,999 + 갱신 신규 ID 1 = 40,000행 |
| 2-3 충돌 분리 | **Rank** 동순위 1위가 2행 이상 · 같은 `event_id`·같은 `updated_at`인데 값이 다른 행 → 오류 흐름 | 0행 |
| 2-4 유효성 | **Join/Lookup + Filter** · enrollments와 `enrollment_id` 조인: 미등록, `event_at < enrolled_at`, 단계 값이 START/MIDPOINT/COMPLETE 아님 → 오류 흐름 | 0행 |
| 2-5 순서 | **Compute + Filter** · MIDPOINT 이전(같은 시각 포함)에 START 없음, COMPLETE 이전에 MIDPOINT 없음 → 오류 흐름 | 0행 |
| 2-6 기간·판정 시각 | **Filter** · 등록: `period_start ≤ enrolled_at < period_end` / 이벤트: `event_at ≤ as_of_at` (**이벤트를 먼저 거른 뒤** 조인) | ① 등록 1,307행 |
| 2-7 왼쪽 조인 | **Left Lookup** · 기간 내 등록 ← 이벤트 (`enrollment_id`), 이벤트 없는 등록 유지 | |
| 2-8 집계 | **Compute**(단계 플래그) + **Group By** · 강좌별 `enrolled_count` = 고유 등록 ID 수, 단계별 = 해당 stage가 있는 고유 등록 ID 수 | |
| 2-9 이수율·기준 | **Compute** · master 조인(분야·강좌명), `completion_rate_pct = completed/enrolled*100` 소수 2자리, period_start·period_end·as_of_at 상수 열 추가 | |
| 2-10 출력 Pin | **New Pin** · `course_progress` — 열 순서는 아래 헤더 그대로 | ① 24행 |

### PROJECT ① 실제 단계 (2026-12-03, Pin `learning_events_clean` 저장 · Publish는 사용자)

실행 ①~③은 원본만 정제(Pin v16, 39,999행). 실행 ④ 전에 Start 바로 뒤에 **Append** `learning_events_update.csv`(5열 모두 매칭)를 넣음 → 40,001행 → 결과 40,000행 · 21열(Pin v17), `LE-CHECK-005-3`도 `정상`.

| # | 기능 | 설정 |
|---|---|---|
| 1 | Rank (Row Number) `exact_rn` | 5개 열 전체로 그룹 |
| 2 | Remove | `exact_rn`=2 (완전 중복 1행 제거) |
| 3 | Rank (RANK) `upd_rank` | `event_id` 그룹, `updated_at` 내림차순 |
| 4 | Compute `is_top` | `IF(upd_rank=1,1,null)` |
| 5 | Aggregate Count `top_cnt` | `is_top`, `event_id` 그룹 (>1이면 충돌) |
| 6 | Left Lookup | enrollments, `enrollment_id` |
| 7 | Compute `ev_num`, `en_num` | `VALUE(REGEXPREPLACE(...` 5겹 `"[^0-9]"`)` — **REGEXPREPLACE는 첫 매치만 치환**, SUBSTITUTE 없음 |
| 8 | Compute `start_num`, `mid_num` | `IF(AND(stage="START",upd_rank=1,top_cnt=1,ev_num>=en_num),ev_num,null)` (MIDPOINT 동일) |
| 9 | Aggregate Min `first_start`, `first_mid` | `enrollment_id` 그룹 (null 무시) |
| 10 | Compute `error_reason` | 이전 버전 / 같은 수정 시각에 값 충돌 / 미등록 등록 ID / 잘못된 단계 값 / 등록 전 이벤트 / 단계 순서 오류 / `정상` |

- ②는 `error_reason`=`정상`만, 오류 Pin은 `정상`·`이전 버전` 제외.
- 미리보기는 `Update` 후 "Loading Data"가 끝날 때까지 기다려야 값이 맞다.

### PROJECT ② 실제 단계 (2026-12-03, Pin `course_progress` 저장 · Publish는 사용자)

실행 ① 설정으로 24행 · 12열, 기대 CSV `course_progress_2026-11-09_…_000000.csv`와 24행 전부 일치(등록·시작·중간·완료·이수율).

| # | 기능 | 설정 |
|---|---|---|
| 1 | Compute `in_period` → Remove `N` | `IF(AND(enrolled_at>="2026-11-09 00:00:00",enrolled_at<"2026-11-16 00:00:00"),"Y","N")` → 1,307행 |
| 2 | Join (Left) `learning_events_clean` | `enrollment_id` (오류 행은 ①에서 `정상`만 남김). **Join은 고른 시점의 Pin 버전에 고정** → ①을 다시 Publish하면 Join에서 데이터셋을 다시 고르고 키(`enrollment_id` ↔ `enrollment_id (2)`)·Left Join을 다시 지정 |
| 3 | Compute `f_start`·`f_mid`·`f_comp` | `IF(AND(stage="START",error_reason="정상",event_at<="2026-11-23 00:00:00"),1,0)` (단계별) |
| 4 | Aggregate Max `e_start`·`e_mid`·`e_comp` | `enrollment_id` 그룹 |
| 5 | Rank Row Number `en_rn` → Remove ≠1 | `enrollment_id` 그룹 → 등록당 1행(1,307) |
| 6 | Aggregate Count `enrolled_count`, Average `avg_s`·`avg_m`·`avg_c` | `course_id` 그룹 (Count는 숫자 열만 → `e_start`) |
| 7 | Compute `started_count` 등 | `ROUND(avg_s*enrolled_count,0)` — **Sum 집계가 없어 평균×건수** |
| 8 | Compute `completion_rate_pct` | `ROUND(completed_count/enrolled_count*100,2)` |
| 9 | Compute 상수 `period_start`·`period_end`·`as_of_at` | 실행마다 이 3개와 1·3단계 날짜만 바꿈 |
| 10 | Rank Row Number `c_rn` → Compute `keep_row` → Remove `N` | `course_id` 그룹 → 24행 |
| 11 | Columns | 12열만 체크, 행 오른쪽 "맨 아래로" 버튼을 헤더 순서대로 눌러 정렬 |
| 12 | New Pin `course_progress` | Save만 |

헤더: `period_start,period_end,as_of_at,category_id,category_name,course_id,course_name,enrolled_count,started_count,midpoint_count,completed_count,completion_rate_pct`

- 오류 흐름(2-3~2-5)은 별도 Pin `course_progress_errors`로 모은다. 열: 원본 파일·행 번호·event_id·열·사유. 순서 오류는 판정 시각까지의 이벤트로 판단(Q11, 집계 결과는 전체 기준과 같음).
- 기간·판정 시각은 변수/파라미터가 있으면 그걸로, 없으면 2-6·2-9의 상수만 바꿔 재실행.

## 3. 4회 실행과 내보내기

### 실제 진행 (2026-12-03)

| 실행 | 결과 | CSV (`syncbox/export/`) |
|---|---|---|
| ① | 24행, 기대 CSV와 일치 | `course_progress_2026-11-09_2026-11-16_asof_2026-11-23_000000.csv` |
| ② | 24행, 1204/1120/833/540, 기대 CSV와 일치 | `course_progress_2026-11-16_2026-11-23_asof_2026-11-30_000000.csv` |
| ③ | 1행 C001 10/8/6/4 · 40%, 기대 CSV와 일치 | `course_progress_2026-11-30_2026-12-01_asof_2026-11-30_135959.csv` |
| ④ | ① Append 후 Pin v17로 Join 교체, 1행 C001 10/8/6/**5** · 50%, 기대 CSV와 일치 | `course_progress_2026-11-30_2026-12-01_asof_2026-11-30_140000.csv` |

- 실행 바꾸기: Steps → **Edit** → 날짜가 든 Compute 7개(`in_period`, `f_start`·`f_mid`·`f_comp`, `period_start`·`period_end`·`as_of_at`) 식만 고쳐 `Update` → 패널 위 `Save (7)` → 맨 위 단계를 눌러 처리 끝날 때까지 대기.
- 내보내기: Pin **Publish**(사용자) → LIBRARY에서 `(course_progress)` AnswerSet 행 오른쪽 끝 내보내기 아이콘 → **Download Locally** → Name에 파일명 → Export. 저장 위치는 브라우저가 묻는 폴더(`data/샘플 CSV` 또는 `Downloads`)라 `syncbox/export/`로 옮긴다.

1. ①~④ 설정으로 각각 실행 → Pin 결과를 0절 표·`syncbox/expected/`의 CSV와 대조.
2. 각 실행 결과를 CSV로 내보내기 → `syncbox/export/course_progress_<기간>_<판정시각>.csv`.
3. 캡처: 실행마다 Pin 이름과 결과 열·행이 보이는 화면. 현재 SYNCBOX 설정은 실행 ①(캡처용). ②~④ 캡처가 필요하면 위 방법으로 식을 바꾼다.

## 3-1. 오류 흐름 테스트 (Q09·Q13)

샘플에는 오류 행이 없어, 정상 파일 복사본에 오류 5행을 넣은 `syncbox/error_test/learning_events_error_test.csv`(40,005행)를 쓴다. 이 복사본도 제출한다.

| 넣은 행 | 기대 오류 |
|---|---|
| `LE-ERR-001` EN999999 | 미등록 등록 ID |
| `LE-ERR-002` EN000001, 10-19 (등록 10-20) | 등록 전 이벤트 |
| `LE-ERR-003` stage `PAUSE` | 잘못된 단계 값 |
| `LE-ERR-004` EN000003 COMPLETE (MIDPOINT 없음) | 단계 순서 오류 |
| `LE000001` 같은 `updated_at`, `event_at`만 다름 | 같은 수정 시각 충돌(원본 행 포함 2행) |

- 실제 진행 (2026-12-03): PROJECT ①을 복사해 `영상강의_오류흐름_테스트_이태용` (https://cluster.syncbox.co.kr/#/project/66bc40e8-3c48-4e65-9bf0-5dee9f2cceb0)을 만들고, Start의 데이터셋 아이콘으로 소스를 `영상강의_learning_events_error_test_이태용.csv`(40,005행)로 교체. 마지막에 Remove(`error_reason`=`정상` 39,999행 제거) → Pin `course_progress_errors` **6행, 기대 `errors.csv`와 event_id·사유 모두 일치**. SYNCBOX에는 원본 행 번호가 없어 열은 event_id·enrollment_id·stage·event_at·updated_at·error_reason 등 21열 그대로. Publish 후 내보낸 CSV: `syncbox/export/course_progress_errors_error_test.csv` (6행, 기대 errors.csv와 (event_id, 사유) 일치).
- 기대 결과: `python syncbox/expected_progress.py syncbox/error_test/learning_events_error_test.csv` → `syncbox/error_test/expected/errors.csv` 6행. 4개 기간 집계는 정상 파일과 같다(오류 행이 기간 밖).
- SYNCBOX: 이 복사본을 LIBRARY에 별도 데이터셋으로 올려 같은 PROJECT 흐름으로 실행 → 오류 Pin 6행 확인 → 캡처. 오류 Pin CSV는 웹 오류 CSV 다운로드(EX-03)용으로 내보낸다.

## 4. CSV → Excel (`course_progress.xlsx`)

실제: `backend/.venv/Scripts/python.exe syncbox/csv_to_xlsx.py` → `syncbox/export/*.csv`를 `syncbox/excel/*.xlsx`로 변환(시트 `result`, ID·일시 텍스트, 건수 정수, 이수율 소수). 아래 수동 절차와 같은 결과.


1. Excel → 데이터 → 텍스트/CSV(파워 쿼리), 인코딩 UTF-8.
2. `category_id`, `course_id`는 **텍스트**, 일시 열도 텍스트(`YYYY-MM-DD HH:mm:ss` 유지), 건수는 정수, 이수율은 소수.
3. 시트 이름 `result`, 값만 저장(쿼리 연결 해제).
4. 파일 4개: ①·② 기간 비교, ③→④ 같은 기간에 순서대로 반영(나중 업로드가 현재 결과).

## 5. REPORT

### 실제 진행 (2026-12-03, 저장 완료)

- REPORT `영상강의_수강진도_이태용`, 데이터셋 `course_progress` Pin.
- 시트: 1 강좌별 이수율 막대 / 2 단계별(시작·중간·완료) 인원 / 3 유효 등록 수 KPI / 4 이수율 KPI(계산 필드 ``ROUND(SUM(`completed_count`)/SUM(`enrolled_count`)*100,2)``) / 5 완료 수 KPI / 6 Dashboard(KPI 3개 위, 차트 2개 아래).
- 계산 필드는 시트마다 따로 만들어야 한다. Summary Card는 값 1개만 받는다.
- 필터: Filters 패널은 Mapping/Drill Through 방식이라 아직 안 넣음. 현재 데이터가 실행 1회분이라 기간 필터 없이도 대상이 하나다.
- **T14 답변(2026-12-04)으로 필터 4개(등록 기간·판정 시각·교육 분야·강좌)를 넣어야 한다.** 4개 실행 결과를 합칠 필요는 없다 → 지금 연결된 `course_progress` Pin 그대로 필터만 추가. SYNCBOX 추가 교육(Python·내부 AI 어시스턴트 사용법) 뒤에 진행해도 되며 웹을 먼저 끝낸다. → 2026-12-04 반영: REPORT `영상강의_수강진도_이태용`의 6번 Dashboard 시트 Filters 패널에 Drill Through Filter 4개(`period_start`=등록 기간, `as_of_at`=판정 시각, `category_name`=교육 분야, `course_id`=강좌)를 추가·저장했다. 캡처 `04_REPORT_대시보드_필터.png` (기존 `04_REPORT_대시보드.png`는 필터 패널 없는 전체 화면으로 유지).
- 2026-12-04 대시보드 설명 보강(SYNCBOX 사용설명서 7-2절 구성·스타일 기준, 기존 시트 수정만): 시트 1·2 차트 제목·X/Y축 이름·데이터 레이블, 시트 2 범례와 계열 이름(시작 인원·중간(50%) 도달 인원·완료 인원), 시트 3~5 KPI 카드 제목(총 등록 인원(명)·전체 이수율(%) = 완료 ÷ 등록 × 100·완료 인원(명))과 값 40px, 6번 텍스트 상자에 '읽는 법' ①②③과 필터 안내. 캡처 `04_REPORT_대시보드.png` 갱신.
- REPORT는 Pin 최신 버전을 자동으로 따라간다(Join과 다름). 2026-12-03 PROJECT를 실행 ①로 되돌려 Publish(course_progress v35) → REPORT V.6가 ① 24행 표시.
- Dashboard KPI 숫자 형식: 유효 등록 수 Custom Number Format `#,##0` → 1,307 / 이수율 Decimal Places 2 → 48.58 / 완료 수 635. 맨 위에 Text로 제목·등록 기간·판정 시각·대상·KPI/차트 설명을 넣었다. 저장 완료.


- `course_progress` Pin을 직접 연결.
- KPI 2개: 완료한 유효 등록 수, 이수율(유효 등록 수 병기).
- 차트 2개: 강좌별 이수율 막대, 시작·중간·완료 단계별 인원.
- 필터: 등록 기간, 판정 시각, 교육 분야, 강좌.
- 캡처: 제목·기간·대상 필터·KPI·차트가 보이는 화면 (①로 맞춰서 웹 대시보드와 대조).

## 6. 제출물 체크

필수 캡처는 요구사항 9절 기준 Pin 결과·REPORT, Q09 기준 오류 흐름. 모두 실행 ①(2026-11-09~11-16, 판정 2026-11-23 00:00:00) 조건이며 `syncbox/capture/`에 있다.

- [x] LIBRARY 데이터셋 캡처 (참고용) — `01_라이브러리.png`
- [x] Pin `course_progress` 결과 캡처 — `02_Pin_course_progress_왼쪽.png`, `03_Pin_course_progress_오른쪽.png`
- [x] REPORT 캡처 (제목·기간·읽는 법 텍스트, 제목 붙은 KPI 3개, 제목·축·범례 붙은 차트 2개) — `04_REPORT_대시보드.png`
- [x] T14: REPORT에 필터 4개(등록 기간·판정 시각·교육 분야·강좌) 추가 — `04_REPORT_대시보드_필터.png`
- [x] 오류 흐름 캡처 — `05_오류흐름_course_progress_errors.png`
- [x] 오류 테스트 복사본 `syncbox/error_test/learning_events_error_test.csv`는 소스 ZIP에서 빼고 **별도 파일로** 제출 (R09) — 제출 폴더 `../제출물/`
- [x] `course_progress.csv` (Pin 내보내기) — `syncbox/export/` 4개 + 오류 1개. 캡처와 같은 조건인 실행 ① 파일을 `syncbox/export/course_progress.csv`로 복사해 제출
- [x] Excel 4개 (`result` 시트, ID 텍스트) — `syncbox/excel/`
- [x] PROJECT URL을 README에 기록
