"""전처리 결과 관리: 미리보기 → 반영(한 트랜잭션) / 현재 결과 목록 / 오류 CSV (T01)."""
import csv
import io
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import excel
from app.config import settings
from app.db import get_db, get_raw
from app.errors import AppError
from app.kst import fmt, now_kst
from app.models import CurrentResult, ProgressRow, Upload, UploadError, User
from app.perms import Page, require_permission
from app.raw_models import RawCourse

r = APIRouter(prefix="/api/admin", tags=["관리자 전처리 결과 관리"])
RESULT_TYPES = ("course_progress",)
MAX_BYTES = 10 * 1024 * 1024


class UploadIdIn(BaseModel):
    upload_id: int


class CurrentQuery(Page):
    pin_name: str | None = None
    category_id: str | None = None
    course_id: str | None = None


def master_map(raw: Session) -> dict[str, str]:
    return dict(raw.execute(select(RawCourse.course_id, RawCourse.category_id)).all())


def row_out(r) -> dict:
    return {k: (fmt(v) if k in excel.TIME_COLS else (str(v) if k == "completion_rate_pct" and v is not None else v))
            for k, v in r.items()}


@r.post("/results/preview")
async def preview(result_type: str = Form(...), pin_name: str = Form(...), file: UploadFile = File(...),
                  actor: User = Depends(require_permission("results", "apply")),
                  db: Session = Depends(get_db), raw: Session = Depends(get_raw)):
    if result_type not in RESULT_TYPES:
        raise AppError(400, "INVALID_RESULT_TYPE", "결과 종류가 올바르지 않습니다.", "result_type")
    pin_name = pin_name.strip()
    if not 1 <= len(pin_name) <= 100:
        raise AppError(400, "INVALID_PIN", "Pin 이름은 1~100자입니다.", "pin_name")
    if not (file.filename or "").lower().endswith(".xlsx"):
        raise AppError(400, "INVALID_FILE", "xlsx 파일만 올릴 수 있습니다.", "file")
    content = await file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise AppError(400, "FILE_TOO_LARGE", "파일은 10MB 이하여야 합니다.", "file")
    parsed = excel.parse(content, master_map(raw))
    ps, pe, asof = parsed["period"] or (None, None, None)
    up = Upload(result_type=result_type, pin_name=pin_name, file_name=Path(file.filename).name[:255],
                status="INVALID" if parsed["errors"] else "PREVIEW", period_start=ps, period_end=pe, as_of_at=asof,
                row_count=len(parsed["rows"]), content_key=parsed["content_key"], uploaded_by=actor.id, uploaded_at=now_kst())
    db.add(up)
    db.flush()
    # T01: 오류 목록은 업로드별로 DB에 계속 보관한다 (보관 기간 지정 없음).
    for e in parsed["errors"]:
        db.add(UploadError(upload_id=up.id, row_no=e["row"], field=e["field"], reason=e["reason"]))
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    path = settings.upload_dir / f"{up.id}.xlsx"
    path.write_bytes(content)
    up.stored_path = str(path)
    db.commit()
    return {"upload_id": up.id, "status": up.status, "result_type": result_type, "pin_name": pin_name,
            "period_start": fmt(ps), "period_end": fmt(pe), "as_of_at": fmt(asof), "row_count": up.row_count,
            "head": [row_out(x) for x in parsed["rows"][:10]], "error_count": len(parsed["errors"]),
            "errors": parsed["errors"][:200]}


