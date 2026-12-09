from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import update
from sqlalchemy.orm import Session

from app import auth
from app.db import get_db
from app.errors import AppError
from app.kst import now_kst
from app.models import Token, User
from app.schemas import LoginIn, PasswordChangeIn, ProfileIn, SignupIn
from app.users import check_unique, create_user, user_out


def build(side: str) -> APIRouter:
    r = APIRouter(prefix=f"/api/{side}", tags=[f"{side} 인증·내 정보"])
    current = auth.current_user if side == "user" else auth.current_admin

    @r.post("/auth/login")
    def login(body: LoginIn, response: Response, db: Session = Depends(get_db)):
        return user_out(auth.login(db, response, side, body.login_id, body.password))

    @r.post("/auth/logout")
    def logout(request: Request, response: Response, db: Session = Depends(get_db)):
        a, rf = auth.cookie_names(side)
        values = [v for v in (request.cookies.get(a), request.cookies.get(rf)) if v]
        if values:
            db.execute(update(Token).where(Token.token.in_(values)).values(revoked_at=now_kst()))
            db.commit()
        auth.clear_cookies(response, side)
        return {"ok": True}

    @r.post("/auth/me")
    def me(user: User = Depends(current)):
        return user_out(user)

    @r.post("/me/update")
    def update_me(body: ProfileIn, user: User = Depends(current), db: Session = Depends(get_db)):
        check_unique(db, None, body.email, exclude_id=user.id)
        user.display_name, user.email, user.email_key, user.phone = body.display_name, body.email, body.email.lower(), body.phone
        user.updated_at = now_kst()
        db.commit()
        return user_out(user)

    @r.post("/me/password")
    def change_password(body: PasswordChangeIn, user: User = Depends(current), db: Session = Depends(get_db)):
        if user.password != body.current_password:
            raise AppError(400, "WRONG_PASSWORD", "현재 비밀번호가 올바르지 않습니다.", "current_password")
        user.password, user.updated_at = body.new_password, now_kst()
        db.commit()
        return {"ok": True}

    if side == "user":
        @r.post("/auth/signup", status_code=201)
        def signup(body: SignupIn, db: Session = Depends(get_db)):
            return user_out(create_user(db, body, "USER", "SELF"))

    return r
