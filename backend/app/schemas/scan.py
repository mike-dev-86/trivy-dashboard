from datetime import datetime

from pydantic import BaseModel


class ScanOut(BaseModel):
    id: int
    project_id: int
    commit_sha: str | None
    branch: str | None
    sbom_format: str | None
    nvd_enriched: bool
    scanned_at: datetime

    model_config = {"from_attributes": True}


class ComponentOut(BaseModel):
    name: str
    version: str | None
    supplier: str | None
    purl: str | None
    type: str | None

    model_config = {"from_attributes": True}
