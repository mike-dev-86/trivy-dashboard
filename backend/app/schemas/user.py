from datetime import datetime

from pydantic import BaseModel, field_validator

VALID_ROLES = {"admin", "member"}


class UserCreate(BaseModel):
    username: str
    password: str
    role: str = "member"

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        if v not in VALID_ROLES:
            raise ValueError(f"role must be one of {VALID_ROLES}")
        return v


class UserOut(BaseModel):
    id: int
    username: str
    email: str | None
    role: str
    must_change_password: bool
    created_at: datetime

    model_config = {"from_attributes": True}
