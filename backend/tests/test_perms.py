from app.models import User
from tests.conftest import PW, client_for, make_user


def _id(db, login_id):
    return db.query(User).filter_by(login_id=login_id).one().id


def test_user_cannot_call_admin_api(db):
    c = client_for(db, "learner")
    make_user(db, "boss", "SUPER")
    # 사용자 쿠키는 관리자 쪽에 없음 → 401, 관리자 로그인은 403(WRONG_SIDE)
    assert c.post("/api/admin/members/list", json={}).status_code == 401
    assert c.post("/api/admin/auth/login", json={"login_id": "learner", "password": PW}).status_code == 403


def test_general_admin_view_only(db):
    c = client_for(db, "gen1", "GENERAL")
    make_user(db, "learner")
    assert c.post("/api/admin/members/list", json={}).json()["total"] == 2
    r = c.post("/api/admin/members/status", json={"id": _id(db, "learner"), "is_active": False})
    assert r.status_code == 403


def test_permission_grant_applies_next_request_and_delegation_scope(db):
    boss = client_for(db, "boss", "SUPER")
    mid = client_for(db, "mid1", "MIDDLE")
    make_user(db, "learner")
    make_user(db, "gen1", "GENERAL")
    assert boss.post("/api/admin/permissions/set", json={"role": "MIDDLE", "menu_code": "members", "action": "update", "granted": True}).status_code == 200
    # 권한은 있지만 위임이 없으면 403
    assert mid.post("/api/admin/members/status", json={"id": _id(db, "learner"), "is_active": False}).status_code == 403
    assert boss.post("/api/admin/delegations/save", json={"grantee_id": _id(db, "mid1"), "sub_role": "USER", "menu_code": "members", "action": "update"}).status_code == 200
    assert mid.post("/api/admin/members/status", json={"id": _id(db, "learner"), "is_active": False}).status_code == 200
    # 사용자 역할 위임은 회원 관리 메뉴에만 (T02: 사용자 화면은 권한 관리 대상 아님)
    r = boss.post("/api/admin/delegations/save", json={"grantee_id": _id(db, "mid1"), "sub_role": "USER", "menu_code": "results", "action": "view"})
    assert r.status_code == 400 and r.json()["code"] == "INVALID_SUB_ROLE"
    # 위임 범위 밖(일반 관리자) → 403, 상위로 역할 변경 → 403
    assert mid.post("/api/admin/members/status", json={"id": _id(db, "gen1"), "is_active": False}).status_code == 403
    assert mid.post("/api/admin/members/role", json={"id": _id(db, "learner"), "role": "SUPER"}).status_code == 403
    # 위임은 최고관리자만
    assert mid.post("/api/admin/delegations/save", json={"grantee_id": _id(db, "mid1"), "sub_role": "USER", "menu_code": "members", "action": "create"}).status_code == 403
    # 이력
    hist = boss.post("/api/admin/permissions/history", json={}).json()
    assert {h["change"] for h in hist["items"]} == {"GRANT", "DELEGATE"}
    # 회수 → 다음 요청부터 403
    boss.post("/api/admin/permissions/set", json={"role": "MIDDLE", "menu_code": "members", "action": "update", "granted": False})
    assert mid.post("/api/admin/members/status", json={"id": _id(db, "learner"), "is_active": True}).status_code == 403


def test_inactive_menu_blocks(db):
    boss = client_for(db, "boss", "SUPER")
    gen = client_for(db, "gen1", "GENERAL")
    boss.post("/api/admin/menus/update", json={"code": "members", "name": "회원 관리", "sort_order": 6, "is_active": False})
    assert gen.post("/api/admin/members/list", json={}).status_code == 403
    assert "members" not in [m["code"] for m in gen.post("/api/admin/menus/mine").json()]


def test_last_super_admin_409_and_deactivate_revokes(db):
    boss = client_for(db, "boss", "SUPER")
    boss2 = client_for(db, "boss2", "SUPER")
    assert boss.post("/api/admin/members/status", json={"id": _id(db, "boss2"), "is_active": False}).status_code == 200
    assert boss2.post("/api/admin/auth/me").status_code == 401  # 비활성화 → 세션 폐기
    r = boss.post("/api/admin/members/status", json={"id": _id(db, "boss"), "is_active": False})
    assert r.status_code == 409 and r.json()["code"] == "LAST_SUPER_ADMIN"
    assert boss.post("/api/admin/members/role", json={"id": _id(db, "boss"), "role": "MIDDLE"}).status_code == 409


def test_member_create_and_duplicate(db):
    boss = client_for(db, "boss", "SUPER")
    body = {"login_id": "newbie", "display_name": "신규", "email": "n@ex.com", "password": PW, "password_confirm": PW}
    r = boss.post("/api/admin/members/create", json=body)
    assert r.status_code == 201 and r.json()["signup_source"] == "ADMIN" and r.json()["role"] == "USER"
    assert boss.post("/api/admin/members/create", json=body).status_code == 409


def test_user_screens_not_permission_managed(db):
    """T02: 사용자 화면은 메뉴·권한 관리 대상이 아니다."""
    boss = client_for(db, "boss", "SUPER")
    assert all(m["side"] == "admin" for m in boss.post("/api/admin/menus/list").json())
    r = boss.post("/api/admin/permissions/set", json={"role": "USER", "menu_code": "results", "action": "view", "granted": True})
    assert r.status_code == 400 and r.json()["code"] == "INVALID_ROLE"
    u = client_for(db, "u1", "USER")
    assert [m["code"] for m in u.post("/api/user/menus/mine").json()] == ["dashboard", "courses", "compare", "requests", "dropoff"]
    assert u.post("/api/user/dashboard", json={}).status_code == 200


def test_member_soft_delete_and_general_blocked(db):
    """T03: 최고·중간 관리자만 수정·삭제, 삭제는 소프트 딜리트(목록·로그인 제외), 마지막 최고관리자 409."""
    boss = client_for(db, "boss", "SUPER")
    gen = client_for(db, "gen1", "GENERAL")
    make_user(db, "learner")
    lid = _id(db, "learner")
    boss.post("/api/admin/permissions/set", json={"role": "GENERAL", "menu_code": "members", "action": "update", "granted": True})
    boss.post("/api/admin/delegations/save", json={"grantee_id": _id(db, "gen1"), "sub_role": "USER", "menu_code": "members", "action": "update"})
    assert gen.post("/api/admin/members/delete", json={"id": lid}).status_code == 403  # 권한·위임이 있어도 일반 관리자는 불가
    assert gen.post("/api/admin/members/update", json={"id": lid, "display_name": "학습자", "email": "x@a.com"}).status_code == 403
    assert boss.post("/api/admin/members/delete", json={"id": lid}).status_code == 200
    assert lid not in [m["id"] for m in boss.post("/api/admin/members/list", json={"size": 100}).json()["items"]]
    assert boss.post("/api/admin/members/detail", json={"id": lid}).status_code == 404
    assert boss.post("/api/admin/members/status", json={"id": lid, "is_active": True}).status_code == 404
    from fastapi.testclient import TestClient
    from app.main import app
    r = TestClient(app).post("/api/user/auth/login", json={"login_id": "learner", "password": PW})
    assert r.status_code == 401
    r = boss.post("/api/admin/members/delete", json={"id": _id(db, "boss")})
    assert r.status_code == 409 and r.json()["code"] == "LAST_SUPER_ADMIN"
