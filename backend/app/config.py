import os
import secrets

from sqlalchemy.engine import URL, make_url


def database_url() -> URL:
    explicit_url = os.getenv("DATABASE_URL")
    if explicit_url:
        url = make_url(explicit_url)
        if url.drivername in {"postgres", "postgresql"}:
            url = url.set(drivername="postgresql+psycopg")
        return url
    if os.getenv("POSTGRES_HOST"):
        # URL.create correctly handles passwords containing @, :, / and other symbols.
        return URL.create(
            "postgresql+psycopg",
            username=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],
            host=os.environ["POSTGRES_HOST"],
            port=int(os.getenv("POSTGRES_PORT", "5432")),
            database=os.environ["POSTGRES_DB"],
        )
    return make_url("sqlite:///./clinic.db")


PRODUCTION = os.getenv("APP_ENV", "development") == "production"
DATABASE_URL = database_url()
SECRET_KEY = os.getenv("SECRET_KEY", "")
if PRODUCTION and (
    len(SECRET_KEY) < 32
    or SECRET_KEY in {"dev-secret-change-me", "change-me-to-a-long-random-string"}
):
    raise RuntimeError("В production задайте уникальный SECRET_KEY длиной не менее 32 символов")
if not SECRET_KEY:
    SECRET_KEY = secrets.token_hex(32)

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@balance.kg").strip().lower()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]
# Existing SQLite development installations can still create tables automatically.
# PostgreSQL schemas are versioned with Alembic, not silently created on app startup.
AUTO_CREATE_TABLES = (
    not PRODUCTION
    and DATABASE_URL.get_backend_name() == "sqlite"
    and os.getenv("AUTO_CREATE_TABLES", "true").lower() == "true"
)
TOKEN_TTL_MIN = 60 * 8
