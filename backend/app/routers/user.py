"""사용자 분석 API: 기간 목록(T05), 대시보드, 강좌 목록·상세(T06), 기간 비교(T07·T08), 단계 이탈률 비교."""
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import current_user
from app.db import get_db, get_raw
from app.errors import AppError
from app.kst import fmt
from app.models import CurrentResult, Memo, ProgressRow, User
from app.perms import my_menus, require_permission
from app.raw_models import RawCourse, RawLearningEvent, RawLearningEventUpdate

r = APIRouter(prefix="/api/user", tags=["사용자 분석"])
NA = "계산 불가"


def pct(num: int, den: int) -> str | None:
    return str((Decimal(num) * 100 / Decimal(den)).quantize(Decimal("0.01"), ROUND_HALF_UP)) if den else None


class Scope(BaseModel):
    current_id: int | None = None  # 없으면 최근 업로드 기간(T05)
    category_id: str | None = None
    course_id: str | None = None


class CourseQuery(Scope):
    q: str | None = Field(None, max_length=100)
    sort: Literal["course_id", "course_name", "category_name", "enrolled_count", "started_count",
                  "midpoint_count", "completed_count", "completion_rate_pct"] = "course_id"
    order: Literal["asc", "desc"] = "asc"
    page: int = Field(1, ge=1)
    size: int = Field(20, ge=1, le=100)


class CompareIn(BaseModel):
    course_id: str
    current_a: int
    current_b: int


class DropoffIn(BaseModel):
    current_id: int | None = None
    course_a: str
    course_b: str


def periods(db: Session) -> list[dict]:
    asof = select(ProgressRow.current_id, func.max(ProgressRow.as_of_at).label("as_of_at")).group_by(ProgressRow.current_id).subquery()
    rows = db.execute(select(CurrentResult, asof.c.as_of_at).join(asof, asof.c.current_id == CurrentResult.id)
                      .order_by(CurrentResult.uploaded_at.desc(), CurrentResult.id.desc())).all()
    return [{"current_id": c.id, "pin_name": c.pin_name, "period_start": fmt(c.period_start), "period_end": fmt(c.period_end),
             "as_of_at": fmt(a), "uploaded_at": fmt(c.uploaded_at), "file_name": c.file_name,
             "label": f"[{c.pin_name}] {fmt(c.period_start)[:10]} ~ {fmt(c.period_end)[:10]} (판정 {fmt(a)})"} for c, a in rows]


def resolve(db: Session, current_id: int | None) -> dict | None:
    ps = periods(db)
    if current_id is None:
        return ps[0] if ps else None
    for p in ps:
        if p["current_id"] == current_id:
            return p
    raise AppError(404, "NOT_FOUND", "선택한 기간의 결과가 없습니다.")


def rows_of(db: Session, current_id: int, category_id=None, course_id=None) -> list[ProgressRow]:
    q = select(ProgressRow).where(ProgressRow.current_id == current_id).order_by(ProgressRow.course_id)
    if category_id:
        q = q.where(ProgressRow.category_id == category_id)
    if course_id:
        q = q.where(ProgressRow.course_id == course_id)
    return list(db.scalars(q))


def counts(p: ProgressRow | None) -> dict:
    vals = {k: getattr(p, k) if p else 0 for k in ("enrolled_count", "started_count", "midpoint_count", "completed_count")}
    rate = str(p.completion_rate_pct) if p and p.completion_rate_pct is not None else None
    return {**vals, "completion_rate_pct": rate, "rate_label": rate if rate else NA}


