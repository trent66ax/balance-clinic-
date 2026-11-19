"""One-time, non-destructive import into an empty, migrated PostgreSQL database."""

import argparse
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, func, inspect, select, text

from .db import engine
from .models import Base


def import_database(source_path: Path, target_engine=engine) -> dict[str, int]:
    source_path = source_path.resolve()
    if not source_path.is_file():
        raise ValueError("Файл SQLite не найден")
    if target_engine.dialect.name != "postgresql":
        raise ValueError("Целевая база должна быть PostgreSQL")

    source = create_engine(
        "sqlite://",
        creator=lambda: sqlite3.connect(f"{source_path.as_uri()}?mode=ro", uri=True),
    )
    tables = Base.metadata.sorted_tables
    counts = {}
    try:
        source_inspector = inspect(source)
        target_inspector = inspect(target_engine)
        for table in tables:
            if not source_inspector.has_table(table.name):
                raise ValueError(f"В SQLite отсутствует таблица {table.name}")
            if not target_inspector.has_table(table.name):
                raise ValueError("Сначала выполните alembic upgrade head в PostgreSQL")
            source_columns = {
                column["name"] for column in source_inspector.get_columns(table.name)
            }
            if not set(table.c.keys()).issubset(source_columns):
                raise ValueError(f"Структура SQLite не совпадает: {table.name}")

        with source.connect() as old, target_engine.begin() as new:
            # Run only with the backend stopped. Never merge or overwrite live records.
            if any(
                new.scalar(select(func.count()).select_from(table))
                for table in tables
            ):
                raise ValueError(
                    "PostgreSQL уже содержит данные; импорт отменён без перезаписи. "
                    "Используйте отдельную пустую базу."
                )
            for table in tables:
                total = 0
                for batch in old.execute(select(table)).mappings().partitions(1000):
                    rows = []
                    for record in batch:
                        row = dict(record)
                        # Legacy SQLite stored naive datetimes, originally written in UTC.
                        for key, value in row.items():
                            if isinstance(value, datetime) and value.tzinfo is None:
                                row[key] = value.replace(tzinfo=timezone.utc)
                        rows.append(row)
                    new.execute(table.insert(), rows)
                    total += len(rows)
                counts[table.name] = total

            # Explicit imported IDs must not collide with the next generated ID.
            for table in tables:
                maximum = new.scalar(select(func.max(table.c.id)))
                new.execute(
                    text(
                        "SELECT setval(pg_get_serial_sequence(:table, 'id'), "
                        ":value, :has_rows)"
                    ),
                    {
                        "table": table.name,
                        "value": maximum or 1,
                        "has_rows": maximum is not None,
                    },
                )
        return counts
    finally:
        source.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Read-only backup of clinic.db")
    args = parser.parse_args()
    try:
        counts = import_database(args.source)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    except Exception:
        # Driver errors can contain patient records; do not print their parameters.
        raise SystemExit(
            "Импорт отменён и транзакция отменена. Проверьте структуру и ограничения "
            "исходной базы; персональные данные не выведены в журнал."
        ) from None
    print("Импорт завершён; перенесено записей:")
    for table, count in counts.items():
        print(f"  {table}: {count}")


if __name__ == "__main__":
    main()