@r.post("/results/apply")
def apply(body: UploadIdIn, actor: User = Depends(require_permission("results", "apply")),
          db: Session = Depends(get_db), raw: Session = Depends(get_raw)):
    up = db.get(Upload, body.upload_id)
    if not up:
        raise AppError(404, "NOT_FOUND", "업로드를 찾을 수 없습니다.")
    if up.status == "INVALID":
        raise AppError(400, "UPLOAD_HAS_ERRORS", "오류가 있는 파일은 반영할 수 없습니다. 오류 CSV를 확인하세요.", "file")
    if up.status != "PREVIEW":
        raise AppError(409, "ALREADY_PROCESSED", "이미 처리된 업로드입니다.")
    parsed = excel.parse(Path(up.stored_path).read_bytes(), master_map(raw))
    if parsed["errors"]:
        raise AppError(400, "UPLOAD_HAS_ERRORS", "기준 데이터가 바뀌어 오류가 생겼습니다. 다시 업로드하세요.", "file")
    scope = (CurrentResult.pin_name == up.pin_name, CurrentResult.result_type == up.result_type,
             CurrentResult.period_start == up.period_start, CurrentResult.period_end == up.period_end)
    now = now_kst()
    try:
        cur = db.scalar(select(CurrentResult).where(*scope).with_for_update())  # 같은 범위 반영 직렬화
        if cur is None:
            cur = CurrentResult(pin_name=up.pin_name, result_type=up.result_type, period_start=up.period_start,
                                period_end=up.period_end, upload_id=up.id, file_name=up.file_name, uploaded_at=up.uploaded_at)
            db.add(cur)
            db.flush()
            prev = None
        else:
            prev = db.get(Upload, cur.upload_id)
            if (cur.uploaded_at, cur.upload_id) > (up.uploaded_at, up.id):  # 전환 직전 최신 여부 재확인
                raise AppError(409, "STALE_UPLOAD", "더 최근 업로드가 이미 반영되어 있습니다.")
        same = prev is not None and prev.content_key == up.content_key
        if not same:
            db.execute(delete(ProgressRow).where(ProgressRow.current_id == cur.id))
            for x in parsed["rows"]:
                db.add(ProgressRow(current_id=cur.id, **{k: v for k, v in x.items() if k != "row"}))
        cur.upload_id, cur.file_name, cur.uploaded_at = up.id, up.file_name, up.uploaded_at
        up.status, up.applied_at = ("SAME" if same else "APPLIED"), now
        if prev:
            prev.status = "REPLACED"
        old_path = prev.stored_path if prev else None
        if prev:
            prev.stored_path = None
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(409, "CONCURRENT_APPLY", "같은 기간을 동시에 반영 중입니다. 다시 시도하세요.")
    if old_path:  # 성공 후에만 이전 Excel 삭제 (메타데이터는 보관)
        Path(old_path).unlink(missing_ok=True)
    return {"upload_id": up.id, "result": "이미 반영됨" if same else "반영 완료", "row_count": up.row_count}


@r.post("/results/current")
def current(body: CurrentQuery, _: User = Depends(require_permission("results")), db: Session = Depends(get_db)):
    q = select(ProgressRow, CurrentResult).join(CurrentResult, ProgressRow.current_id == CurrentResult.id)
    for col, val in ((CurrentResult.pin_name, body.pin_name), (ProgressRow.category_id, body.category_id), (ProgressRow.course_id, body.course_id)):
        if val:
            q = q.where(col == val)
    q = q.order_by(CurrentResult.period_start.desc(), CurrentResult.pin_name, ProgressRow.course_id)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    items = db.execute(q.offset((body.page - 1) * body.size).limit(body.size)).all()
    return {"total": total, "page": body.page, "size": body.size, "items": [{
        "pin_name": c.pin_name, "file_name": c.file_name, "uploaded_at": fmt(c.uploaded_at),
        "period_start": fmt(p.period_start), "period_end": fmt(p.period_end), "as_of_at": fmt(p.as_of_at),
        "category_id": p.category_id, "category_name": p.category_name, "course_id": p.course_id, "course_name": p.course_name,
        "enrolled_count": p.enrolled_count, "started_count": p.started_count, "midpoint_count": p.midpoint_count,
        "completed_count": p.completed_count,
        "completion_rate_pct": str(p.completion_rate_pct) if p.completion_rate_pct is not None else None} for p, c in items]}


@r.post("/results/pins")
def pins(_: User = Depends(require_permission("results")), db: Session = Depends(get_db)):
    return list(db.scalars(select(Upload.pin_name).distinct().order_by(Upload.pin_name)))


@r.post("/results/error-uploads")
def error_uploads(body: Page, _: User = Depends(require_permission("results", "download")), db: Session = Depends(get_db)):
    """T01: 검증 오류가 저장된 업로드 목록. 다운로드 권한 관리자가 여기서 오류 CSV를 받는다."""
    cnt = select(UploadError.upload_id, func.count().label("n")).group_by(UploadError.upload_id).subquery()
    q = select(Upload, cnt.c.n).join(cnt, cnt.c.upload_id == Upload.id)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.execute(q.order_by(Upload.id.desc()).offset((body.page - 1) * body.size).limit(body.size)).all()
    return {"total": total, "page": body.page, "size": body.size, "items": [{
        "upload_id": u.id, "pin_name": u.pin_name, "file_name": u.file_name, "uploaded_at": fmt(u.uploaded_at),
        "period_start": fmt(u.period_start), "period_end": fmt(u.period_end), "error_count": n} for u, n in rows]}


@r.post("/results/errors-csv")
def errors_csv(body: UploadIdIn, _: User = Depends(require_permission("results", "download")), db: Session = Depends(get_db)):
    errs = db.scalars(select(UploadError).where(UploadError.upload_id == body.upload_id).order_by(UploadError.id)).all()
    if not errs:
        raise AppError(404, "NOT_FOUND", "내려받을 오류가 없습니다.")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["row", "field", "reason"])
    w.writerows([e.row_no, e.field, e.reason] for e in errs)
    return Response(("\ufeff" + buf.getvalue()).encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="upload_{body.upload_id}_errors.csv"'})
