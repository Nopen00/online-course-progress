from datetime import timedelta

from app.kst import now_kst
from app.models import Token
from tests.conftest import PW, client_for, make_user

SIGNUP = {"login_id": "Kim_01", "display_name": "김수강", "email": "Kim@Ex.com", "password": PW, "password_confirm": PW}


def test_signup_ok_and_lowercase(client):
    r = client.post("/api/user/auth/signup", json=SIGNUP)
    assert r.status_code == 201
    body = r.json()
    assert body["login_id"] == "kim_01" and body["role"] == "USER" and "password" not in body


def test_signup_duplicate_409_email_case_insensitive(client):
    client.post("/api/user/auth/signup", json=SIGNUP)
    r = client.post("/api/user/auth/signup", json={**SIGNUP, "login_id": "other1"})
    assert r.status_code == 409 and r.json()["field"] == "email"
    r = client.post("/api/user/auth/signup", json={**SIGNUP, "email": "x@ex.com"})
    assert r.status_code == 409 and r.json()["field"] == "login_id"


def test_signup_validation_400(client):
    cases = [({"login_id": "ab"}, "login_id"), ({"password": "short", "password_confirm": "short"}, "password"),
             ({"phone": "010-12"}, "phone"), ({"email": "nope"}, "email"), ({"password_confirm": "x" * 12}, None)]
    for patch, field in cases:
        r = client.post("/api/user/auth/signup", json={**SIGNUP, **patch})
        assert r.status_code == 400, patch
        assert r.json()["field"] == field
        assert PW not in r.text


def test_signup_not_on_admin(client):
    assert client.post("/api/admin/auth/signup", json=SIGNUP).status_code == 404


def test_login_fail_same_message_for_inactive(db, client):
    make_user(db, "sleepy", active=False)
    a = client.post("/api/user/auth/login", json={"login_id": "sleepy", "password": PW}).json()
    b = client.post("/api/user/auth/login", json={"login_id": "nobody", "password": PW}).json()
    assert a == b and a["code"] == "LOGIN_FAILED"


def test_wrong_side_login_403(db, client):
    make_user(db, "boss", role="SUPER")
    make_user(db, "learner")
    r = client.post("/api/user/auth/login", json={"login_id": "boss", "password": PW})
    assert r.status_code == 403 and "관리자 페이지" in r.json()["message"]
    r = client.post("/api/admin/auth/login", json={"login_id": "learner", "password": PW})
    assert r.status_code == 403 and "사용자 페이지" in r.json()["message"]


def test_me_requires_login_and_cookies_httponly(db, client):
    assert client.post("/api/user/auth/me").status_code == 401
    make_user(db, "learner")
    r = client.post("/api/user/auth/login", json={"login_id": "learner", "password": PW})
    assert all("HttpOnly" in h for h in r.headers.get_list("set-cookie"))
    assert "token" not in r.text
    assert client.post("/api/user/auth/me").json()["login_id"] == "learner"
    # 사용자 쿠키로 관리자 API → 401 (다른 쪽 세션 없음)
    assert client.post("/api/admin/auth/me").status_code == 401


def test_access_extend_and_refresh_rotation(db):
    c = client_for(db, "learner")
    access = db.query(Token).filter_by(kind="access").one()
    access.expires_at -= timedelta(hours=9)  # 액세스 만료
    db.commit()
    old_refresh = c.cookies.get("u_refresh")
    assert c.post("/api/user/auth/me").status_code == 200
    assert c.cookies.get("u_refresh") != old_refresh  # 리프레시도 새로 발급
    db.expire_all()
    old = db.get(Token, old_refresh)
    assert old.expires_at <= now_kst() + timedelta(seconds=30)  # 옛 리프레시는 곧 만료
    # 같은 옛 리프레시로 동시에 온 요청도 통과 (회전 직후 30초 허용)
    from fastapi.testclient import TestClient
    from app.main import app
    racer = TestClient(app)
    racer.cookies.set("u_refresh", old_refresh, path="/api")
    assert racer.post("/api/user/auth/me").status_code == 200
    for t in db.query(Token).filter_by(revoked_at=None):
        t.expires_at -= timedelta(hours=25)  # 둘 다 만료
    db.commit()
    assert c.post("/api/user/auth/me").status_code == 401


def test_logout_revokes(db):
    c = client_for(db, "learner")
    assert c.post("/api/user/auth/logout").status_code == 200
    assert c.post("/api/user/auth/me").status_code == 401


def test_profile_and_password(db):
    c = client_for(db, "learner")
    make_user(db, "other")
    assert c.post("/api/user/me/update", json={"display_name": "새이름", "email": "OTHER@ex.com"}).status_code == 409
    r = c.post("/api/user/me/update", json={"display_name": " 새 ", "email": "n@ex.com"})
    assert r.status_code == 400 and r.json()["field"] == "display_name"  # T11: 표시 이름 2자 이상
    r = c.post("/api/user/me/update", json={"display_name": "새이름", "email": "n@ex.com", "phone": "010-1234-5678"})
    assert r.json()["phone"] == "01012345678"
    r = c.post("/api/user/me/password", json={"current_password": "wrong-password", "new_password": "new-password-99", "password_confirm": "new-password-99"})
    assert r.status_code == 400 and r.json()["field"] == "current_password"
    r = c.post("/api/user/me/password", json={"current_password": PW, "new_password": "new-password-99", "password_confirm": "new-password-99"})
    assert r.status_code == 200
