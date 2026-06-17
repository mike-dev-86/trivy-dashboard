from datetime import datetime

from pydantic import BaseModel


class ScanOut(BaseModel):
    id: int
    project_id: int
    commit_sha: str | None
    branch: str | None
    scanned_at: datetime

    model_config = {"from_attributes": True}
