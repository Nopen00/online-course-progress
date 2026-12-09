import io

import openpyxl

from tests.conftest import DAY_1359, DAY_1400, WEEK1, client_for, upload, upload_apply


def _modified(path, edits=(), drop_header=None):
    wb = openpyxl.load_workbook(path)
    ws = wb["result"]
    for (row, col), val in edits:
        ws.cell(row=row, column=col, value=val)
    if drop_header:
        ws.cell(row=1, column=drop_header, value="xxx")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_preview_and_apply_week1(db):
    c = client_for(db, "boss", "SUPER")
    r = upload(c, WEEK1, pin="  course_progress  ")
    body = r.json()
    assert body["pin_name"] == "course_progress" and body["row_count"] == 24 and body["error_count"] == 0
    assert body["period_start"] == "2026-11-09 00:00:00" and body["as_of_at"] == "2026-11-23 00:00:00"
    assert len(body["head"]) == 10 and body["head"][0]["course_id"] == "C001"
    assert c.post("/api/admin/results/current", json={}).json()["total"] == 0  # 미리보기는 반영 안 함
    assert c.post("/api/admin/results/apply", json={"upload_id": body["upload_id"]}).json()["result"] == "반영 완료"
    items = c.post("/api/admin/results/current", json={"course_id": "C001"}).json()["items"]
    assert items[0]["completion_rate_pct"] == "58.49" and items[0]["enrolled_count"] == 53
    assert c.post("/api/admin/results/apply", json={"upload_id": body["upload_id"]}).status_code == 409


def test_same_content_is_already_applied(db):
    c = client_for(db, "boss", "SUPER")
    upload_apply(c, WEEK1)
    assert upload_apply(c, WEEK1).json()["result"] == "이미 반영됨"
    assert c.post("/api/admin/results/current", json={}).json()["total"] == 24


def test_boundary_replace_1359_to_1400(db):
    c = client_for(db, "boss", "SUPER")
    upload_apply(c, DAY_1359)
    assert c.post("/api/admin/results/current", json={}).json()["items"][0]["completion_rate_pct"] == "40.00"
    assert upload_apply(c, DAY_1400).json()["result"] == "반영 완료"
    items = c.post("/api/admin/results/current", json={}).json()["items"]
    assert len(items) == 1 and items[0]["completion_rate_pct"] == "50.00" and items[0]["as_of_at"] == "2026-11-30 14:00:00"


def test_row_errors_block_apply_and_error_csv(db):
    c = client_for(db, "boss", "SUPER")
    bad = _modified(WEEK1, edits=[((2, 6), 1), ((3, 8), -1), ((4, 3), "2026-11-24 00:00:00"), ((5, 6), "C999"), ((6, 12), 99.9)])
    body = upload(c, bad).json()
    fields = {(e["row"], e["field"]) for e in body["errors"]}
    assert {(2, "course_id"), (3, "enrolled_count"), (4, "as_of_at"), (5, "course_id"), (6, "completion_rate_pct")} <= fields
    r = c.post("/api/admin/results/apply", json={"upload_id": body["upload_id"]})
    assert r.status_code == 400 and r.json()["code"] == "UPLOAD_HAS_ERRORS"
    csv = c.post("/api/admin/results/errors-csv", json={"upload_id": body["upload_id"]})
    assert csv.status_code == 200 and "row,field,reason" in csv.content.decode("utf-8-sig")
    # T01: 다음 업로드(같은 Pin·기간)가 와도 오류는 계속 보관, 오류 업로드 내역에 남는다
    upload(c, WEEK1)
    assert c.post("/api/admin/results/errors-csv", json={"upload_id": body["upload_id"]}).status_code == 200
    items = c.post("/api/admin/results/error-uploads", json={}).json()["items"]
    assert [(i["upload_id"], i["error_count"]) for i in items] == [(body["upload_id"], body["error_count"])]


def test_file_level_errors_400(db):
    c = client_for(db, "boss", "SUPER")
    r = upload(c, _modified(WEEK1, drop_header=12))
    assert r.status_code == 400 and r.json()["field"] == "completion_rate_pct"
    r = upload(c, b"not an excel", name="x.xlsx")
    assert r.status_code == 400 and r.json()["field"] == "file"
    wb = openpyxl.Workbook()
    wb.active.title = "result"
    wb.active.append(["period_start", "period_end", "as_of_at", "category_id", "category_name", "course_id", "course_name",
                      "enrolled_count", "started_count", "midpoint_count", "completed_count", "completion_rate_pct"])
    buf = io.BytesIO()
    wb.save(buf)
    r = upload(c, buf.getvalue())
    assert r.status_code == 400 and r.json()["field"] == "file"


def test_upload_permission(db):
    gen = client_for(db, "gen1", "GENERAL")
    assert upload(gen, WEEK1).status_code == 403
    assert gen.post("/api/admin/results/current", json={}).status_code == 200
    assert gen.post("/api/admin/results/errors-csv", json={"upload_id": 1}).status_code == 403
    assert gen.post("/api/admin/results/error-uploads", json={}).status_code == 403
