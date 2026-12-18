from pydantic import BaseModel, EmailStr, Field
from app.api.schemas.common import ORMModel


class CustomerCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=32)


class AgentCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=32)


class AccountResponse(ORMModel):
    id: int
    full_name: str
    email: str
    phone: str
    verification_level: str | None = None
    is_blocked: bool | None = None
