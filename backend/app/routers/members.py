"""관리자 회원 관리 (T03): 최고·중간 관리자가 위임 범위 안에서 수정·상태·역할 변경·소프트 딜리트, 마지막 최고관리자 409."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth import current_admin, revoke_user_tokens
from app.db import get_db
from app.errors import AppError
from app.kst import fmt, now_kst
from app.models import ROLE_RANK, MemberHistory, User
from app.perms import Page, delegated, forbidden, my_menus, paged, require_permission
from app.schemas import Email, MemberCreateIn, Name, Phone, Role
from app.users import check_unique, count_active_super, create_user, user_out

r = APIRouter(prefix="/api/admin", tags=["관리자 회원 관리"])


class MemberQuery(Page):
    q: str | None = None
    role: Role | None = None
    is_active: bool | None = None


class IdIn(BaseModel):
    id: int


class MemberUpdateIn(IdIn):
    display_name: Name
    email: Email
    phone: Phone = None


class StatusIn(IdIn):
    is_active: bool


class RoleChangeIn(IdIn):
    role: Role


def _target(db: Session, actor: User, member_id: int, action: str, lock: bool = False) -> User:
    if actor.role == "GENERAL":  # T03: 일반 관리자는 회원 수정·상태 변경·삭제 불가
        raise forbidden("일반 관리자는 회원 정보를 바꿀 수 없습니다.")
    q = select(User).where(User.id == member_id, User.deleted_at.is_(None))
    target = db.scalar(q.with_for_update() if lock else q)
    if not target:
        raise AppError(404, "NOT_FOUND", "회원을 찾을 수 없습니다.")
    if target.id == actor.id and actor.role != "SUPER":  # 최고관리자 본인 변경은 마지막 보호(409)로 막는다
        raise forbidden("본인 정보는 내 정보 화면에서 수정합니다.")
    if not delegated(db, actor, target.role, "members", action):
        raise forbidden("위임 범위 밖의 회원입니다.")
    return target


def _log(db: Session, target: User, actor: User, action: str, detail: str) -> None:
    db.add(MemberHistory(target_id=target.id, actor_id=actor.id, action=action, detail=detail, at=now_kst()))


def _guard_last_super(db: Session, target: User) -> None:
    if target.role != "SUPER" or not target.is_active:
        return
    db.execute(select(User.id).where(User.role == "SUPER", User.is_active.is_(True)).with_for_update()).all()
    if count_active_super(db) <= 1:
        raise AppError(409, "LAST_SUPER_ADMIN", "마지막 활성 최고관리자는 비활성화·삭제하거나 역할을 바꿀 수 없습니다.")


@r.post("/menus/mine", tags=["관리자 인증·내 정보"])
def menus_mine(user: User = Depends(current_admin), db: Session = Depends(get_db)):
    return my_menus(db, user, "admin")


@r.post("/members/list")
def list_members(body: MemberQuery, _: User = Depends(require_permission("members")), db: Session = Depends(get_db)):
    q = select(User).where(User.deleted_at.is_(None)).order_by(User.id.desc())
    if body.q:
        q = q.where(or_(User.login_id.contains(body.q.lower()), User.display_name.contains(body.q)))
    if body.role:
        q = q.where(User.role == body.role)
    if body.is_active is not None:
        q = q.where(User.is_active.is_(body.is_active))
    return paged(db, q, body, user_out)


@r.post("/members/detail")
def member_detail(body: IdIn, _: User = Depends(require_permission("members")), db: Session = Depends(get_db)):
    u = db.get(User, body.id)
    if not u or u.deleted_at:
        raise AppError(404, "NOT_FOUND", "회원을 찾을 수 없습니다.")
    history = db.scalars(select(MemberHistory).where(MemberHistory.target_id == u.id).order_by(MemberHistory.id.desc()).limit(50))
    names = dict(db.execute(select(User.id, User.login_id)).all())
    return {**user_out(u), "history": [{"action": h.action, "detail": h.detail, "actor": names.get(h.actor_id), "at": fmt(h.at)} for h in history]}


@r.post("/members/create", status_code=201)
def create_member(body: MemberCreateIn, actor: User = Depends(require_permission("members", "create")), db: Session = Depends(get_db)):
    if not delegated(db, actor, "USER", "members", "create"):
        raise forbidden("위임 범위 밖의 회원입니다.")
    u = create_user(db, body, "USER", "ADMIN")
    _log(db, u, actor, "CREATE", "관리자 등록")
    db.commit()
    return user_out(u)


@r.post("/members/update")
def update_member(body: MemberUpdateIn, actor: User = Depends(require_permission("members", "update")), db: Session = Depends(get_db)):
    t = _target(db, actor, body.id, "update")
    check_unique(db, None, body.email, exclude_id=t.id)
    t.display_name, t.email, t.email_key, t.phone, t.updated_at = body.display_name, body.email, body.email.lower(), body.phone, now_kst()
    _log(db, t, actor, "UPDATE", "기본 정보 수정")
    db.commit()
    return user_out(t)


@r.post("/members/status")
def set_status(body: StatusIn, actor: User = Depends(require_permission("members", "update")), db: Session = Depends(get_db)):
    t = _target(db, actor, body.id, "update", lock=True)
    if not body.is_active:
        _guard_last_super(db, t)
        revoke_user_tokens(db, t.id)
    t.is_active, t.updated_at = body.is_active, now_kst()
    _log(db, t, actor, "STATUS", "활성" if body.is_active else "비활성")
    db.commit()
    return user_out(t)


@r.post("/members/delete")
def delete_member(body: IdIn, actor: User = Depends(require_permission("members", "update")), db: Session = Depends(get_db)):
    """T03: 소프트 딜리트. 행·이력은 남기고 비활성 + deleted_at, 세션 폐기. 아이디·이메일은 재사용하지 않는다."""
    t = _target(db, actor, body.id, "update", lock=True)
    _guard_last_super(db, t)
    revoke_user_tokens(db, t.id)
    t.is_active, t.deleted_at = False, now_kst()
    t.updated_at = t.deleted_at
    _log(db, t, actor, "DELETE", "삭제(소프트 딜리트)")
    db.commit()
    return {"ok": True}


@r.post("/members/role")
def set_role(body: RoleChangeIn, actor: User = Depends(require_permission("members", "update")), db: Session = Depends(get_db)):
    t = _target(db, actor, body.id, "update", lock=True)
    if not delegated(db, actor, body.role, "members", "update"):
        raise forbidden("위임 범위 밖의 역할입니다.")
    if t.role != body.role:
        _guard_last_super(db, t)
        _log(db, t, actor, "ROLE", f"{t.role} → {body.role}")
        if (ROLE_RANK[t.role] > 0) != (ROLE_RANK[body.role] > 0):
            revoke_user_tokens(db, t.id)  # 사용자↔관리자 전환 시 기존 세션 폐기
        t.role, t.updated_at = body.role, now_kst()
    db.commit()
    return user_out(t)


@r.post("/admins")
def list_admins(_: User = Depends(current_admin), db: Session = Depends(get_db)):
    """운영 메모 담당자 선택용 활성 관리자 목록."""
    rows = db.scalars(select(User).where(User.role != "USER", User.is_active.is_(True)).order_by(User.login_id))
    return [{"id": u.id, "login_id": u.login_id, "display_name": u.display_name} for u in rows]
