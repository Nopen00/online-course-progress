from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    app_db_url: str = ""
    raw_db_url: str = ""
    raw_loader_db_url: str = ""
    test_app_db_url: str = ""
    test_raw_db_url: str = ""
    seed_admin_login_id: str = ""
    seed_admin_password: str = ""
    seed_admin_email: str = ""
    cookie_secure: bool = False
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:5174"]
    upload_dir: Path = BASE_DIR / "uploads"


settings = Settings()
