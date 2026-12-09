"""최초 최고관리자 + 메뉴·권한 시드. 재실행해도 중복 생성·덮어쓰기 없음.
값은 환경 변수(SEED_ADMIN_LOGIN_ID / SEED_ADMIN_PASSWORD / SEED_ADMIN_EMAIL) 또는 콘솔 입력."""
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pydantic import ValidationError  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.config import settings  # noqa: E402
from app.db import AppSession  # noqa: E402
from app.errors import AppError  # noqa: E402
from app.models import User  # noqa: E402
from app.schemas import SignupIn  # noqa: E402
from app.seed import seed_menus  # noqa: E402
from app.users import create_user  # noqa: E402


def main() -> None:
    with AppSession() as db:
        seed_menus(db)
        if db.scalar(select(User.id).where(User.role == "SUPER")):
            print("최고관리자가 이미 있어 건너뜁니다.")
            return
        login_id = settings.seed_admin_login_id or input("아이디: ")
        email = settings.seed_admin_email or input("이메일: ")
        password = settings.seed_admin_password or getpass.getpass("비밀번호(12자 이상): ")
        try:
            data = SignupIn(login_id=login_id, display_name="최고관리자", email=email, password=password, password_confirm=password)
            u = create_user(db, data, "SUPER", "SEED")
        except ValidationError as e:
            sys.exit(f"입력 오류: {e.errors()[0]['msg']}")
        except AppError as e:
            sys.exit(f"생성 실패: {e.message}")
        print(f"최고관리자 '{u.login_id}' 생성 완료")


if __name__ == "__main__":
    main()
