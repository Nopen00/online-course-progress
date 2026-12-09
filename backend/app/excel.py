"""course_progress.xlsx 파싱·전체 행 검사 (T09). 파일 전체 오류는 AppError(400), 행 오류는 목록으로 돌려준다."""
import hashlib
import io
import json
import zipfile
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

import openpyxl

from app.errors import AppError
from app.kst import FMT, fmt

HEADERS = ["period_start", "period_end", "as_of_at", "category_id", "category_name", "course_id", "course_name",
           "enrolled_count", "started_count", "midpoint_count", "completed_count", "completion_rate_pct"]
COUNTS = HEADERS[7:11]
TIME_COLS = HEADERS[:3]


def _file_error(msg: str) -> AppError:
    return AppError(400, "INVALID_FILE", msg, "file")


def _time(v):
    if isinstance(v, datetime):
        return v.replace(microsecond=0, tzinfo=None)
    if isinstance(v, str):
        try:
            if len(v.strip()) == 19:
                return datetime.strptime(v.strip(), FMT)
        except ValueError:
            pass
    return None


def _count(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v if v >= 0 else None
    if isinstance(v, float) and v.is_integer() and v >= 0:
        return int(v)
    if isinstance(v, str) and v.strip().isdigit():
        return int(v.strip())
    return None


def expected_rate(enrolled: int, completed: int) -> Decimal | None:
    if enrolled == 0:
        return None
    return (Decimal(completed) * 100 / Decimal(enrolled)).quantize(Decimal("0.01"), ROUND_HALF_UP)


def parse(content: bytes, master: dict[str, str]) -> dict:
    """master: course_id → category_id. 반환: period·rows·errors·content_key."""
    try:
        wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except (zipfile.BadZipFile, KeyError, OSError, ValueError):
        raise _file_error("xlsx 파일을 읽을 수 없습니다.")
    if "result" not in wb.sheetnames:
        raise _file_error("'result' 시트가 없습니다.")
    it = wb["result"].iter_rows(values_only=True)
    header = [str(h).strip() if h is not None else "" for h in (next(it, None) or [])]
    missing = [h for h in HEADERS if h not in header]
    if missing:
        raise AppError(400, "MISSING_HEADER", f"필수 헤더가 없습니다: {', '.join(missing)}", missing[0], row=1)
    idx = {h: header.index(h) for h in HEADERS}

    rows, errors, keys, first = [], [], set(), None
    for row_no, values in enumerate(it, start=2):
        if values is None or all(v in (None, "") for v in values):
            continue
        cell = {h: (values[i] if i < len(values) else None) for h, i in idx.items()}
        errs = []

        def err(field, reason):
            errs.append({"row": row_no, "field": field, "reason": reason})

        rec = {}
        for c in TIME_COLS:
            rec[c] = _time(cell[c])
            if rec[c] is None:
                err(c, "날짜·시간은 YYYY-MM-DD HH:mm:ss 형식이어야 합니다.")
        for c in ("category_id", "course_id", "category_name", "course_name"):
            v = cell[c]
            if isinstance(v, (int, float)):
                err(c, "ID·이름이 숫자형입니다. 텍스트 형식으로 다시 가져오세요.")
            elif v is None or str(v).strip() == "":
                err(c, "필수값이 비어 있습니다.")
            else:
                rec[c] = str(v).strip()
        for c in COUNTS:
            rec[c] = _count(cell[c])
            if rec[c] is None:
                err(c, "건수는 0 이상의 정수여야 합니다.")
        if "course_id" in rec:
            if rec["course_id"] not in master:
                err("course_id", "강좌 기준 목록에 없는 course_id입니다.")
            elif "category_id" in rec and master[rec["course_id"]] != rec["category_id"]:
                err("category_id", "강좌 기준 목록의 category_id와 다릅니다.")
        if all(rec.get(c) is not None for c in COUNTS):
            e, s, m, d = (rec[c] for c in COUNTS)
            if not d <= m <= s <= e:
                err("completed_count", "완료 ≤ 중간 ≤ 시작 ≤ 등록 순서가 아닙니다.")
            want, got = expected_rate(e, d), cell["completion_rate_pct"]
            if want is None:
                if got not in (None, ""):
                    err("completion_rate_pct", "등록 0건이면 이수율은 빈칸이어야 합니다.")
            else:
                try:
                    ok = abs(Decimal(str(got)) - want) < Decimal("0.005")
                except Exception:
                    ok = False
                if not ok:
                    err("completion_rate_pct", f"이수율이 완료÷등록×100({want})과 다릅니다.")
            rec["completion_rate_pct"] = want
        if all(rec.get(c) for c in TIME_COLS):
            if rec["period_start"] >= rec["period_end"]:
                err("period_end", "등록 기간 시작이 종료보다 같거나 늦습니다.")
            if first is None:
                first = (rec["period_start"], rec["period_end"], rec["as_of_at"])
            else:
                for c, f in zip(TIME_COLS, first):
                    if rec[c] != f:
                        err(c, "한 파일에는 등록 기간·판정 시각이 하나만 있어야 합니다.")
            key = (rec["period_start"], rec["period_end"], rec["as_of_at"], rec.get("course_id"))
            if key in keys:
                err("course_id", "결과 키(기간·판정 시각·course_id)가 중복됩니다.")
            keys.add(key)
        errors.extend(errs)
        rows.append({"row": row_no, **rec})
    wb.close()
    if not rows:
        raise _file_error("데이터 행이 없습니다.")
    key_src = sorted(json.dumps({k: (fmt(v) if isinstance(v, datetime) else str(v)) for k, v in r.items() if k != "row"},
                                sort_keys=True, ensure_ascii=False) for r in rows)
    return {"period": first, "rows": rows, "errors": errors,
            "content_key": hashlib.sha256("\n".join(key_src).encode()).hexdigest()}
