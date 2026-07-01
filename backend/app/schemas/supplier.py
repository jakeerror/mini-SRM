import re

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator

_INN_RE = re.compile(r"^\d{10}$|^\d{12}$")


class SupplierBase(BaseModel):
    name: str
    inn: str
    contact_person: str | None = None
    phone: str | None = None
    email: EmailStr | None = None

    @field_validator("inn")
    @classmethod
    def validate_inn(cls, v: str) -> str:
        if not _INN_RE.match(v):
            raise ValueError("INN must be 10 or 12 digits")
        return v


class SupplierCreate(SupplierBase):
    pass


class SupplierUpdate(SupplierBase):
    pass


class SupplierRead(SupplierBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
