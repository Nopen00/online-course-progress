"""점검 요청(사용자) / 조치 요청 관리(관리자, T10) / 운영 메모(T04) / 조회 조건 저장(T12)."""
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db import get_db, get_raw
from app.errors import AppError
from app.kst import fmt, now_kst
from app.models import InspectionRequest, Memo, SavedFilter, User
from app.perms import Page, paged, require_permission
from app.raw_models import RawCourse
from app.schemas import Text

user_r = APIRouter(prefix="/api/user", tags=["사용자 점검 요청·조회 조건"])
admin_r = APIRouter(prefix="/api/admin", tags=["관리자 조치 요청·운영 메모"])

Stage = Literal["START", "MIDPOINT", "COMPLETE"]
TRANSITIONS = {("접수", "검토 중"), ("검토 중", "완료"), ("검토 중", "보류"), ("보류", "검토 중")}
NEED_REASON = {"완료", "보류"}
MEMO_STATUS = Literal["접수", "진행 중", "완료"]


class RequestIn(BaseModel):
    course_id: str
    stage: Stage
    reason: Text(1000)


class IdIn(BaseModel):
    id: int


class TransitionIn(IdIn):
    version: int
    to: Literal["접수", "검토 중", "완료", "보류"]
    reason: str | None = Field(None, max_length=1000)


class RequestEditIn(IdIn):
    version: int
    stage: Stage
    reason: Text(1000)


class VersionIn(IdIn):
    version: int


class ActionQuery(Page):
    status: str | None = None
    course_id: str | None = None


class MemoIn(BaseModel):
    course_id: str
    stage: Stage
    content: Text(2000)
    assignee_id: int
    status: MEMO_STATUS = "접수"


class MemoUpdateIn(IdIn):
    content: Text(2000)
    assignee_id: int
    status: MEMO_STATUS


class MemoQuery(Page):
    course_id: str | None = None
    status: str | None = None


class FilterIn(BaseModel):
    name: Text(50)
    conditions: dict[str, str | int | None]


def _course(raw: Session, course_id: str) -> None:
    if not raw.get(RawCourse, course_id):
        raise AppError(400, "INVALID_COURSE", "강좌 기준 목록에 없는 강좌입니다.", "course_id")


def _names(db: Session) -> dict:
    return dict(db.execute(select(User.id, User.display_name)).all())


def request_out(q: InspectionRequest, names: dict) -> dict:
    return {"id": q.id, "course_id": q.course_id, "stage": q.stage, "reason": q.reason, "status": q.status,
            "requester": names.get(q.user_id), "handler": names.get(q.handler_id), "handled_at": fmt(q.handled_at),
            "handle_reason": q.handle_reason, "version": q.version, "created_at": fmt(q.created_at)}


# ---- 사용자: 점검 요청 (접수 상태일 때만 본인이 수정·취소, T10) ----
@user_r.post("/requests/create", status_code=201)
def create_request(body: RequestIn, user: User = Depends(require_permission("requests", "create", side="user")),
                   db: Session = Depends(get_db), raw: Session = Depends(get_raw)):
    _course(raw, body.course_id)
    q = InspectionRequest(user_id=user.id, course_id=body.course_id, stage=body.stage, reason=body.reason.strip(),
                          status="접수", version=1, created_at=now_kst())
    db.add(q)
    db.commit()
    return request_out(q, _names(db))


@user_r.post("/requests/list")
def my_requests(body: Page, user: User = Depends(require_permission("requests", side="user")), db: Session = Depends(get_db)):
    names = _names(db)
    q = select(InspectionRequest).where(InspectionRequest.user_id == user.id).order_by(InspectionRequest.id.desc())
    return paged(db, q, body, lambda x: request_out(x, names))


@user_r.post("/requests/detail")
def my_request(body: IdIn, user: User = Depends(require_permission("requests", side="user")), db: Session = Depends(get_db)):
    q = db.get(InspectionRequest, body.id)
    if not q or q.user_id != user.id:  # 남의 요청은 존재 여부도 숨김
        raise AppError(404, "NOT_FOUND", "요청을 찾을 수 없습니다.")
    return request_out(q, _names(db))


def _edit_mine(db: Session, user: User, req_id: int, version: int, values: dict) -> dict:
    q = db.get(InspectionRequest, req_id)
    if not q or q.user_id != user.id:
        raise AppError(404, "NOT_FOUND", "요청을 찾을 수 없습니다.")
    done = db.execute(update(InspectionRequest).where(
        InspectionRequest.id == q.id, InspectionRequest.status == "접수", InspectionRequest.version == version)
        .values(**values, version=version + 1))
    if done.rowcount != 1:
        db.rollback()
        db.refresh(q)
        raise AppError(409, "NOT_EDITABLE", f"현재 상태 '{q.status}'에서는 수정·취소할 수 없습니다. 새로고침 후 확인하세요.", "version")
    db.commit()
    db.refresh(q)
    return request_out(q, _names(db))


@user_r.post("/requests/update")
def update_my_request(body: RequestEditIn, user: User = Depends(require_permission("requests", side="user")), db: Session = Depends(get_db)):
    return _edit_mine(db, user, body.id, body.version, {"stage": body.stage, "reason": body.reason})


@user_r.post("/requests/cancel")
def cancel_my_request(body: VersionIn, user: User = Depends(require_permission("requests", side="user")), db: Session = Depends(get_db)):
    return _edit_mine(db, user, body.id, body.version, {"status": "취소"})


