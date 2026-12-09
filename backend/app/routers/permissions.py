"""메뉴·권한·위임 관리 + 권한 변경 이력. 위임 설정은 최고관리자만."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.kst import fmt, now_kst
from app.models import ACTIONS, ROLE_RANK, Delegation, Menu, PermissionHistory, RolePermission, User
from app.perms import Page, delegated, forbidden, paged, require_permission
from app.schemas import Role, Text

r = APIRouter(prefix="/api/admin", tags=["관리자 권한·메뉴 관리"])
DELEGATION_ACTIONS = ACTIONS + ("menu",)  # menu = 메뉴 이름·순서·활성 관리 범위


class MenuIn(BaseModel):
    code: str
    name: Text(50)
    sort_order: int = Field(ge=0, le=999)
    is_active: bool


class PermIn(BaseModel):
    role: Role
    menu_code: str
    action: str
    granted: bool


class DelegationIn(BaseModel):
    grantee_id: int
    sub_role: Role
    menu_code: str
    action: str
    is_valid: bool = True


def _history(db: Session, actor: User, target: str, menu: str, action: str, change: str) -> None:
    db.add(PermissionHistory(target=target, menu_code=menu, action=action, change=change, changed_by=actor.id, changed_at=now_kst()))


def _menu(db: Session, code: str) -> Menu:
    m = db.get(Menu, code)
    if not m:
        raise AppError(400, "INVALID_MENU", "메뉴가 없습니다.", "menu_code")
    return m


@r.post("/menus/list")
def list_menus(_: User = Depends(require_permission("permissions")), db: Session = Depends(get_db)):
    return [{"code": m.code, "name": m.name, "side": m.side, "sort_order": m.sort_order, "is_active": m.is_active}
            for m in db.scalars(select(Menu).order_by(Menu.side, Menu.sort_order))]


@r.post("/menus/update")
def update_menu(body: MenuIn, actor: User = Depends(require_permission("permissions", "update")), db: Session = Depends(get_db)):
    m = _menu(db, body.code)
    if actor.role != "SUPER" and not db.scalar(select(Delegation.id).where(
            Delegation.grantee_id == actor.id, Delegation.menu_code == m.code, Delegation.action == "menu", Delegation.is_valid.is_(True))):
        raise forbidden("메뉴 관리 위임 범위 밖입니다.")
    if m.is_active != body.is_active:
        _history(db, actor, "메뉴", m.code, "-", "MENU_ON" if body.is_active else "MENU_OFF")
    m.name, m.sort_order, m.is_active = body.name.strip(), body.sort_order, body.is_active
    db.commit()
    return {"ok": True}


@r.post("/permissions/list")
def list_permissions(_: User = Depends(require_permission("permissions")), db: Session = Depends(get_db)):
    return [{"role": p.role, "menu_code": p.menu_code, "action": p.action} for p in db.scalars(select(RolePermission))]


@r.post("/permissions/set")
def set_permission(body: PermIn, actor: User = Depends(require_permission("permissions", "update")), db: Session = Depends(get_db)):
    _menu(db, body.menu_code)
    if body.action not in ACTIONS:
        raise AppError(400, "INVALID_ACTION", "기능 값이 올바르지 않습니다.", "action")
    if body.role in ("SUPER", "USER"):  # T02: 권한 표는 중간·일반 관리자만
        raise AppError(400, "INVALID_ROLE", "권한은 중간·일반 관리자에게만 부여합니다.", "role")
    if not delegated(db, actor, body.role, body.menu_code, body.action):
        raise forbidden("위임 범위 밖의 권한입니다.")
    current = db.get(RolePermission, (body.role, body.menu_code, body.action))
    if body.granted and not current:
        db.add(RolePermission(role=body.role, menu_code=body.menu_code, action=body.action))
        _history(db, actor, body.role, body.menu_code, body.action, "GRANT")
    elif not body.granted and current:
        db.delete(current)
        _history(db, actor, body.role, body.menu_code, body.action, "REVOKE")
    db.commit()
    return {"ok": True}


@r.post("/delegations/list")
def list_delegations(_: User = Depends(require_permission("permissions")), db: Session = Depends(get_db)):
    names = dict(db.execute(select(User.id, User.login_id)).all())
    return [{"id": d.id, "grantee_id": d.grantee_id, "grantee": names.get(d.grantee_id), "sub_role": d.sub_role,
             "menu_code": d.menu_code, "action": d.action, "is_valid": d.is_valid, "created_at": fmt(d.created_at)}
            for d in db.scalars(select(Delegation).order_by(Delegation.id))]


@r.post("/delegations/save")
def save_delegation(body: DelegationIn, actor: User = Depends(require_permission("permissions", "update")), db: Session = Depends(get_db)):
    if actor.role != "SUPER":
        raise forbidden("위임 범위는 최고관리자만 설정합니다.")
    _menu(db, body.menu_code)
    grantee = db.get(User, body.grantee_id)
    if not grantee or grantee.role not in ("MIDDLE", "GENERAL"):
        raise AppError(400, "INVALID_GRANTEE", "위임받는 사람은 중간·일반 관리자여야 합니다.", "grantee_id")
    if ROLE_RANK[body.sub_role] >= ROLE_RANK[grantee.role]:
        raise AppError(400, "INVALID_SUB_ROLE", "위임받는 관리자보다 낮은 역할만 지정할 수 있습니다.", "sub_role")
    if body.sub_role == "USER" and body.menu_code != "members":  # T02: 사용자 역할 위임은 회원 계정 관리에만 의미가 있다
        raise AppError(400, "INVALID_SUB_ROLE", "사용자 역할은 회원 관리 위임에만 지정할 수 있습니다. 사용자 화면은 권한 관리 대상이 아닙니다.", "sub_role")
    if body.action not in DELEGATION_ACTIONS:
        raise AppError(400, "INVALID_ACTION", "기능 값이 올바르지 않습니다.", "action")
    d = db.scalar(select(Delegation).where(Delegation.grantee_id == grantee.id, Delegation.sub_role == body.sub_role,
                                           Delegation.menu_code == body.menu_code, Delegation.action == body.action))
    if not d:
        d = Delegation(grantee_id=grantee.id, sub_role=body.sub_role, menu_code=body.menu_code, action=body.action,
                       created_by=actor.id, created_at=now_kst())
        db.add(d)
    d.is_valid = body.is_valid
    _history(db, actor, f"위임:{grantee.login_id}/{body.sub_role}", body.menu_code, body.action,
             "DELEGATE" if body.is_valid else "UNDELEGATE")
    db.commit()
    return {"ok": True}


@r.post("/permissions/history")
def permission_history(body: Page, _: User = Depends(require_permission("permissions")), db: Session = Depends(get_db)):
    names = dict(db.execute(select(User.id, User.login_id)).all())
    return paged(db, select(PermissionHistory).order_by(PermissionHistory.id.desc()), body, lambda h: {
        "target": h.target, "menu_code": h.menu_code, "action": h.action, "change": h.change,
        "changed_by": names.get(h.changed_by), "changed_at": fmt(h.changed_at)})
