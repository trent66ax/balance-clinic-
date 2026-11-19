from sqlalchemy.orm import Session

from . import config
from .models import Doctor, Role, Specialty, User
from .schemas import UserIn
from .security import hash_password

IMG = "https://images.unsplash.com/"
DOCTORS = [
    ("Анна Власова", "Терапевт", "12 лет опыта", IMG + "photo-1659353888906-adb3e0041693?auto=format&fit=crop&q=85&w=700"),
    ("Михаил Соколов", "Кардиолог", "15 лет опыта", ""),
    ("Елена Миронова", "Педиатр", "9 лет опыта", IMG + "photo-1594824476967-48c8b964273f?auto=format&fit=crop&q=85&w=700"),
]
SPECIALTIES = ["Терапия", "Педиатрия", "Кардиология", "Неврология"]


def seed(db: Session):
    if not db.query(User).first():
        # No published/default administrator password, including on first deployment.
        try:
            admin = UserIn(
                email=config.ADMIN_EMAIL,
                password=config.ADMIN_PASSWORD,
                role=Role.admin,
            )
        except ValueError:
            raise RuntimeError(
                "Для первой учётной записи задайте ADMIN_EMAIL и ADMIN_PASSWORD "
                "(не менее 12 символов, не более 72 байт UTF-8)"
            ) from None
        db.add(User(email=admin.email, password_hash=hash_password(admin.password), role=admin.role))
    if not db.query(Specialty).first():
        db.add_all(Specialty(title=t) for t in SPECIALTIES)
        db.flush()
    if not db.query(Doctor).first():
        titles = {"Терапевт": "Терапия", "Кардиолог": "Кардиология", "Педиатр": "Педиатрия"}
        for name, role, exp, img in DOCTORS:
            sp = db.query(Specialty).filter_by(title=titles[role]).one()
            db.add(Doctor(name=name, experience=exp, image=img, specialty_id=sp.id))
    db.commit()