# ---- 사용자: 조회 조건 저장 (대시보드·목록 필터, T12) ----
@user_r.post("/filters/list")
def list_filters(user: User = Depends(require_permission("dashboard", side="user")), db: Session = Depends(get_db)):
    return [{"id": f.id, "name": f.name, "conditions": f.conditions, "created_at": fmt(f.created_at)}
            for f in db.scalars(select(SavedFilter).where(SavedFilter.user_id == user.id).order_by(SavedFilter.name))]


@user_r.post("/filters/save")
def save_filter(body: FilterIn, user: User = Depends(require_permission("dashboard", side="user")), db: Session = Depends(get_db)):
    allowed = {"current_id", "category_id", "course_id", "q", "sort", "order"}
    bad = set(body.conditions) - allowed
    if bad:
        raise AppError(400, "INVALID_FILTER", f"저장할 수 없는 조건입니다: {', '.join(sorted(bad))}", "conditions")
    f = db.scalar(select(SavedFilter).where(SavedFilter.user_id == user.id, SavedFilter.name == body.name.strip()))
    if not f:
        f = SavedFilter(user_id=user.id, name=body.name.strip(), created_at=now_kst())
        db.add(f)
    f.conditions = body.conditions
    db.commit()
    return {"id": f.id, "name": f.name, "conditions": f.conditions}


@user_r.post("/filters/delete")
def delete_filter(body: IdIn, user: User = Depends(require_permission("dashboard", side="user")), db: Session = Depends(get_db)):
    f = db.get(SavedFilter, body.id)
    if not f or f.user_id != user.id:
        raise AppError(404, "NOT_FOUND", "저장된 조건을 찾을 수 없습니다.")
    db.delete(f)
    db.commit()
    return {"ok": True}


# ---- 관리자: 조치 요청 관리 ----
@admin_r.post("/actions/list")
def list_actions(body: ActionQuery, _: User = Depends(require_permission("actions")), db: Session = Depends(get_db)):
    names = _names(db)
    q = select(InspectionRequest).order_by(InspectionRequest.id.desc())
    if body.status:
        q = q.where(InspectionRequest.status == body.status)
    if body.course_id:
        q = q.where(InspectionRequest.course_id == body.course_id)
    return paged(db, q, body, lambda x: request_out(x, names))


@admin_r.post("/actions/transition")
def transition(body: TransitionIn, actor: User = Depends(require_permission("actions", "update")), db: Session = Depends(get_db)):
    q = db.get(InspectionRequest, body.id)
    if not q:
        raise AppError(404, "NOT_FOUND", "요청을 찾을 수 없습니다.")
    if (q.status, body.to) not in TRANSITIONS:
        raise AppError(409, "INVALID_TRANSITION", f"'{q.status}'에서 '{body.to}'(으)로 바꿀 수 없습니다.", "to")
    reason = (body.reason or "").strip() or None
    if body.to in NEED_REASON and not reason:
        raise AppError(400, "REASON_REQUIRED", "완료·보류는 처리 사유가 필요합니다.", "reason")
    done = db.execute(update(InspectionRequest).where(InspectionRequest.id == q.id, InspectionRequest.version == body.version).values(
        status=body.to, handler_id=actor.id, handled_at=now_kst(), handle_reason=reason, version=body.version + 1))
    if done.rowcount != 1:
        db.rollback()
        raise AppError(409, "VERSION_CONFLICT", "다른 관리자가 먼저 처리했습니다. 새로고침 후 다시 시도하세요.", "version")
    db.commit()
    db.refresh(q)
    return request_out(q, _names(db))


# ---- 관리자: 운영 메모 (담당자 1명, T04) ----
def memo_out(m: Memo, names: dict) -> dict:
    return {"id": m.id, "course_id": m.course_id, "stage": m.stage, "content": m.content, "status": m.status,
            "assignee_id": m.assignee_id, "assignee": names.get(m.assignee_id), "created_by": names.get(m.created_by),
            "created_at": fmt(m.created_at), "updated_at": fmt(m.updated_at)}


def _assignee(db: Session, user_id: int) -> None:
    u = db.get(User, user_id)
    if not u or u.role == "USER" or not u.is_active:
        raise AppError(400, "INVALID_ASSIGNEE", "담당자는 활성 관리자 중에서 골라야 합니다.", "assignee_id")


@admin_r.post("/memos/list")
def list_memos(body: MemoQuery, _: User = Depends(require_permission("memos")), db: Session = Depends(get_db)):
    names = _names(db)
    q = select(Memo).order_by(Memo.id.desc())
    if body.course_id:
        q = q.where(Memo.course_id == body.course_id)
    if body.status:
        q = q.where(Memo.status == body.status)
    return paged(db, q, body, lambda m: memo_out(m, names))


@admin_r.post("/memos/create", status_code=201)
def create_memo(body: MemoIn, actor: User = Depends(require_permission("memos", "create")),
                db: Session = Depends(get_db), raw: Session = Depends(get_raw)):
    _course(raw, body.course_id)
    _assignee(db, body.assignee_id)
    now = now_kst()
    m = Memo(course_id=body.course_id, stage=body.stage, content=body.content.strip(), assignee_id=body.assignee_id,
             status=body.status, created_by=actor.id, created_at=now, updated_at=now)
    db.add(m)
    db.commit()
    return memo_out(m, _names(db))


@admin_r.post("/memos/update")
def update_memo(body: MemoUpdateIn, _: User = Depends(require_permission("memos", "update")), db: Session = Depends(get_db)):
    m = db.get(Memo, body.id)
    if not m:
        raise AppError(404, "NOT_FOUND", "메모를 찾을 수 없습니다.")
    _assignee(db, body.assignee_id)
    m.content, m.assignee_id, m.status, m.updated_at = body.content.strip(), body.assignee_id, body.status, now_kst()
    db.commit()
    return memo_out(m, _names(db))
