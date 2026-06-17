"""
SBOM 上傳與掃描紀錄 API。

上傳流程：
1. GitLab CI 帶著 X-Api-Key header 和 SBOM 檔案 POST 到 /api/scans/upload
2. 驗證 API Key，找出對應的專案
3. 儲存原始 SBOM JSON
4. 解析弱點清單，套用狀態繼承後寫入資料庫
"""
import json

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user, verify_api_key
from app.db.session import get_db
from app.models.models import Project, ScanResult, Vulnerability
from app.schemas import ScanOut, VulnerabilityOut
from app.services.sbom_parser import parse_cyclonedx
from app.services.vuln_inherit import resolve_initial_status

router = APIRouter(tags=["scans"])


@router.post("/api/scans/upload")
async def upload_sbom(
    commit: str = Form(default=None),
    branch: str = Form(default=None),
    bom: UploadFile = None,
    project: Project = Depends(verify_api_key),
    db: AsyncSession = Depends(get_db),
):
    """
    接收 GitLab CI 上傳的 CycloneDX SBOM 檔案。
    驗證通過後解析弱點並寫入資料庫。
    """
    if not bom:
        raise HTTPException(status_code=400, detail="bom file is required")

    raw = await bom.read()

    try:
        sbom_json = json.loads(raw)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    scan = ScanResult(
        project_id=project.id,
        commit_sha=commit,
        branch=branch,
        raw_sbom=sbom_json,
    )
    db.add(scan)
    # flush 讓資料庫產生 scan.id，後續 Vulnerability 需要這個 id 作為 foreign key
    await db.flush()

    parsed = parse_cyclonedx(sbom_json)
    for v in parsed:
        status = await resolve_initial_status(
            db, project.id, v["cve_id"], v["package_name"]
        )
        vuln = Vulnerability(
            scan_result_id=scan.id,
            status=status,
            **v,
        )
        db.add(vuln)

    await db.commit()
    return {"scan_id": scan.id, "vulnerabilities_found": len(parsed)}


@router.get("/api/projects/{project_id}/scans", response_model=list[ScanOut])
async def list_scans(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    """列出某專案的歷史掃描紀錄，依掃描時間倒序排列"""
    result = await db.execute(
        select(ScanResult)
        .where(ScanResult.project_id == project_id)
        .order_by(ScanResult.scanned_at.desc())
    )
    return result.scalars().all()


@router.get("/api/scans/{scan_id}/vulnerabilities", response_model=list[VulnerabilityOut])
async def list_vulnerabilities(
    scan_id: int,
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    """
    取得某次掃描的弱點清單。
    依嚴重程度排序（CRITICAL → HIGH → MEDIUM → LOW）。
    """
    result = await db.execute(
        select(Vulnerability)
        .where(Vulnerability.scan_result_id == scan_id)
        .order_by(Vulnerability.severity)
    )
    return result.scalars().all()
