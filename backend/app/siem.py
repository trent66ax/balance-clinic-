"""События безопасности для SIEM (Wazuh, участник 7).

Формат — «контракт логов» SIEM: одна строка JSON UTF-8 на событие,
поля app="clinic", event, client_ip, user_id, timestamp.
Агент Wazuh читает файл SIEM_LOG_FILE (в Docker это том clinic_backend_logs).
Пароли, JWT, диагнозы, ФИО пациентов и тела запросов сюда не пишутся.
"""
import json
import logging
import os
import sys
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler

APP_NAME = "clinic"
SERVICE = "backend"

# Имена действий журнала аудита (БД) -> имена событий по контракту SIEM
EVENT_NAMES = {
    "login.failed": "auth_failure",
    "login.ok": "login_success",
    "appointment.create": "appointment_created",
    "appointment.status": "appointment_status_changed",
    "appointment.delete": "appointment_deleted",
    "user.create": "user_created",
}

_logger = logging.getLogger("clinic.siem")
_logger.setLevel(logging.INFO)
_logger.propagate = False


def configure(path: str | None = None) -> None:
    """Куда писать события: в файл (если задан и доступен) или в stdout."""
    for old in list(_logger.handlers):
        _logger.removeHandler(old)
        old.close()
    handler: logging.Handler | None = None
    if path:
        try:
            handler = RotatingFileHandler(path, maxBytes=10 * 1024 * 1024,
                                          backupCount=3, encoding="utf-8")
        except OSError as exc:
            print(f"SIEM: не удалось открыть {path} ({exc}), пишу в stdout", file=sys.stderr)
    if handler is None:
        handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    _logger.addHandler(handler)


def event(name: str, *, user_id: str = "", client_ip: str = "", detail: str = "",
          status: int | None = None, path: str = "", method: str = "") -> None:
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "app": APP_NAME,
        "service": SERVICE,
        "event": EVENT_NAMES.get(name, name),
        "client_ip": client_ip,
        "user_id": user_id[:120],
        "detail": detail[:300],
    }
    if status is not None:
        record["status"] = status
    if path:
        record["path"] = path[:200]
    if method:
        record["method"] = method
    try:
        _logger.info(json.dumps(record, ensure_ascii=False))
    except Exception:  # журнал SIEM никогда не должен ронять запрос
        pass


configure(os.getenv("SIEM_LOG_FILE"))
