from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from . import config, siem
from .db import get_db
from .models import AuditLog, Role, User

bearer = HTTPBearer(auto_error=False)


def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_password(p: str, h: str) -> bool:
    try:
        return bcrypt.checkpw(p.encode(), h.encode())
    except ValueError:
        return False


def make_token(user: User) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=config.TOKEN_TTL_MIN)
    return jwt.encode({"sub": str(user.id), "role": user.role.value, "exp": exp},
                      config.SECRET_KEY, algorithm="HS256")


def client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


def siem_event(request: Request, name: str, actor: str = "", detail: str = "",
               status: int | None = None):
    """Событие только для SIEM (без записи в БД): отказы доступа, лимиты и т.п."""
    siem.event(name, user_id=actor, client_ip=client_ip(request), detail=detail,
               status=status, path=request.url.path, method=request.method)


def audit(db: Session, request: Request, actor: str, action: str, detail: str = ""):
    ip = client_ip(request)
    db.add(AuditLog(actor=actor, action=action, detail=detail[:300], ip=ip))
    db.commit()
    siem_event(request, action, actor, detail)


def current_user(request: Request,
                 cred: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    if not cred:
        siem_event(request, "auth_missing_token", status=401)
        raise HTTPException(401, "Требуется авторизация")
    try:
        data = jwt.decode(
            cred.credentials,
            config.SECRET_KEY,
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
        user_id = int(data["sub"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        siem_event(request, "auth_invalid_token", status=401)
        raise HTTPException(401, "Недействительный токен")
    user = db.get(User, user_id)
    if not user or not user.is_active:
        siem_event(request, "auth_inactive_user", detail=f"user_id={user_id}", status=401)
        raise HTTPException(401, "Пользователь не найден")
    return user


def require(*roles: Role):
    """RBAC: пропускает только перечисленные роли."""
    def dep(request: Request, user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            need = ",".join(r.value for r in roles)
            siem_event(request, "access_denied", user.email,
                       f"role={user.role.value} need={need}", status=403)
            raise HTTPException(403, "Недостаточно прав")
        return user
    return dep
