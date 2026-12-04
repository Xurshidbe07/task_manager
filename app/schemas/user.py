"""User schemas: separate shapes for input and output."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import BCRYPT_MAX_BYTES
from app.models.enums import Role


class UserBase(BaseModel):
    username: str = Field(min_length=2, max_length=50)
    email: EmailStr


class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=BCRYPT_MAX_BYTES)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        # max_length belgilar sonini tekshiradi, bcrypt esa baytlarni.
        # Kirill/lotin bo'lmagan harflar 1 belgida 2+ bayt egallaydi.
        if len(value.encode("utf-8")) > BCRYPT_MAX_BYTES:
            raise ValueError(f"Parol {BCRYPT_MAX_BYTES} baytdan oshmasligi kerak")
        return value


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=BCRYPT_MAX_BYTES)


class UserRead(UserBase):
    """Javobda hech qachon parol (yoki uning hashi) qaytmaydi."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    role: Role
    is_active: bool
    created_at: datetime


class UserRoleUpdate(BaseModel):
    role: Role


class UserStatusUpdate(BaseModel):
    is_active: bool


class UserList(BaseModel):
    items: list[UserRead]
    total: int
    limit: int
    offset: int
