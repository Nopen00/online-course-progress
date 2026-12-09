"""모든 API에 잘못된 입력·잘못된 쪽 쿠키를 넣어도 500/422가 나지 않고 계약 코드(400/401/403/404/409)만 나는지 확인."""
from fastapi.routing import APIRoute

from app.main import app
from tests.conftest import client_for

PUBLIC = {"/api/user/auth/login", "/api/admin/auth/login", "/api/user/auth/signup", "/api/user/auth/logout",
          "/api/admin/auth/logout", "/api/health"}
SKIP_MUTATE = {"/api/user/auth/logout", "/api/admin/auth/logout"}  # 세션을 끊어 뒤 검사를 망친다
OK = {200, 201, 400, 401, 403, 404, 409}


def _paths(routes=app.routes, prefix=""):
    for r in routes:
        if isinstance(r, APIRoute):
            yield prefix + r.path
        elif hasattr(r, "original_router"):
            yield from _paths(r.original_router.routes, prefix + r.include_context.prefix)


PATHS = sorted(set(_paths()))
BAD_BODIES = [
    {},
    {"page": -1, "size": 100000, "id": -5, "upload_id": "x"},
    {"page": "a", "size": None, "id": "1; DROP TABLE users", "q": "' OR 1=1 --", "course_id": ["C001"]},
    {"date_from": "2026-13-45 99:99:99", "date_to": "어제", "file": "events", "date_field": "occurred_at"},
    {"name": "x" * 5000, "content": "x" * 50000, "reason": "x" * 5000, "login_id": "a" * 300},
    {"conditions": "not-an-object", "filters": [1, 2], "sort": "password", "order": "sideways"},
]


def _check(r, path, body):
    assert r.status_code in OK, f"{path} {body!r:.80} -> {r.status_code} {r.text[:200]}"
    if r.status_code == 400:
        j = r.json()
        assert "code" in j and "message" in j, f"{path} 400 형식: {r.text[:200]}"


def test_no_cookie_is_401(client):
    for p in PATHS:
        if p in PUBLIC:
            continue
        r = client.post(p, json={})
        assert r.status_code == 401, f"{p} -> {r.status_code}"


def test_wrong_side_cookie_blocked(db):
    u = client_for(db, "qa_user", "USER")
    a = client_for(db, "qa_super", "SUPER")
    for p in PATHS:
        if p in PUBLIC:
            continue
        c = a if p.startswith("/api/user/") else u
        r = c.post(p, json={})
        assert r.status_code in (401, 403), f"{p} 반대쪽 쿠키 -> {r.status_code}"


def test_bad_bodies_never_500_or_422(db):
    u = client_for(db, "qa_user", "USER")
    a = client_for(db, "qa_super", "SUPER")
    for p in PATHS:
        if p in SKIP_MUTATE:
            continue
        c = a if p.startswith("/api/admin/") else u
        for b in BAD_BODIES:
            _check(c.post(p, json=b), p, b)
        _check(c.post(p, content=b"{not json", headers={"content-type": "application/json"}), p, "깨진 JSON")


def test_bad_bodies_with_results_and_bad_files(db):
    from tests.conftest import DAY_1400, WEEK1, upload, upload_apply
    a = client_for(db, "qa_super", "SUPER")
    u = client_for(db, "qa_user", "USER")
    assert upload_apply(a, WEEK1).status_code == 200
    assert upload_apply(a, DAY_1400).status_code == 200
    for p in PATHS:
        if p in SKIP_MUTATE:
            continue
        c = a if p.startswith("/api/admin/") else u
        for b in BAD_BODIES:
            _check(c.post(p, json=b), p, b)
    for data, name in [(b"", "empty.xlsx"), (b"PK\x03\x04garbage", "broken.xlsx"), (b"a,b\n1,2", "x.csv"),
                       (WEEK1.read_bytes(), "../../evil.xlsx")]:
        _check(upload(a, data, name=name), "/results/preview", name)
    _check(upload(a, WEEK1, pin="   "), "/results/preview", "빈 pin")
    _check(upload(a, WEEK1, pin="p" * 300), "/results/preview", "긴 pin")


def test_blank_text_rejected(db):
    u = client_for(db, "qa_user", "USER")
    a = client_for(db, "qa_super", "SUPER")
    assert u.post("/api/user/requests/create", json={"course_id": "C001", "stage": "START", "reason": "   "}).status_code == 400
    assert u.post("/api/user/filters/save", json={"name": "  ", "conditions": {}}).status_code == 400
    me = a.post("/api/admin/auth/me").json()
    r = a.post("/api/admin/memos/create", json={"course_id": "C001", "stage": "START", "content": " \n ",
                                                 "assignee_id": me["id"], "status": "접수"})
    assert r.status_code == 400 and r.json()["field"] == "content", r.text
    ok = u.post("/api/user/requests/create", json={"course_id": "C001", "stage": "START", "reason": "  확인 요청  "})
    assert ok.status_code in (200, 201) and ok.json()["reason"] == "확인 요청", ok.text


def test_non_ascii_password_and_rate_sort(db, client):
    from tests.conftest import DAY_1400, make_user, upload_apply
    make_user(db, "probe_u")
    r = client.post("/api/user/auth/login", json={"login_id": "probe_u", "password": "비밀번호한글"})
    assert r.status_code == 401  # 500 아님
    upload_apply(client_for(db, "qa_super", "SUPER"), DAY_1400)  # C001만 결과가 있는 기간
    u = client_for(db, "qa_user", "USER")
    for order in ("asc", "desc"):
        items = u.post("/api/user/courses", json={"sort": "completion_rate_pct", "order": order, "size": 3}).json()["items"]
        assert items[0]["course_id"] == "C001", order  # 계산 불가는 항상 뒤
