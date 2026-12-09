from tests.conftest import DAY_1400, WEEK1, WEEK2, client_for, upload_apply


def _setup(db):
    boss = client_for(db, "boss", "SUPER")
    for f in (WEEK1, WEEK2, DAY_1400):
        upload_apply(boss, f)
    return boss, client_for(db, "learner")


def test_no_result_state(db):
    c = client_for(db, "learner")
    assert c.post("/api/user/dashboard", json={}).json()["state"] == "NO_RESULT"


def test_dashboard_numbers(db):
    _, c = _setup(db)
    periods = c.post("/api/user/meta", json={}).json()["periods"]
    assert len(periods) == 3 and periods[0]["period_start"] == "2026-11-30 00:00:00"  # 기본 = 최근 업로드
    week1 = next(p for p in periods if p["period_start"] == "2026-11-09 00:00:00")
    d = c.post("/api/user/dashboard", json={"current_id": week1["current_id"]}).json()
    assert d["kpi"] == {"completed_count": 635, "enrolled_count": 1307, "completion_rate_pct": "48.58", "rate_label": "48.58"}
    assert [s["count"] for s in d["stages"]] == [1200, 925, 635]
    d = c.post("/api/user/dashboard", json={"current_id": week1["current_id"], "course_id": "C001"}).json()
    assert d["kpi"]["completion_rate_pct"] == "58.49"
    assert c.post("/api/user/dashboard", json={"current_id": week1["current_id"], "course_id": "C100"}).json()["state"] == "NO_MATCH"
    day = c.post("/api/user/dashboard", json={}).json()
    assert day["kpi"]["completion_rate_pct"] == "50.00" and day["period"]["as_of_at"] == "2026-11-30 14:00:00"


def test_course_list_and_detail(db):
    _, c = _setup(db)
    r = c.post("/api/user/courses", json={"size": 100, "sort": "completion_rate_pct", "order": "desc"}).json()
    assert r["total"] == 100 and r["items"][0]["course_id"] == "C001"
    assert r["items"][-1]["rate_label"] == "계산 불가" and r["items"][-1]["enrolled_count"] == 0
    d = c.post("/api/user/courses/detail", json={"course_id": "C050"}).json()
    assert d["enrolled_count"] == 0 and d["rate_label"] == "계산 불가"
    assert c.post("/api/user/courses/detail", json={"course_id": "NOPE"}).status_code == 404


def test_compare_week1_week2(db):
    _, c = _setup(db)
    ps = {p["period_start"][:10]: p["current_id"] for p in c.post("/api/user/meta", json={}).json()["periods"]}
    r = c.post("/api/user/compare", json={"course_id": "C001", "current_a": ps["2026-11-16"], "current_b": ps["2026-11-09"]}).json()
    assert r["before"]["completion_rate_pct"] == "58.49" and r["after"]["completion_rate_pct"] == "46.00"
    assert r["diff_pp"] == "-12.49" and r["last_observed_at"] == "2026-11-30 14:00:00"  # T08: 갱신 파일 포함
    r = c.post("/api/user/compare", json={"course_id": "C001", "current_a": ps["2026-11-09"], "current_b": ps["2026-11-30"]})
    assert r.status_code == 400 and r.json()["code"] == "PERIOD_LENGTH_MISMATCH"
    r = c.post("/api/user/compare", json={"course_id": "C050", "current_a": ps["2026-11-09"], "current_b": ps["2026-11-16"]}).json()
    assert r["before"]["note"] == "비교 기간 데이터 없음" and r["diff_pp"] is None


def test_dropoff(db):
    _, c = _setup(db)
    ps = {p["period_start"][:10]: p["current_id"] for p in c.post("/api/user/meta", json={}).json()["periods"]}
    r = c.post("/api/user/dropoff", json={"current_id": ps["2026-11-09"], "course_a": "C001", "course_b": "C050"}).json()
    a, b = r["courses"]
    # C001 53/51/39/31 → (53-51)/53=3.77, (51-39)/51=23.53, (39-31)/39=20.51
    assert (a["before_start"], a["before_midpoint"], a["before_complete"]) == ("3.77", "23.53", "20.51")
    assert b["before_start"] is None


def test_admin_cannot_use_user_api_and_raw_search(db):
    boss, _ = _setup(db)
    assert boss.post("/api/user/dashboard", json={}).status_code == 401
    r = boss.post("/api/admin/raw/search", json={"file": "enrollments", "date_from": "2026-11-30", "date_to": "2026-11-30",
                                                 "filters": {"course_id": "C001"}}).json()
    assert r["total"] == 10  # EN-CHECK-001~010
    r = boss.post("/api/admin/raw/search", json={"file": "events", "date_field": "updated_at", "filters": {"event_id": "LE-CHECK-001-3"}}).json()
    assert r["total"] == 1
    r = boss.post("/api/admin/raw/search", json={"file": "courses", "filters": {"course_name": "클라우드"}}).json()
    assert r["total"] > 0
    assert boss.post("/api/admin/raw/search", json={"file": "events", "date_from": "2026-11-30 00:00:00"}).status_code == 400
    assert boss.post("/api/admin/raw/search", json={"file": "events", "filters": {"password": "x"}}).status_code == 400
