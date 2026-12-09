"""입력 형식 (T11 등). 형식 오류는 errors.py에서 400 + field 로 바뀐다."""
import re
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator
from pydantic_core import PydanticCustomError

from app.models import ROLES



def Text(n: int):
    """앞뒤 공백을 먼저 지우고 1~n자 검사 (공백만 입력하면 400)."""
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=n)]


def _err(code: str, msg: str):
    return PydanticCustomError(code, msg)


def _login_id(v: str) -> str:
    v = v.strip().lower()
    if not re.fullmatch(r"[a-z0-9_]{4,20}", v):
        raise _err("INVALID_LOGIN_ID", "아이디는 영문 소문자·숫자·밑줄 4~20자입니다.")
    return v


def _name(v: str) -> str:
    v = v.strip()
    if not 2 <= len(v) <= 50:  # T11: 2자 이상
        raise _err("INVALID_NAME", "표시 이름은 2~50자입니다.")
    return v


def _email(v: str) -> str:
    v = v.strip()
    if len(v) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
        raise _err("INVALID_EMAIL", "이메일 형식이 올바르지 않습니다.")
    return v


def _phone(v: str | None) -> str | None:
    if v is None:
        return None
    v = re.sub(r"[\s-]", "", v)
    if v == "":
        return None
    if not re.fullmatch(r"\d{10,11}", v):
        raise _err("INVALID_PHONE", "휴대전화는 숫자 10~11자리입니다.")
    return v


def _password(v: str) -> str:
    if not 12 <= len(v) <= 128:
        raise _err("INVALID_PASSWORD", "비밀번호는 12~128자입니다.")
    return v


LoginId = Annotated[str, AfterValidator(_login_id)]
Name = Annotated[str, AfterValidator(_name)]
Email = Annotated[str, AfterValidator(_email)]
Phone = Annotated[str | None, AfterValidator(_phone)]
Password = Annotated[str, AfterValidator(_password)]


class _Confirm(BaseModel):
    @model_validator(mode="after")
    def _match(self):
        pw = getattr(self, "password", None) or getattr(self, "new_password", None)
        if pw != self.password_confirm:
            raise _err("PASSWORD_MISMATCH", "비밀번호 확인이 일치하지 않습니다.")
        return self


class SignupIn(_Confirm):
    login_id: LoginId
    display_name: Name
    email: Email
    phone: Phone = None
    password: Password
    password_confirm: str


class MemberCreateIn(SignupIn):
    pass


class LoginIn(BaseModel):
    login_id: str = Field(max_length=50)
    password: str = Field(max_length=128)


class ProfileIn(BaseModel):
    display_name: Name
    email: Email
    phone: Phone = None


class PasswordChangeIn(_Confirm):
    current_password: str = Field(max_length=128)
    new_password: Password
    password_confirm: str


def _role(v: str) -> str:
    if v not in ROLES:
        raise _err("INVALID_ROLE", "역할 값이 올바르지 않습니다.")
    return v


Role = Annotated[str, AfterValidator(_role)]


class RoleIn(BaseModel):
    role: Role