@r.post("/menus/mine", tags=["사용자 인증·내 정보"])
def menus_mine(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return my_menus(db, user, "user")


@r.post("/meta")
def meta(_: User = Depends(require_permission("dashboard", side="user")), db: Session = Depends(get_db), raw: Session = Depends(get_raw)):
    courses = raw.execute(select(RawCourse.course_id, RawCourse.course_name, RawCourse.category_id, RawCourse.category_name)
                          .order_by(RawCourse.course_id)).all()
    cats = sorted({(c.category_id, c.category_name) for c in courses})
    return {"periods": periods(db), "categories": [{"category_id": i, "category_name": n} for i, n in cats],
            "courses": [dict(c._mapping) for c in courses], "virtual_data": True}


@r.post("/dashboard")
def dashboard(body: Scope, _: User = Depends(require_permission("dashboard", side="user")), db: Session = Depends(get_db)):
    period = resolve(db, body.current_id)
    if not period:
        return {"state": "NO_RESULT", "message": "반영된 결과가 없습니다."}
    rows = rows_of(db, period["current_id"], body.category_id, body.course_id)
    if not rows:
        return {"state": "NO_MATCH", "message": "조건에 맞는 데이터가 없습니다.", "period": period}
    total = {k: sum(getattr(p, k) for p in rows) for k in ("enrolled_count", "started_count", "midpoint_count", "completed_count")}
    rate = pct(total["completed_count"], total["enrolled_count"])
    return {"state": "OK", "period": period, "virtual_data": True,
            "kpi": {"completed_count": total["completed_count"], "enrolled_count": total["enrolled_count"],
                    "completion_rate_pct": rate, "rate_label": rate or NA},
            "course_rates": [{"course_id": p.course_id, "course_name": p.course_name, **counts(p)} for p in rows],
            "stages": [{"stage": "START", "label": "시작", "count": total["started_count"]},
                       {"stage": "MIDPOINT", "label": "중간", "count": total["midpoint_count"]},
                       {"stage": "COMPLETE", "label": "완료", "count": total["completed_count"]}]}


@r.post("/courses")
def courses(body: CourseQuery, _: User = Depends(require_permission("courses", side="user")),
            db: Session = Depends(get_db), raw: Session = Depends(get_raw)):
    period = resolve(db, body.current_id)
    by_id = {p.course_id: p for p in rows_of(db, period["current_id"])} if period else {}
    q = select(RawCourse).order_by(RawCourse.course_id)
    if body.category_id:
        q = q.where(RawCourse.category_id == body.category_id)
    if body.course_id:
        q = q.where(RawCourse.course_id == body.course_id)
    items = []
    for c in raw.scalars(q):
        if body.q and body.q.lower() not in f"{c.course_id} {c.course_name}".lower():
            continue
        items.append({"course_id": c.course_id, "course_name": c.course_name, "category_id": c.category_id,
                      "category_name": c.category_name, "has_result": c.course_id in by_id, **counts(by_id.get(c.course_id))})
    # ponytail: 강좌 기준 목록이 100개라 정렬·페이지를 메모리에서 처리. 수천 개가 되면 SQL로 옮긴다.
    key = body.sort
    if key == "completion_rate_pct":  # 계산 불가(None)는 항상 뒤로
        items.sort(key=lambda x: Decimal(x[key] or 0), reverse=body.order == "desc")
        items.sort(key=lambda x: x[key] is None)  # 안정 정렬: 순서 유지한 채 None만 뒤로
    else:
        items.sort(key=lambda x: x[key], reverse=body.order == "desc")
    start = (body.page - 1) * body.size
    return {"period": period, "total": len(items), "page": body.page, "size": body.size, "items": items[start:start + body.size],
            "state": "NO_RESULT" if not period else ("NO_MATCH" if not items else "OK")}


@r.post("/courses/detail")
def course_detail(body: Scope, _: User = Depends(require_permission("courses", side="user")),
                  db: Session = Depends(get_db), raw: Session = Depends(get_raw)):
    c = raw.get(RawCourse, body.course_id or "")
    if not c:
        raise AppError(404, "NOT_FOUND", "강좌를 찾을 수 없습니다.")
    period = resolve(db, body.current_id)
    rows = rows_of(db, period["current_id"], course_id=c.course_id) if period else []
    memos = db.scalars(select(Memo).where(Memo.course_id == c.course_id).order_by(Memo.id.desc())).all()
    return {"course_id": c.course_id, "course_name": c.course_name, "category_id": c.category_id,
            "category_name": c.category_name, "period": period, **counts(rows[0] if rows else None),
            "memos": [{"stage": m.stage, "content": m.content, "status": m.status} for m in memos]}


def last_observed(raw: Session):
    """T08: 적재된 학습 이벤트(갱신 파일 포함)의 가장 늦은 event_at."""
    times = [raw.scalar(select(func.max(m.event_at))) for m in (RawLearningEvent, RawLearningEventUpdate)]
    return max((t for t in times if t), default=None)


@r.post("/compare")
def compare(body: CompareIn, _: User = Depends(require_permission("compare", side="user")),
            db: Session = Depends(get_db), raw: Session = Depends(get_raw)):
    a, b = resolve(db, body.current_a), resolve(db, body.current_b)
    if a["current_id"] == b["current_id"]:
        raise AppError(400, "SAME_PERIOD", "서로 다른 두 기간을 고르세요.", "current_b")
    cur_a, cur_b = db.get(CurrentResult, a["current_id"]), db.get(CurrentResult, b["current_id"])
    if cur_a.period_end - cur_a.period_start != cur_b.period_end - cur_b.period_start:
        raise AppError(400, "PERIOD_LENGTH_MISMATCH", "같은 길이의 두 등록 기간만 비교할 수 있습니다.", "current_b")
    if cur_a.period_start > cur_b.period_start:
        (a, cur_a), (b, cur_b) = (b, cur_b), (a, cur_a)
    observed = last_observed(raw)
    out, diff_ok = [], True
    for p in (a, b):
        rows = rows_of(db, p["current_id"], course_id=body.course_id)
        note = None
        if not rows:
            note = "비교 기간 데이터 없음"
        elif observed and rows[0].as_of_at > observed:
            note = "관측 기간 부족"
        rate = str(rows[0].completion_rate_pct) if rows and rows[0].completion_rate_pct is not None else None
        diff_ok = diff_ok and note is None and rate is not None
        out.append({"period": p, "completion_rate_pct": rate, "note": note or (None if rate else NA)})
    diff = str(Decimal(out[1]["completion_rate_pct"]) - Decimal(out[0]["completion_rate_pct"])) if diff_ok else None
    return {"course_id": body.course_id, "last_observed_at": fmt(observed), "before": out[0], "after": out[1], "diff_pp": diff}


def dropoff_rates(p: ProgressRow | None) -> dict:
    if not p:
        return {"before_start": None, "before_midpoint": None, "before_complete": None}
    return {"before_start": pct(p.enrolled_count - p.started_count, p.enrolled_count),
            "before_midpoint": pct(p.started_count - p.midpoint_count, p.started_count),
            "before_complete": pct(p.midpoint_count - p.completed_count, p.midpoint_count)}


@r.post("/dropoff")
def dropoff(body: DropoffIn, _: User = Depends(require_permission("dropoff", side="user")), db: Session = Depends(get_db)):
    period = resolve(db, body.current_id)
    if not period:
        return {"state": "NO_RESULT", "message": "반영된 결과가 없습니다."}
    result = []
    for cid in (body.course_a, body.course_b):
        rows = rows_of(db, period["current_id"], course_id=cid)
        result.append({"course_id": cid, "course_name": rows[0].course_name if rows else None, **counts(rows[0] if rows else None),
                       **dropoff_rates(rows[0] if rows else None)})
    return {"state": "OK", "period": period, "courses": result}
