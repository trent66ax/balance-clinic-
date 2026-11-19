import os
import subprocess
import sys
from datetime import datetime, timezone

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from conftest import BACKEND


def test_migrated_schema_matches_models(database):
    from app.models import Base

    with database.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        assert compare_metadata(context, Base.metadata) == []


def test_database_url_preserves_special_characters_in_password():
    environment = os.environ.copy()
    environment.pop("DATABASE_URL", None)
    environment.update(
        POSTGRES_HOST="db",
        POSTGRES_DB="balance",
        POSTGRES_USER="balance_app",
        POSTGRES_PASSWORD="test-only:p@ss/with#symbols%!",
    )
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import os; from app.config import DATABASE_URL as u; "
            "assert u.drivername == 'postgresql+psycopg'; "
            "assert u.password == os.environ['POSTGRES_PASSWORD']",
        ],
        cwd=BACKEND,
        env=environment,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, "Database URL construction failed"


def test_production_refuses_missing_signing_key():
    environment = dict(os.environ, APP_ENV="production")
    environment.pop("SECRET_KEY", None)
    result = subprocess.run(
        [sys.executable, "-c", "import app.config"],
        cwd=BACKEND,
        env=environment,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "SECRET_KEY" in result.stderr


def test_no_default_admin_is_created(database, monkeypatch):
    from app import config
    from app.models import User
    from app.seed import seed

    monkeypatch.setattr(config, "ADMIN_PASSWORD", "")
    with Session(database) as session:
        with pytest.raises(RuntimeError, match="ADMIN_PASSWORD"):
            seed(session)
        assert session.scalar(select(func.count()).select_from(User)) == 0


def legacy_sqlite(path, *, broken_foreign_key=False):
    from app.models import Appointment, AuditLog, Base, Doctor, Role, Specialty, User
    from app.security import hash_password

    source = create_engine(f"sqlite:///{path}")
    Base.metadata.create_all(source)
    password_hash = hash_password("legacy-admin-password-123")
    with Session(source) as session:
        session.add(
            User(id=42, email="legacy@balance.test", password_hash=password_hash, role=Role.admin)
        )
        session.add(Specialty(id=11, title="Терапия"))
        session.flush()
        session.add(Doctor(id=15, name="Тестовый врач", specialty_id=11))
        session.flush()
        session.add(
            Appointment(
                id=30,
                name="Тестовый пациент",
                phone="+996555123456",
                specialty_id=11,
                doctor_id=99999 if broken_foreign_key else 15,
                created_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
            )
        )
        session.add(AuditLog(id=9, actor="public", action="appointment.create", detail="id=30"))
        session.commit()
    source.dispose()
    return password_hash


def require_postgres(database):
    if database.dialect.name != "postgresql":
        pytest.skip("Set TEST_DATABASE_URL to run real PostgreSQL import checks")


def test_sqlite_import_preserves_hashes_links_dates_and_sequences(database, tmp_path):
    from app.import_sqlite import import_database
    from app.models import Appointment, User
    from app.security import verify_password

    require_postgres(database)
    source = tmp_path / "legacy.db"
    original_hash = legacy_sqlite(source)
    counts = import_database(source, database)
    assert counts == {"audit_log": 1, "specialties": 1, "users": 1, "doctors": 1, "appointments": 1}
    with Session(database) as session:
        admin = session.get(User, 42)
        assert admin.password_hash == original_hash
        assert verify_password("legacy-admin-password-123", admin.password_hash)
        appointment = session.get(Appointment, 30)
        assert appointment.doctor_id == 15
        assert appointment.specialty.title == "Терапия"
        assert appointment.created_at == datetime(2025, 1, 1, tzinfo=timezone.utc)
        user = User(email="next@balance.test", password_hash=original_hash)
        session.add(user)
        session.add(Appointment(name="Следующий пациент", phone="+996555000000"))
        session.commit()
        assert user.id > 42
        assert session.scalar(select(func.max(Appointment.id))) > 30
    with pytest.raises(ValueError, match="уже содержит данные"):
        import_database(source, database)
    with Session(database) as session:
        assert session.scalar(select(func.count()).select_from(User)) == 2


def test_sqlite_import_rolls_back_all_records_on_invalid_data(database, tmp_path):
    from app.import_sqlite import import_database
    from app.models import Base

    require_postgres(database)
    source = tmp_path / "invalid.db"
    legacy_sqlite(source, broken_foreign_key=True)
    with pytest.raises(IntegrityError):
        import_database(source, database)
    with database.connect() as connection:
        for table in Base.metadata.sorted_tables:
            assert connection.scalar(select(func.count()).select_from(table)) == 0
