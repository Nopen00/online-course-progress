import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.db import Base, get_db, get_raw, make_engine
from app.main import app
from app.models import User
from app.seed import seed_menus
from app.kst import now_kst
from scripts.load_raw import load

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PW = "password-1234"

app_engine = make_engine(settings.test_app_db_url)
raw_engine = make_engine(settings.test_raw_db_url)
TestApp = sessionmaker(bind=app_engine, expire_on_commit=False)
TestRaw = sessionmaker(bind=raw_engine)


@pytest.fixture(scope="session", autouse=True)
def _raw_db():
    load(Path(ROOT) / "data" / "샘플 CSV", settings.test_raw_db_url)


@pytest.fixture(autouse=True)
def db():
    Base.metadata.drop_all(app_engine)
    Base.metadata.create_all(app_engine)
    with TestApp() as s:
        seed_menus(s)
        yield s


def _override_db():
    with TestApp() as s:
        yield s


def _override_raw():
    with TestRaw() as s:
        yield s


app.dependency_overrides[get_db] = _override_db
app.dependency_overrides[get_raw] = _override_raw


def make_user(db, login_id, role="USER", active=True):
    now = now_kst()
    u = User(login_id=login_id, display_name=login_id, email=f"{login_id}@ex.com", email_key=f"{login_id}@ex.com",
             phone=None, password=PW, role=role, is_active=active, signup_source="SEED", created_at=now, updated_at=now)
    db.add(u)
    db.commit()
    return u


def client_for(db, login_id, role="USER"):
    """로그인된 TestClient. 역할에 맞는 쪽(user/admin)으로 로그인."""
    if not db.query(User).filter_by(login_id=login_id).first():
        make_user(db, login_id, role)
    c = TestClient(app)
    side = "user" if role == "USER" else "admin"
    r = c.post(f"/api/{side}/auth/login", json={"login_id": login_id, "password": PW})
    assert r.status_code == 200, r.text
    return c


@pytest.fixture
def client():
    return TestClient(app)


EXCEL_DIR = Path(ROOT) / "syncbox" / "excel"
WEEK1 = EXCEL_DIR / "course_progress_2026-11-09_2026-11-16_asof_2026-11-23_000000.xlsx"
WEEK2 = EXCEL_DIR / "course_progress_2026-11-16_2026-11-23_asof_2026-11-30_000000.xlsx"
DAY_1359 = EXCEL_DIR / "course_progress_2026-11-30_2026-12-01_asof_2026-11-30_135959.xlsx"
DAY_1400 = EXCEL_DIR / "course_progress_2026-11-30_2026-12-01_asof_2026-11-30_140000.xlsx"


@pytest.fixture(autouse=True)
def _upload_dir(tmp_path):
    settings.upload_dir = tmp_path


def upload(c, path_or_bytes, pin="course_progress", name=None):
    data = path_or_bytes if isinstance(path_or_bytes, bytes) else Path(path_or_bytes).read_bytes()
    fname = name or (Path(path_or_bytes).name if not isinstance(path_or_bytes, bytes) else "test.xlsx")
    return c.post("/api/admin/results/preview", data={"result_type": "course_progress", "pin_name": pin},
                  files={"file": (fname, data, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})


def upload_apply(c, path, pin="course_progress"):
    r = upload(c, path, pin)
    assert r.status_code == 200 and r.json()["error_count"] == 0, r.text
    return c.post("/api/admin/results/apply", json={"upload_id": r.json()["upload_id"]})
