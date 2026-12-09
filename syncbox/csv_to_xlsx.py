"""SYNCBOX 내보내기 CSV -> 웹 업로드용 xlsx (`result` 시트, 값만).

ID·일시 열은 텍스트(앞자리 0, 형식 유지), 건수는 정수, 이수율은 소수(빈칸 허용).
실행: python syncbox/csv_to_xlsx.py  -> syncbox/export/*.csv 를 syncbox/excel/*.xlsx 로
"""
import csv
from pathlib import Path

from openpyxl import Workbook

INT_COLS = {"enrolled_count", "started_count", "midpoint_count", "completed_count"}
ROOT = Path(__file__).parent


def convert(src: Path, dst: Path) -> int:
    with src.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    header, body = rows[0], rows[1:]
    wb = Workbook()
    ws = wb.active
    ws.title = "result"
    ws.append(header)
    for r in body:
        out = []
        for col, v in zip(header, r):
            if col in INT_COLS:
                out.append(int(v))
            elif col == "completion_rate_pct":
                out.append(float(v) if v != "" else None)
            else:
                out.append(v)
        ws.append(out)
    for row in ws.iter_rows(min_row=2):
        for cell, col in zip(row, header):
            if col not in INT_COLS and col != "completion_rate_pct":
                cell.number_format = "@"
    wb.save(dst)
    return len(body)


if __name__ == "__main__":
    out_dir = ROOT / "excel"
    out_dir.mkdir(exist_ok=True)
    for src in sorted((ROOT / "export").glob("course_progress_*.csv")):
        n = convert(src, out_dir / (src.stem + ".xlsx"))
        print(f"{src.name} -> {n} rows")
