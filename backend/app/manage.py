"""Create staff accounts or reset passwords without putting secrets in shell history."""

import argparse
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .db import SessionLocal
from .models import AuditLog, Role, User
from .schemas import UserIn
from .security import hash_password


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["create-user", "reset-password"])
    parser.add_argument("email")
    parser.add_argument("--role", choices=[role.value for role in Role], default="registrar")
    args = parser.parse_args()
    password = getpass("Новый пароль (12+ символов, максимум 72 байта UTF-8): ")
    if password != getpass("Повторите пароль: "):
        raise SystemExit("Пароли не совпадают")
    try:
        data = UserIn(email=args.email, password=password, role=args.role)
    except ValidationError:
        raise SystemExit("Проверьте email и длину пароля; изменения не сохранены") from None

    try:
        with SessionLocal.begin() as db:
            user = db.scalar(select(User).where(User.email == data.email))
            if args.action == "create-user":
                if user:
                    raise SystemExit("Пользователь уже существует")
                db.add(
                    User(
                        email=data.email,
                        password_hash=hash_password(data.password),
                        role=data.role,
                    )
                )
            else:
                if not user:
                    raise SystemExit("Пользователь не найден")
                user.password_hash = hash_password(data.password)
            db.add(
                AuditLog(
                    actor="server-cli",
                    action=f"user.{args.action}",
                    detail=data.email,
                )
            )
    except IntegrityError:
        raise SystemExit("Не удалось сохранить пользователя; изменения отменены") from None
    print("Учётная запись обновлена; пароль в журнал не записан.")


if __name__ == "__main__":
    main()
