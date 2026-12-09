"""DB 계정·DB 준비 (한 번만 실행). root 비밀번호는 ../.env.local 의 MARIADB_ROOT_PASSWORD.
앱 계정 edu_app_user: edu_app·테스트 DB 전체, edu_raw SELECT만 / 적재 계정 edu_loader: edu_raw 전체.
생성한 비밀번호는 backend/.env 에만 기록한다(화면 출력 없음)."""
import secrets
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parents[2]
env_local = dict(l.split("=", 1) for l in (ROOT / ".env.local").read_text(encoding="utf-8").splitlines() if "=" in l)
conn = pymysql.connect(host="127.0.0.1", port=3306, user="root", password=env_local["MARIADB_ROOT_PASSWORD"].strip())
app_pw, loader_pw = secrets.token_urlsafe(18), secrets.token_urlsafe(18)
with conn.cursor() as c:
    for db in ("edu_app", "edu_raw", "edu_app_test", "edu_raw_test"):
        c.execute(f"CREATE DATABASE IF NOT EXISTS {db} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    for user, pw in (("edu_app_user", app_pw), ("edu_loader", loader_pw)):
        c.execute(f"CREATE OR REPLACE USER '{user}'@'localhost' IDENTIFIED BY %s", (pw,))
        c.execute(f"CREATE OR REPLACE USER '{user}'@'127.0.0.1' IDENTIFIED BY %s", (pw,))
    for host in ("localhost", "127.0.0.1"):
        for db in ("edu_app", "edu_app_test", "edu_raw_test"):
            c.execute(f"GRANT ALL PRIVILEGES ON {db}.* TO 'edu_app_user'@'{host}'")
        c.execute(f"GRANT SELECT ON edu_raw.* TO 'edu_app_user'@'{host}'")
        c.execute(f"GRANT ALL PRIVILEGES ON edu_raw.* TO 'edu_loader'@'{host}'")
    c.execute("FLUSH PRIVILEGES")
conn.commit()

u = "mysql+pymysql://{}:{}@127.0.0.1:3306/{}?charset=utf8mb4"
(ROOT / "backend" / ".env").write_text("\n".join([
    f"APP_DB_URL={u.format('edu_app_user', app_pw, 'edu_app')}",
    f"RAW_DB_URL={u.format('edu_app_user', app_pw, 'edu_raw')}",
    f"RAW_LOADER_DB_URL={u.format('edu_loader', loader_pw, 'edu_raw')}",
    f"TEST_APP_DB_URL={u.format('edu_app_user', app_pw, 'edu_app_test')}",
    f"TEST_RAW_DB_URL={u.format('edu_app_user', app_pw, 'edu_raw_test')}",
    "COOKIE_SECURE=false", "",
]), encoding="utf-8")
print("DB·계정 준비 완료, backend/.env 작성")
