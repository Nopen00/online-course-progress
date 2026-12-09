"""액세스(8h, 요청마다 연장) + 리프레시(24h, 재발급 때 새로) 쿠키. 해시 없이 DB 저장(구술)."""
import secrets
from datetime import timedelta

from fastapi import Depends, Request, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.errors import AppError
from app.kst import now_kst
from app.models import ROLE_RANK, Token, User

ACCESS_TTL = timedelta(hours=8)
REFRESH_TTL = timedelta(hours=24)
REFRESH_GRACE = timedelta(seconds=30)


def cookie_names(side: str) -> tuple[str, str]:
    p = "u" if side == "user" else "a"
    return f"{p}_access", f"{p}_refresh"


def side_ok(side: str, role: str) -> bool:
    return (side == "admin") == (ROLE_RANK[role] > 0)


def issue(db: Session, response: Response, user: User, side: str) -> None:
    now = now_kst()
    names = cookie_names(side)
    for kind, ttl, name in (("access", ACCESS_TTL, names[0]), ("refresh", REFRESH_TTL, names[1])):
        tok = secrets.token_urlsafe(32)
        db.add(Token(token=tok, user_id=user.id, kind=kind, side=side, created_at=now, expires_at=now + ttl))
        response.set_cookie(name, tok, max_age=int(REFRESH_TTL.total_seconds()), httponly=True,
                            samesite="lax", secure=settings.cookie_secure, path="/api")


def clear_cookies(response: Response, side: str) -> None:
    for name in cookie_names(side):
        response.delete_cookie(name, path="/api")


def revoke_user_tokens(db: Session, user_id: int) -> None:
    db.execute(update(Token).where(Token.user_id == user_id, Token.revoked_at.is_(None)).values(revoked_at=now_kst()))


def _valid(db: Session, value: str | None, kind: str, side: str) -> Token | None:
    if not value:
        return None
    tok = db.get(Token, value)
    if tok and tok.kind == kind and tok.side == side and tok.revoked_at is None and tok.expires_at > now_kst():
        return tok
    return None


def _current(side: str):
    def dep(request: Request, response: Response, db: Session = Depends(get_db)) -> User:
        a_name, r_name = cookie_names(side)
        now = now_kst()
        tok = _valid(db, request.cookies.get(a_name), "access", side)
        if tok:
            tok.expires_at = now + ACCESS_TTL  # 마지막 활동 기준 연장 (액세스만)
        else:
            tok = _valid(db, request.cookies.get(r_name), "refresh", side)
            if not tok:
                raise AppError(401, "AUTH_REQUIRED", "로그인이 필요합니다.")
            # 리프레시는 한 번 쓰면 새로 발급하고 옛 것은 곧 만료. 같은 쿠키로 동시에 온 요청이 401이 되지 않게 잠깐 남긴다.
            tok.expires_at = min(tok.expires_at, now + REFRESH_GRACE)
        user = db.get(User, tok.user_id)
        if not user or not user.is_active:
            raise AppError(401, "AUTH_REQUIRED", "로그인이 필요합니다.")
        if tok.kind == "refresh":
            issue(db, response, user, side)
        db.commit()
        if not side_ok(side, user.role):
            raise AppError(403, "FORBIDDEN", "접근 권한이 없습니다.")
        request.state.token = tok.token
        return user
    return dep


current_user = _current("user")
current_admin = _current("admin")


def login(db: Session, response: Response, side: str, login_id: str, password: str) -> User:
    user = db.scalar(select(User).where(User.login_id == login_id.strip().lower()))
    if not user or not user.is_active or not secrets.compare_digest(user.password.encode(), password.encode()):
        raise AppError(401, "LOGIN_FAILED", "아이디 또는 비밀번호가 올바르지 않습니다.")
    if not side_ok(side, user.role):
        where = "관리자 페이지" if side == "user" else "사용자 페이지"
        raise AppError(403, "WRONG_SIDE", f"{where}에서 로그인하세요.")
    issue(db, response, user, side)
    db.commit()
    return user
