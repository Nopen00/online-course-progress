"""원본 CSV 3개 → edu_raw 적재. 갱신 파일은 별도 테이블 raw_learning_event_updates 에 적재(T08). 다시 실행하면 원본 테이블을 비우고 새로 적재한다.
사용: .venv/Scripts/python scripts/load_raw.py [CSV 폴더]  (기본: ../data/샘플 CSV)
형식·필수값·중복 키 오류 행은 raw_load_errors 에만 저장한다."""
import csv
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import delete, insert  # noqa: E402

from app.config import settings  # noqa: E402
from app.db import RawBase, make_engine  # noqa: E402
from app.kst import FMT, now_kst  # noqa: E402
from app.raw_models import RawCourse, RawEnrollment, RawLearningEvent, RawLearningEventUpdate, RawLoadError  # noqa: E402

FILES = [
    ("master.csv", RawCourse, "course_id", ["course_id", "course_name", "category_id", "category_name", "required_stages"], []),
    ("enrollments.csv", RawEnrollment, "enrollment_id", ["enrollment_id", "learner_id", "course_id", "enrolled_at"], ["enrolled_at"]),
    ("learning_events.csv", RawLearningEvent, "event_id", ["event_id", "enrollment_id", "stage", "event_at", "updated_at"], ["event_at", "updated_at"]),
    ("learning_events_update.csv", RawLearningEventUpdate, "event_id", ["event_id", "enrollment_id", "stage", "event_at", "updated_at"], ["event_at", "updated_at"]),
]


def load(folder: Path, url: str) -> dict:
    engine = make_engine(url)
    RawBase.metadata.create_all(engine)
    now, counts = now_kst(), {}
    with engine.begin() as conn:
        for name, model, key, headers, dt_cols in FILES:
            conn.execute(delete(model))
            conn.execute(delete(RawLoadError).where(RawLoadError.source_file == name))
            rows, errors, seen = [], [], set()
            with open(folder / name, encoding="utf-8-sig", newline="") as f:
                reader = csv.reader(f)
                if next(reader) != headers:
                    raise SystemExit(f"{name}: 헤더가 다릅니다")
                for row_no, values in enumerate(reader, start=2):
                    reason = None
                    rec = dict(zip(headers, values))
                    if len(values) != len(headers) or any(v == "" for v in values):
                        reason = "열 수 또는 필수값 오류"
                    else:
                        try:
                            for c in dt_cols:
                                rec[c] = datetime.strptime(rec[c], FMT)
                        except ValueError:
                            reason = "날짜 형식 오류"
                    if not reason and rec[key] in seen:
                        reason = f"중복 {key}"
                    if reason:
                        errors.append({"source_file": name, "row_no": row_no, "reason": reason, "raw_line": ",".join(values)[:1000], "loaded_at": now})
                        continue
                    seen.add(rec[key])
                    rows.append({**rec, "source_file": name, "row_no": row_no, "loaded_at": now})
            for i in range(0, len(rows), 5000):
                conn.execute(insert(model), rows[i:i + 5000])
            if errors:
                conn.execute(insert(RawLoadError), errors)
            counts[name] = (len(rows), len(errors))
    return counts


if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "data" / "샘플 CSV"
    for name, (ok, err) in load(folder, settings.raw_loader_db_url).items():
        print(f"{name}: 적재 {ok}행, 오류 {err}행")
