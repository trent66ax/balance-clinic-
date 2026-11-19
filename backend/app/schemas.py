import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .models import Role, Status


class AppointmentIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    phone: str
    specialty: str | None = None
    doctor_id: int | None = None
    comment: str = Field(default="", max_length=1000)

    @field_validator("phone")
    @classmethod
    def kg_phone(cls, v: str) -> str:
        digits = re.sub(r"\D", "", v)
        if digits.startswith("0") and len(digits) == 10:
            digits = "996" + digits[1:]
        elif len(digits) == 9:
            digits = "996" + digits
        if not re.fullmatch(r"996\d{9}", digits):
            raise ValueError("Введите номер Кыргызстана: +996 XXX XX-XX-XX")
        return "+" + digits


class AppointmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    phone: str
    specialty: str | None = None
    doctor_id: int | None
    comment: str
    status: Status
    created_at: datetime


class StatusIn(BaseModel):
    status: Status


class DoctorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    specialty: str
    experience: str
    image: str


class LoginIn(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    role: Role


class UserIn(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=12, max_length=72)
    role: Role

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Введите корректный email")
        return value

    @field_validator("password")
    @classmethod
    def bcrypt_length(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Пароль должен занимать не более 72 байт UTF-8")
        return value


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    role: Role
    is_active: bool
