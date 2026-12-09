"""회원 공통: 응답 변환, 생성(중복 409)."""
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import AppError
from app.kst import fmt, now_kst
from app.models import User


def user_out(u: User) -> dict:
    return {"id": u.id, "login_id": u.login_id, "display_name": u.display_name, "email": u.email,
            "phone": u.phone, "role": u.role, "is_active": u.is_active, "deleted_at": fmt(u.deleted_at), "signup_source": u.signup_source,
            "created_at": fmt(u.created_at)}


def check_unique(db: Session, login_id: str | None, email: str, exclude_id: int | None = None) -> None:
    if login_id and db.scalar(select(User.id).where(User.login_id == login_id)):
        raise AppError(409, "DUPLICATE_LOGIN_ID", "이미 사용 중인 아이디입니다.", "login_id")
    q = select(User.id).where(User.email_key == email.lower())
    if exclude_id:
        q = q.where(User.id != exclude_id)
    if db.scalar(q):
        raise AppError(409, "DUPLICATE_EMAIL", "이미 사용 중인 이메일입니다.", "email")


def create_user(db: Session, data, role: str, source: str) -> User:
    check_unique(db, data.login_id, data.email)
    now = now_kst()
    u = User(login_id=data.login_id, display_name=data.display_name, email=data.email, email_key=data.email.lower(),
             phone=data.phone, password=data.password, role=role, is_active=True, signup_source=source,
             created_at=now, updated_at=now)
    db.add(u)
    try:
        db.commit()
    except IntegrityError:  # 동시 가입 경합
        db.rollback()
        raise AppError(409, "DUPLICATE", "이미 사용 중인 아이디 또는 이메일입니다.")
    return u


def count_active_super(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(User).where(User.role == "SUPER", User.is_active.is_(True)))
