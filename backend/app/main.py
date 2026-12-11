import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from . import config
from .db import Base, SessionLocal, engine, get_db
from .models import Appointment, AuditLog, Doctor, Role, Specialty, User
from .schemas import (AppointmentIn, AppointmentOut, DoctorOut, LoginIn, StatusIn,
                      TokenOut, UserIn, UserOut)
from .security import (audit, hash_password, make_token, require, siem_event,
                       verify_password)
from .seed import seed


@asynccontextmanager
async def lifespan(_: FastAPI):
    if config.AUTO_CREATE_TABLES:
        Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
    yield


app = FastAPI(
    title="Клиника «Баланс» API",
    lifespan=lifespan,
    # Всё под /api, чтобы работало за прокси, который пересылает только /api/
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS,
                   allow_methods=["*"], allow_headers=["*"])

# Простое ограничение частоты запросов (на процесс): ip+ключ -> времена запросов
_hits: dict[str, deque] = defaultdict(deque)


def rate_limit(key: str, limit: int, per: int, request: Request):
    ip = request.client.host if request.client else "?"
    q = _hits[f"{key}:{ip}"]
    now = time.time()
    while q and now - q[0] > per:
        q.popleft()
    if len(q) >= limit:
        siem_event(request, "rate_limit", detail=f"key={key} limit={limit}/{per}s", status=429)
        raise HTTPException(429, "Слишком много запросов, попробуйте позже")
    q.append(now)


def appt_out(a: Appointment) -> AppointmentOut:
    return AppointmentOut(id=a.id, name=a.name, phone=a.phone,
                          specialty=a.specialty.title if a.specialty else None,
                          doctor_id=a.doctor_id, comment=a.comment,
                          status=a.status, created_at=a.created_at)


@app.get("/api", include_in_schema=False)
def api_root():
    return RedirectResponse("/api/docs")


@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(503, "База данных недоступна") from None
    return {"ok": True}


# ---------- публичные ----------
@app.get("/api/specialties", response_model=list[str])
def specialties(db: Session = Depends(get_db)):
    return [s.title for s in db.query(Specialty).order_by(Specialty.id)]


@app.get("/api/doctors", response_model=list[DoctorOut])
def doctors(db: Session = Depends(get_db)):
    return [DoctorOut(id=d.id, name=d.name, specialty=d.specialty.title,
                      experience=d.experience, image=d.image) for d in db.query(Doctor)]


@app.post("/api/appointments", status_code=201)
def create_appointment(data: AppointmentIn, request: Request, db: Session = Depends(get_db)):
    rate_limit("appt", 5, 600, request)
    sp = db.query(Specialty).filter_by(title=data.specialty).first() if data.specialty else None
    if data.doctor_id and not db.get(Doctor, data.doctor_id):
        raise HTTPException(404, "Врач не найден")
    a = Appointment(name=data.name.strip(), phone=data.phone, specialty_id=sp.id if sp else None,
                    doctor_id=data.doctor_id, comment=data.comment)
    db.add(a)
    db.commit()
    audit(db, request, "public", "appointment.create", f"id={a.id}")
    return {"id": a.id, "status": a.status}


# ---------- авторизация ----------
@app.post("/api/auth/login", response_model=TokenOut)
def login(data: LoginIn, request: Request, db: Session = Depends(get_db)):
    rate_limit("login", 10, 300, request)
    user = db.query(User).filter_by(email=data.email.lower().strip()).first()
    if not user or not user.is_active or not verify_password(data.password, user.password_hash):
        audit(db, request, data.email[:120], "login.failed")
        raise HTTPException(401, "Неверный email или пароль")
    audit(db, request, user.email, "login.ok")
    return TokenOut(access_token=make_token(user), role=user.role)


# ---------- закрытые: заявки (admin, registrar) ----------
staff = require(Role.admin, Role.registrar)


@app.get("/api/admin/appointments", response_model=list[AppointmentOut])
def list_appointments(request: Request, status: str | None = None,
                      db: Session = Depends(get_db), user: User = Depends(staff)):
    q = db.query(Appointment).order_by(Appointment.created_at.desc())
    if status:
        q = q.filter(Appointment.status == status)
    rows = [appt_out(a) for a in q.limit(500)]
    siem_event(request, "appointment_list", user.email, f"count={len(rows)}")
    return rows


@app.patch("/api/admin/appointments/{aid}", response_model=AppointmentOut)
def set_status(aid: int, data: StatusIn, request: Request,
               db: Session = Depends(get_db), user: User = Depends(staff)):
    a = db.get(Appointment, aid)
    if not a:
        raise HTTPException(404, "Заявка не найдена")
    a.status = data.status
    db.commit()
    audit(db, request, user.email, "appointment.status", f"id={aid} -> {data.status.value}")
    return appt_out(a)


@app.delete("/api/admin/appointments/{aid}", status_code=204)
def delete_appointment(aid: int, request: Request, db: Session = Depends(get_db),
                       user: User = Depends(require(Role.admin))):
    a = db.get(Appointment, aid)
    if not a:
        raise HTTPException(404, "Заявка не найдена")
    db.delete(a)
    db.commit()
    audit(db, request, user.email, "appointment.delete", f"id={aid}")


# ---------- только admin ----------
@app.get("/api/admin/users", response_model=list[UserOut])
def users(request: Request, db: Session = Depends(get_db),
          admin: User = Depends(require(Role.admin))):
    siem_event(request, "user_list", admin.email)
    return db.query(User).all()


@app.post("/api/admin/users", response_model=UserOut, status_code=201)
def create_user(data: UserIn, request: Request, db: Session = Depends(get_db),
                admin: User = Depends(require(Role.admin))):
    email = data.email.lower().strip()
    if db.query(User).filter_by(email=email).first():
        raise HTTPException(409, "Пользователь уже существует")
    u = User(email=email, password_hash=hash_password(data.password), role=data.role)
    db.add(u)
    db.commit()
    audit(db, request, admin.email, "user.create", f"{email} ({data.role.value})")
    return u


@app.get("/api/admin/audit")
def audit_log(request: Request, limit: int = 200, db: Session = Depends(get_db),
              admin: User = Depends(require(Role.admin))):
    siem_event(request, "audit_view", admin.email, f"limit={limit}")
    rows = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(min(limit, 1000))
    return [{"at": r.at, "actor": r.actor, "action": r.action, "detail": r.detail, "ip": r.ip} for r in rows]
