"""Generate server-local credentials; never upload the resulting file to Git or chat."""

import argparse
import os
import re
import secrets
from pathlib import Path
from urllib.parse import urlsplit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-url", required=True, help="For example http://192.168.1.50:3000")
    parser.add_argument("--admin-email", default="admin@balance.kg")
    parser.add_argument("--output", type=Path, default=Path(".env.postgres"))
    args = parser.parse_args()
    try:
        url = urlsplit(args.site_url)
        if url.port == 0:
            raise ValueError("Port must be positive")
    except ValueError:
        parser.error("Укажите корректный --site-url с допустимым портом")
    if (
        url.scheme not in {"http", "https"}
        or not url.hostname
        or url.username
        or url.password
        or url.path not in {"", "/"}
        or url.query
        or url.fragment
        or any(character.isspace() for character in args.site_url)
        or any(character in args.site_url for character in "$'\"\\")
    ):
        parser.error("--site-url должен быть адресом сайта без пути и учётных данных")
    if (
        not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", args.admin_email)
        or len(args.admin_email) > 120
        or any(character in args.admin_email for character in "\r\n$'\"\\ ")
    ):
        parser.error("Укажите корректный --admin-email")

    settings = {
        "POSTGRES_DB": "balance",
        "POSTGRES_USER": "balance_app",
        "POSTGRES_PASSWORD": secrets.token_hex(32),
        "POSTGRES_ADMIN_PASSWORD": secrets.token_hex(32),
        "SECRET_KEY": secrets.token_hex(32),
        "ADMIN_EMAIL": args.admin_email.strip().lower(),
        "ADMIN_PASSWORD": secrets.token_urlsafe(24),
        "SITE_URL": args.site_url.rstrip("/"),
        "FRONTEND_BIND": "0.0.0.0",
        "FRONTEND_PORT": "3000",
    }
    content = "# Private server credentials. Do not commit or share this file.\n"
    content += "".join(f"{key}={value}\n" for key, value in settings.items())
    try:
        descriptor = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise SystemExit("Файл уже существует; пароли не перезаписаны") from None
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        stream.write(content)
    print(f"Создан {args.output} с правами 600; пароли в вывод не попали.")
    print("Откройте файл локально редактором, чтобы узнать ADMIN_PASSWORD.")


if __name__ == "__main__":
    main()
