from app.models import User
from tests.conftest import client_for


def test_request_flow_and_transitions(db):
    u = client_for(db, "learner")
    other = client_for(db, "other")
    boss = client_for(db, "boss", "SUPER")
    assert u.post("/api/user/requests/create", json={"course_id": "C999", "stage": "START", "reason": "x"}).status_code == 400
    req = u.post("/api/user/requests/create", json={"course_id": "C001", "stage": "MIDPOINT", "reason": "중간 이탈 확인"}).json()
    assert req["status"] == "접수"
    assert other.post("/api/user/requests/detail", json={"id": req["id"]}).status_code == 404
    assert other.post("/api/user/requests/list", json={}).json()["total"] == 0
    t = lambda to, v, reason=None: boss.post("/api/admin/actions/transition", json={"id": req["id"], "version": v, "to": to, "reason": reason})
    assert t("완료", 1, "끝").status_code == 409  # 접수→완료 불가
    assert t("검토 중", 1).json()["version"] == 2
    assert t("보류", 1, "사유").json()["code"] == "VERSION_CONFLICT"  # 낡은 version
    assert t("보류", 2).status_code == 400  # 사유 필수
    assert t("보류", 2, "자료 부족").json()["status"] == "보류"
    assert t("검토 중", 3).status_code == 200
    done = t("완료", 4, "조치함").json()
    assert done["handler"] == "boss" and done["handle_reason"] == "조치함"
    assert u.post("/api/user/requests/detail", json={"id": req["id"]}).json()["status"] == "완료"


def test_memo_and_user_detail(db):
    boss = client_for(db, "boss", "SUPER")
    u = client_for(db, "learner")
    boss_id = db.query(User).filter_by(login_id="boss").one().id
    learner_id = db.query(User).filter_by(login_id="learner").one().id
    body = {"course_id": "C001", "stage": "COMPLETE", "content": "완료 단계 안내 메일 발송", "assignee_id": learner_id}
    assert boss.post("/api/admin/memos/create", json=body).status_code == 400  # 사용자는 담당자 불가
    m = boss.post("/api/admin/memos/create", json={**body, "assignee_id": boss_id}).json()
    boss.post("/api/admin/memos/update", json={"id": m["id"], "content": m["content"], "assignee_id": boss_id, "status": "진행 중"})
    memos = u.post("/api/user/courses/detail", json={"course_id": "C001"}).json()["memos"]
    assert memos == [{"stage": "COMPLETE", "content": "완료 단계 안내 메일 발송", "status": "진행 중"}]


def test_saved_filters(db):
    u = client_for(db, "learner")
    assert u.post("/api/user/filters/save", json={"name": "C001만", "conditions": {"course_id": "C001"}}).status_code == 200
    u.post("/api/user/filters/save", json={"name": "C001만", "conditions": {"course_id": "C002"}})
    items = u.post("/api/user/filters/list").json()
    assert len(items) == 1 and items[0]["conditions"] == {"course_id": "C002"}
    assert u.post("/api/user/filters/save", json={"name": "x", "conditions": {"evil": "1"}}).status_code == 400
    other = client_for(db, "other")
    assert other.post("/api/user/filters/delete", json={"id": items[0]["id"]}).status_code == 404


def test_user_edit_cancel_only_while_received(db):
    """T10: 접수 상태일 때만 본인이 수정·취소, 그 외 409. 남의 요청은 404."""
    u = client_for(db, "learner")
    other = client_for(db, "other")
    boss = client_for(db, "boss", "SUPER")
    mk = lambda: u.post("/api/user/requests/create", json={"course_id": "C001", "stage": "START", "reason": "확인"}).json()
    a, b = mk(), mk()
    assert other.post("/api/user/requests/update", json={"id": a["id"], "version": 1, "stage": "COMPLETE", "reason": "x"}).status_code == 404
    e = u.post("/api/user/requests/update", json={"id": a["id"], "version": 1, "stage": "COMPLETE", "reason": "  완료 단계 확인 "}).json()
    assert (e["stage"], e["reason"], e["version"]) == ("COMPLETE", "완료 단계 확인", 2)
    assert u.post("/api/user/requests/cancel", json={"id": a["id"], "version": 1}).status_code == 409  # 낡은 version
    assert u.post("/api/user/requests/cancel", json={"id": a["id"], "version": 2}).json()["status"] == "취소"
    assert boss.post("/api/admin/actions/transition", json={"id": a["id"], "version": 3, "to": "검토 중"}).status_code == 409
    boss.post("/api/admin/actions/transition", json={"id": b["id"], "version": 1, "to": "검토 중"})
    r = u.post("/api/user/requests/update", json={"id": b["id"], "version": 2, "stage": "START", "reason": "y"})
    assert r.status_code == 409 and r.json()["code"] == "NOT_EDITABLE"
