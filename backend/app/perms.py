"""require_permission(menu, action): 메뉴 활성 + 역할 권한을 매 요청 DB에서 확인(변경 즉시 적용)."""
from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import current_admin, current_user
from app.db import get_db
from app.errors import AppError
from app.models import ROLE_RANK, Delegation, Menu, RolePermission, User


def forbidden(msg: str = "권한이 없습니다.") -> AppError:
    return AppError(403, "FORBIDDEN", msg)


def has_permission(db: Session, user: User, menu: str, action: str) -> bool:
    if user.role == "SUPER":
        return True
    m = db.get(Menu, menu)
    return bool(m and m.is_active and db.get(RolePermission, (user.role, menu, action)))


def require_permission(menu: str, action: str = "view", side: str = "admin"):
    if side == "user":  # T02: 사용자 화면은 권한 관리 대상이 아니다. 사용자 역할 로그인만 확인
        return current_user
    current = current_admin

    def dep(user: User = Depends(current), db: Session = Depends(get_db)) -> User:
        if not has_permission(db, user, menu, action):
            raise forbidden()
        return user
    return dep


def delegated(db: Session, actor: User, sub_role: str, menu: str, action: str) -> bool:
    """위임 범위: 최고관리자는 전부, 그 외는 자기보다 낮은 역할에 대해 유효한 위임이 있을 때만."""
    if actor.role == "SUPER":
        return True
    if ROLE_RANK[sub_role] >= ROLE_RANK[actor.role]:
        return False
    return bool(db.scalar(select(Delegation.id).where(
        Delegation.grantee_id == actor.id, Delegation.sub_role == sub_role, Delegation.menu_code == menu,
        Delegation.action == action, Delegation.is_valid.is_(True))))


def my_menus(db: Session, user: User, side: str) -> list[dict]:
    if side == "user":
        from app.seed import USER_MENUS
        return USER_MENUS
    menus = db.scalars(select(Menu).where(Menu.side == side).order_by(Menu.sort_order)).all()
    out = []
    for m in menus:
        if user.role == "SUPER":
            actions = ["view", "create", "update", "download", "apply"]
        elif not m.is_active:
            continue
        else:
            actions = list(db.scalars(select(RolePermission.action).where(
                RolePermission.role == user.role, RolePermission.menu_code == m.code)))
        if "view" in actions:
            out.append({"code": m.code, "name": m.name, "actions": actions})
    return out


class Page(BaseModel):
    page: int = Field(1, ge=1)
    size: int = Field(20, ge=1, le=100)


def paged(db: Session, query, page: Page, convert) -> dict:
    from sqlalchemy import func
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    items = db.scalars(query.offset((page.page - 1) * page.size).limit(page.size)).all()
    return {"items": [convert(i) for i in items], "total": total, "page": page.page, "size": page.size}
