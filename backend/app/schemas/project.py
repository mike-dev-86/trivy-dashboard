from datetime import datetime

from pydantic import BaseModel


class ProjectCreate(BaseModel):
    gitlab_project_id: int | None = None
    name: str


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
