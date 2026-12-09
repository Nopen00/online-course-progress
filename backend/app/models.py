"""앱 DB(edu_app) 테이블. 날짜·시간은 KST naive DATETIME(초)."""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

ROLES = ("SUPER", "MIDDLE", "GENERAL", "USER")  # 최고 / 중간 / 일반 관리자 / 사용자
ROLE_RANK = {"SUPER": 3, "MIDDLE": 2, "GENERAL": 1, "USER": 0}
ACTIONS = ("view", "create", "update", "download", "apply")
STAGES = ("START", "MIDPOINT", "COMPLETE")


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    login_id: Mapped[str] = mapped_column(String(20), unique=True)  # 소문자 저장
    display_name: Mapped[str] = mapped_column(String(50))
    email: Mapped[str] = mapped_column(String(254))
    email_key: Mapped[str] = mapped_column(String(254), unique=True)  # 소문자, 대소문자 무시 고유
    phone: Mapped[str | None] = mapped_column(String(11))
    password: Mapped[str] = mapped_column(String(128))  # 구술: 해시 없음, 응답·로그 비노출
    role: Mapped[str] = mapped_column(String(10))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    signup_source: Mapped[str] = mapped_column(String(10))  # SELF / ADMIN / SEED
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)  # T03 소프트 딜리트(행은 남기고 목록·로그인에서 제외)


class Token(Base):
    __tablename__ = "auth_tokens"
    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))  # access / refresh
    side: Mapped[str] = mapped_column(String(10))  # user / admin
    created_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)


class Menu(Base):
    __tablename__ = "menus"
    code: Mapped[str] = mapped_column(String(30), primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    side: Mapped[str] = mapped_column(String(10))
    sort_order: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class RolePermission(Base):
    __tablename__ = "role_permissions"
    role: Mapped[str] = mapped_column(String(10), primary_key=True)
    menu_code: Mapped[str] = mapped_column(ForeignKey("menus.code"), primary_key=True)
    action: Mapped[str] = mapped_column(String(10), primary_key=True)


class Delegation(Base):
    __tablename__ = "delegations"
    __table_args__ = (UniqueConstraint("grantee_id", "sub_role", "menu_code", "action"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    grantee_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    sub_role: Mapped[str] = mapped_column(String(10))
    menu_code: Mapped[str] = mapped_column(ForeignKey("menus.code"))
    action: Mapped[str] = mapped_column(String(10))
    is_valid: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime)


class PermissionHistory(Base):
    __tablename__ = "permission_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    target: Mapped[str] = mapped_column(String(60))  # 역할 또는 "위임:<login_id>/<role>" 또는 "메뉴"
    menu_code: Mapped[str] = mapped_column(String(30))
    action: Mapped[str] = mapped_column(String(10))
    change: Mapped[str] = mapped_column(String(20))  # GRANT / REVOKE / MENU_ON / MENU_OFF ...
    changed_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    changed_at: Mapped[datetime] = mapped_column(DateTime)


class MemberHistory(Base):
    __tablename__ = "member_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(20))
    detail: Mapped[str] = mapped_column(String(255))
    at: Mapped[datetime] = mapped_column(DateTime)


class Upload(Base):
    __tablename__ = "uploads"
    id: Mapped[int] = mapped_column(primary_key=True)
    result_type: Mapped[str] = mapped_column(String(30))
    pin_name: Mapped[str] = mapped_column(String(100))
    file_name: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(10))  # PREVIEW / INVALID / APPLIED / SAME / REPLACED
    period_start: Mapped[datetime | None] = mapped_column(DateTime)
    period_end: Mapped[datetime | None] = mapped_column(DateTime)
    as_of_at: Mapped[datetime | None] = mapped_column(DateTime)
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    content_key: Mapped[str | None] = mapped_column(String(64))  # 행 내용 해시(같은 내용 판정)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime)


class UploadError(Base):
    __tablename__ = "upload_errors"
    id: Mapped[int] = mapped_column(primary_key=True)
    upload_id: Mapped[int] = mapped_column(ForeignKey("uploads.id", ondelete="CASCADE"), index=True)
    row_no: Mapped[int | None] = mapped_column(Integer)
    field: Mapped[str | None] = mapped_column(String(50))
    reason: Mapped[str] = mapped_column(String(255))


class CurrentResult(Base):
    """현재 결과 = Pin + 결과 종류 + 등록 기간 단위로 1건."""
    __tablename__ = "current_results"
    __table_args__ = (UniqueConstraint("pin_name", "result_type", "period_start", "period_end"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    pin_name: Mapped[str] = mapped_column(String(100))
    result_type: Mapped[str] = mapped_column(String(30))
    period_start: Mapped[datetime] = mapped_column(DateTime)
    period_end: Mapped[datetime] = mapped_column(DateTime)
    upload_id: Mapped[int] = mapped_column(ForeignKey("uploads.id"))
    file_name: Mapped[str] = mapped_column(String(255))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime)


class ProgressRow(Base):
    __tablename__ = "progress_rows"
    __table_args__ = (UniqueConstraint("current_id", "course_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    current_id: Mapped[int] = mapped_column(ForeignKey("current_results.id", ondelete="CASCADE"), index=True)
    period_start: Mapped[datetime] = mapped_column(DateTime)
    period_end: Mapped[datetime] = mapped_column(DateTime)
    as_of_at: Mapped[datetime] = mapped_column(DateTime)
    category_id: Mapped[str] = mapped_column(String(20))
    category_name: Mapped[str] = mapped_column(String(100))
    course_id: Mapped[str] = mapped_column(String(20))
    course_name: Mapped[str] = mapped_column(String(200))
    enrolled_count: Mapped[int] = mapped_column(Integer)
    started_count: Mapped[int] = mapped_column(Integer)
    midpoint_count: Mapped[int] = mapped_column(Integer)
    completed_count: Mapped[int] = mapped_column(Integer)
    completion_rate_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))


class InspectionRequest(Base):
    __tablename__ = "inspection_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    course_id: Mapped[str] = mapped_column(String(20))
    stage: Mapped[str] = mapped_column(String(10))
    reason: Mapped[str] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(10))  # 접수 / 검토 중 / 완료 / 보류
    handler_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    handled_at: Mapped[datetime | None] = mapped_column(DateTime)
    handle_reason: Mapped[str | None] = mapped_column(String(1000))
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class Memo(Base):
    __tablename__ = "memos"
    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[str] = mapped_column(String(20), index=True)
    stage: Mapped[str] = mapped_column(String(10))
    content: Mapped[str] = mapped_column(Text)
    assignee_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(10))  # 접수 / 진행 중 / 완료
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class SavedFilter(Base):
    __tablename__ = "saved_filters"
    __table_args__ = (UniqueConstraint("user_id", "name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(50))
    conditions: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime)
