import os

from dotenv import load_dotenv


load_dotenv()


def _database_uri():
    raw_url = os.environ.get("DATABASE_URL", "").strip()
    if not raw_url:
        return "sqlite:///westcw_demo.db"

    # Local development should not hang on the placeholder Postgres URL.
    # If a localhost Postgres URL is present but not explicitly requested,
    # fall back to SQLite.
    if (
        "localhost:5432" in raw_url
        and os.environ.get("FORCE_LOCAL_POSTGRES", "0") != "1"
    ):
        return "sqlite:///westcw_demo.db"

    if raw_url.startswith("postgresql+psycopg://"):
        return raw_url

    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql+psycopg://", 1)

    if raw_url.startswith("postgresql://"):
        return raw_url.replace("postgresql://", "postgresql+psycopg://", 1)

    return raw_url


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    SQLALCHEMY_DATABASE_URI = _database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_ENABLED = os.environ.get("WTF_CSRF_ENABLED", "0") == "1"
    SIMGUYZ_API_BASE_URL = os.environ.get("SIMGUYZ_API_BASE_URL", "").rstrip("/")
    SIMGUYZ_API_TOKEN = os.environ.get("SIMGUYZ_API_TOKEN", "").strip()
    SIMGUYZ_API_TOKEN_HEADER = os.environ.get("SIMGUYZ_API_TOKEN_HEADER", "Authorization")
    SIMGUYZ_API_TOKEN_PREFIX = os.environ.get("SIMGUYZ_API_TOKEN_PREFIX", "Bearer").strip()
    SIMGUYZ_TOPUP_PATH = os.environ.get("SIMGUYZ_TOPUP_PATH", "/api/v1/topups")
    SIMGUYZ_ACTIVATION_PATH = os.environ.get("SIMGUYZ_ACTIVATION_PATH", "/api/v1/activations")
    SIMGUYZ_ESIM_PATH = os.environ.get("SIMGUYZ_ESIM_PATH", "/api/v1/esim/orders")
    SIMGUYZ_API_TIMEOUT = int(os.environ.get("SIMGUYZ_API_TIMEOUT", "30"))
