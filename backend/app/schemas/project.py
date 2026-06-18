from datetime import datetime

from pydantic import BaseModel, field_validator


class ProjectCreate(BaseModel):
    gitlab_project_id: int | None = None
    name: str

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("專案名稱不能為空")
        if len(v) > 100:
            raise ValueError("專案名稱不能超過 100 個字元")
        return v


class ProjectOut(BaseModel):
    id: int
    gitlab_project_id: int | None
    name: str
    api_key: str
    owner_id: int

    model_config = {"from_attributes": True}


class ProjectMemberAdd(BaseModel):
    username: str


class ProjectMemberOut(BaseModel):
    user_id: int
    username: str
    role: str
    added_at: datetime
