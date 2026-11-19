from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from . import config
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


def audit(db: Session, request: Request, actor: str, action: str, detail: str = ""):
    ip = request.client.host if request.client else ""
    db.add(AuditLog(actor=actor, action=action, detail=detail[:300], ip=ip))
    db.commit()


def current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    if not cred:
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
        raise HTTPException(401, "Недействительный токен")
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(401, "Пользователь не найден")
    return user


def require(*roles: Role):
    """RBAC: пропускает только перечисленные роли."""
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, "Недостаточно прав")
        return user
    return dep
