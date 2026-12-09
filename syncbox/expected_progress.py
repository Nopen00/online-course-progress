"""SYNCBOX 결과 검산용 기준 스크립트 (표준 라이브러리만).

SYNCBOX PROJECT가 만든 course_progress.csv와 비교하기 위한 '정답'을 만든다.
웹앱 코드가 아니다. 실행: python syncbox/expected_progress.py [오류 테스트용 learning_events CSV]
출력: syncbox/expected/course_progress_<기간>_<as_of>.csv, errors.csv
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "샘플 CSV"
OUT = Path(__file__).resolve().parent / "expected"
# 인자로 학습 이벤트 CSV를 주면 그 파일로 실행(오류 테스트 복사본, Q09). 결과는 error_test/expected/
EVENTS = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
if EVENTS:
    OUT = EVENTS.parent / "expected"
STAGES = ("START", "MIDPOINT", "COMPLETE")
HEADER = ("period_start,period_end,as_of_at,category_id,category_name,course_id,course_name,"
          "enrolled_count,started_count,midpoint_count,completed_count,completion_rate_pct").split(",")
RUNS = [  # (period_start, period_end, as_of_at)
    ("2026-11-09 00:00:00", "2026-11-16 00:00:00", "2026-11-23 00:00:00"),
    ("2026-11-16 00:00:00", "2026-11-23 00:00:00", "2026-11-30 00:00:00"),
    ("2026-11-30 00:00:00", "2026-12-01 00:00:00", "2026-11-30 13:59:59"),
    ("2026-11-30 00:00:00", "2026-12-01 00:00:00", "2026-11-30 14:00:00"),
]


def read(name):
    path = EVENTS if EVENTS and name == "learning_events.csv" else SRC / name
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))



def clean_events(enrollments, sources):
    """원본+갱신 병합 → event_id별 최신 updated_at → 오류 분리. (정상 이벤트, 오류 목록)"""
    errors, latest, clash = [], {}, defaultdict(list)  # clash: 최신 시각에서 값이 다른 행들
    for src, rows in sources:
        for i, e in enumerate(rows, start=2):
            e = {**e, "_src": src, "_row": i}
            prev = latest.get(e["event_id"])
            if prev is None or e["updated_at"] > prev["updated_at"]:
                latest[e["event_id"]] = e
                clash.pop(e["event_id"], None)
            elif e["updated_at"] == prev["updated_at"] and (
                    (e["enrollment_id"], e["stage"], e["event_at"]) !=
                    (prev["enrollment_id"], prev["stage"], prev["event_at"])):
                clash[e["event_id"]].append(e)

    valid = []
    for e in latest.values():
        if e["event_id"] in clash:
            errors += [(x, "updated_at", "같은 수정 시각에 값 충돌") for x in [e, *clash[e["event_id"]]]]
            continue
        en = enrollments.get(e["enrollment_id"])
        if en is None:
            errors.append((e, "enrollment_id", "미등록 등록 ID"))
        elif e["stage"] not in STAGES:
            errors.append((e, "stage", "잘못된 단계 값"))
        elif e["event_at"] < en["enrolled_at"]:
            errors.append((e, "event_at", "등록 전 이벤트"))
        else:
            valid.append(e)

    # 순서: MIDPOINT는 그 이전(같은 시각 포함)에 START가, COMPLETE는 MIDPOINT가 있어야 한다.
    # Q11 "판정 시각까지의 이벤트로 판단"과 집계 결과는 같다: event_at ≤ as_of인 이벤트의
    # 선행 단계는 그보다 이르므로 역시 as_of 이하다. (오류 목록만 전체 기간 기준)
    first = defaultdict(dict)  # enrollment_id → stage → 가장 이른 event_at
    for e in valid:
        d = first[e["enrollment_id"]]
        d[e["stage"]] = min(d.get(e["stage"], e["event_at"]), e["event_at"])
    ok = []
    for e in valid:
        need = STAGES[STAGES.index(e["stage"]) - 1] if e["stage"] != "START" else None
        before = first[e["enrollment_id"]].get(need) if need else None
        if need and (before is None or before > e["event_at"]):
            errors.append((e, "stage", f"{need} 이전의 {e['stage']} (단계 순서 오류)"))
        else:
            ok.append(e)
    return ok, errors


def aggregate(master, enrollments, events, start, end, as_of):
    in_period = [en for en in enrollments.values() if start <= en["enrolled_at"] < end]
    reached = defaultdict(set)  # enrollment_id → 도달 단계 (as_of 이하 이벤트 먼저 필터 후 왼쪽 조인)
    for e in events:
        if e["event_at"] <= as_of:
            reached[e["enrollment_id"]].add(e["stage"])
    by_course = defaultdict(lambda: [0, 0, 0, 0])
    for en in in_period:
        c = by_course[en["course_id"]]
        c[0] += 1
        for i, s in enumerate(STAGES, start=1):
            c[i] += s in reached[en["enrollment_id"]]
    rows = []
    for cid in sorted(by_course):  # 등록 0건 강좌는 by_course에 없으므로 제외된다
        m, (n, st, mid, comp) = master[cid], by_course[cid]
        rows.append([start, end, as_of, m["category_id"], m["category_name"], cid, m["course_name"],
                     n, st, mid, comp, f"{comp / n * 100:.2f}"])
    return rows


def write(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    master = {m["course_id"]: m for m in read("master.csv")}
    enrollments = {en["enrollment_id"]: en for en in read("enrollments.csv")}
    events, errors = clean_events(
        enrollments, [(n, read(n)) for n in ("learning_events.csv", "learning_events_update.csv")])
    OUT.mkdir(exist_ok=True)
    results = {}
    for start, end, as_of in RUNS:
        rows = aggregate(master, enrollments, events, start, end, as_of)
        results[(start, as_of)] = rows
        name = f"course_progress_{start[:10]}_{end[:10]}_asof_{as_of.replace(':', '').replace(' ', '_')}.csv"
        write(OUT / name, HEADER, rows)
    write(OUT / "errors.csv", ["source_file", "row", "event_id", "field", "reason"],
          [[e["_src"], e["_row"], e["event_id"], f, r] for e, f, r in errors])
    return results, errors


def check_errors():
    """샘플에 오류 행이 없으므로 합성 데이터로 오류 분리를 확인한다."""
    en = {"E1": {"enrolled_at": "2026-11-01 00:00:00"}}
    ev = lambda i, st, at, up="2026-11-05 00:00:00", eid="E1": dict(
        event_id=i, enrollment_id=eid, stage=st, event_at=at, updated_at=up)
    rows = [ev("A", "START", "2026-11-02 00:00:00"), ev("A", "START", "2026-11-02 00:00:00"),  # 완전 중복 → 1건
            ev("B", "COMPLETE", "2026-11-02 00:00:00"),                     # MIDPOINT 없음 → 순서 오류
            ev("C", "MIDPOINT", "2026-11-03 00:00:00"), ev("C", "MIDPOINT", "2026-11-04 00:00:00"),  # 충돌
            ev("D", "START", "2026-10-31 00:00:00"),                        # 등록 전
            ev("E", "START", "2026-11-02 00:00:00", eid="X"),               # 미등록
            ev("F", "PAUSE", "2026-11-02 00:00:00"),                        # 잘못된 단계
            ev("G", "MIDPOINT", "2026-11-01 00:00:00", "2026-11-01 00:00:00"),
            ev("G", "MIDPOINT", "2026-11-03 00:00:00")]                     # 최신 updated_at 채택
    ok, errs = clean_events(en, [("t", rows)])
    assert sorted(e["event_id"] for e in ok) == ["A", "G"], ok
    assert sorted(e["event_id"] for e, _, _ in errs) == ["B", "C", "C", "D", "E", "F"], errs


def check(results):
    c001 = {k: next(r for r in rows if r[5] == "C001")[7:] for k, rows in results.items()}
    assert c001[("2026-11-09 00:00:00", "2026-11-23 00:00:00")] == [53, 51, 39, 31, "58.49"]
    assert c001[("2026-11-16 00:00:00", "2026-11-30 00:00:00")] == [50, 49, 37, 23, "46.00"]
    assert c001[("2026-11-30 00:00:00", "2026-11-30 13:59:59")] == [10, 8, 6, 4, "40.00"]
    assert c001[("2026-11-30 00:00:00", "2026-11-30 14:00:00")] == [10, 8, 6, 5, "50.00"]
    week1 = results[("2026-11-09 00:00:00", "2026-11-23 00:00:00")]
    assert len(week1) == 24 and [sum(r[i] for r in week1) for i in (7, 8, 9, 10)] == [1307, 1200, 925, 635]


if __name__ == "__main__":
    res, errs = main()
    if not EVENTS:
        check(res)
    check_errors()
    for (start, as_of), rows in res.items():
        tot = [sum(r[i] for r in rows) for i in (7, 8, 9, 10)]
        print(start, as_of, f"{len(rows)}강좌", tot, f"{tot[3] / tot[0] * 100:.2f}%")
    print("오류", len(errs), "건 · 검산 통과")
