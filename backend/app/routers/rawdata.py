"""별도 데이터 관리: 원본 3개 파일 조회만 (T13 날짜 기준 열). 날짜는 화면에서 날짜로 받고 종료일 포함."""
import re
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_raw
from app.errors import AppError
from app.kst import fmt
from app.models import User
from app.perms import require_permission
from app.raw_models import RawCourse, RawEnrollment, RawLearningEvent

r = APIRouter(prefix="/api/admin", tags=["관리자 별도 데이터 관리"])

# 파일 → (모델, 날짜 열 후보(첫 번째가 기본), 일치 열, 부분 일치 열, 표시 열)
FILES = {
    "courses": (RawCourse, ["loaded_at"], ["course_id", "category_id", "required_stages"], ["course_name", "category_name"],
                ["course_id", "course_name", "category_id", "category_name", "required_stages"]),
    "enrollments": (RawEnrollment, ["enrolled_at"], ["enrollment_id", "learner_id", "course_id"], [],
                    ["enrollment_id", "learner_id", "course_id", "enrolled_at"]),
    "events": (RawLearningEvent, ["event_at", "updated_at"], ["event_id", "enrollment_id", "stage"], [],
               ["event_id", "enrollment_id", "stage", "event_at", "updated_at"]),
}


class RawQuery(BaseModel):
    file: Literal["courses", "enrollments", "events"]
    date_field: str | None = None
    date_from: str | None = None
    date_to: str | None = None
    filters: dict[str, str] = {}
    page: int = Field(1, ge=1)
    size: int = Field(20, ge=1, le=100)


def _date(v: str | None, field: str) -> datetime | None:
    if not v:
        return None
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            raise ValueError
        return datetime.strptime(v, "%Y-%m-%d")
    except ValueError:
        raise AppError(400, "INVALID_DATE", "날짜는 YYYY-MM-DD 형식이어야 합니다.", field)


@r.post("/raw/search")
def search(body: RawQuery, _: User = Depends(require_permission("rawdata")), raw: Session = Depends(get_raw)):
    model, date_cols, exact, partial, cols = FILES[body.file]
    date_field = body.date_field or date_cols[0]
    if date_field not in date_cols:
        raise AppError(400, "INVALID_DATE_FIELD", "날짜 기준 열이 올바르지 않습니다.", "date_field")
    start, end = _date(body.date_from, "date_from"), _date(body.date_to, "date_to")
    if start and end and start > end:
        raise AppError(400, "INVALID_RANGE", "시작일이 종료일보다 늦습니다.", "date_to")
    q = select(model)
    col = getattr(model, date_field)
    if start:
        q = q.where(col >= start)
    if end:
        q = q.where(col < end + timedelta(days=1))  # 종료일 포함 = 다음 날 00:00:00 미만
    for k, v in body.filters.items():
        if v.strip() == "":
            continue
        if k in exact:
            q = q.where(getattr(model, k) == v.strip())
        elif k in partial:
            q = q.where(getattr(model, k).contains(v.strip()))
        else:
            raise AppError(400, "INVALID_FILTER", f"조회할 수 없는 조건입니다: {k}", f"filters.{k}")
    total = raw.scalar(select(func.count()).select_from(q.subquery()))
    pk = model.__mapper__.primary_key[0]
    items = raw.scalars(q.order_by(pk).offset((body.page - 1) * body.size).limit(body.size)).all()
    return {"file": body.file, "date_field": date_field, "columns": cols, "total": total, "page": body.page, "size": body.size,
            "items": [{c: (fmt(getattr(i, c)) if isinstance(getattr(i, c), datetime) else getattr(i, c)) for c in cols} for i in items]}
