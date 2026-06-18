"""
SBOM 上傳與掃描紀錄 API。

上傳端點：
  POST /api/scans/upload                       — GitLab CI，X-Api-Key 驗證
  POST /api/projects/{project_id}/scans/upload — 直接上傳，JWT 驗證

上傳完成後會觸發背景任務，自動向 NIST NVD 補全 severity 為 null 的弱點等級。
"""
import io
import json
from datetime import datetime, UTC

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user, verify_api_key
from app.db.session import AsyncSessionLocal, get_db
from app.models.models import Project, ProjectMember, SbomComponent, ScanResult, Vulnerability
from app.schemas import ComponentOut, ScanOut, VulnerabilityOut
from app.schemas.vulnerability import VulnerabilityGlobalOut
from app.services.sbom_parser import (
    CYCLONEDX,
    SPDX,
    detect_format,
    extract_components,
    parse_vulnerabilities,
)
from app.services.vuln_inherit import resolve_initial_status

router = APIRouter(tags=["scans"])

MAX_SBOM_BYTES = 50 * 1024 * 1024
VALID_FORMATS = {CYCLONEDX, SPDX}


# ---------------------------------------------------------------------------
# Background NVD enrichment
# ---------------------------------------------------------------------------

async def _enrich_severities(scan_id: int) -> None:
    """
    背景任務：對 severity 為 null 的弱點，逐一向 NIST NVD API 查詢 CVSS 嚴重程度並回寫 DB。
    使用程序內快取 + 限速 sleep，避免超出 NVD rate limit。
    任務完成後設 ScanResult.nvd_enriched = True。
    """
    from app.services.nvd import get_severity

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Vulnerability).where(
                Vulnerability.scan_result_id == scan_id,
                Vulnerability.severity.is_(None),
            )
        )
        vulns = result.scalars().all()

        seen: dict[str, str | None] = {}
        for vuln in vulns:
            if vuln.cve_id not in seen:
                seen[vuln.cve_id] = await get_severity(vuln.cve_id)
            sev = seen[vuln.cve_id]
            if sev:
                vuln.severity = sev
                vuln.updated_at = datetime.now(UTC)

        # 標記此掃描已完成 NVD 補全（無論是否找到等級）
        scan_res = await db.execute(select(ScanResult).where(ScanResult.id == scan_id))
        scan = scan_res.scalar_one_or_none()
        if scan:
            scan.nvd_enriched = True

        await db.commit()


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _validate_sbom(raw: bytes, forced_format: str | None) -> tuple[dict, str]:
    if len(raw) > MAX_SBOM_BYTES:
        raise HTTPException(status_code=413, detail="檔案過大，上限為 50 MB")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="無效的 JSON 格式")
    if not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="SBOM 必須是 JSON 物件")
    if forced_format:
        fmt = forced_format
    else:
        try:
            fmt = detect_format(data)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return data, fmt


async def _persist_scan(
    db: AsyncSession,
    project_id: int,
    sbom_json: dict,
    fmt: str,
    commit: str | None,
    branch: str | None,
) -> tuple[ScanResult, int]:
    scan = ScanResult(
        project_id=project_id,
        commit_sha=commit or None,
        branch=branch or None,
        sbom_format=fmt,
        raw_sbom=sbom_json,
    )
    db.add(scan)
    await db.flush()

    parsed_vulns = parse_vulnerabilities(sbom_json, fmt)
    for v in parsed_vulns:
        status = await resolve_initial_status(db, project_id, v["cve_id"], v["package_name"])
        db.add(Vulnerability(scan_result_id=scan.id, status=status, **v))

    for c in extract_components(sbom_json, fmt):
        db.add(SbomComponent(scan_result_id=scan.id, **c))

    await db.commit()
    return scan, len(parsed_vulns)


async def _get_accessible_project(
    project_id: int,
    current_user: dict,
    db: AsyncSession,
) -> Project:
    if current_user.get("role") == "admin":
        stmt = select(Project).where(Project.id == project_id)
    else:
        stmt = (
            select(Project)
            .join(ProjectMember, ProjectMember.project_id == Project.id)
            .where(
                Project.id == project_id,
                ProjectMember.user_id == int(current_user["sub"]),
            )
        )
    result = await db.execute(stmt)
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _parse_format_field(format_field: str | None) -> str | None:
    if not format_field or format_field == "auto":
        return None
    normalized = format_field.lower()
    if normalized not in VALID_FORMATS:
        raise HTTPException(
            status_code=400,
            detail=f"不支援的格式：{format_field}，有效值為 auto、cyclonedx、spdx",
        )
    return normalized


# ---------------------------------------------------------------------------
# Upload endpoints
# ---------------------------------------------------------------------------

@router.post("/api/scans/upload")
async def upload_sbom(
    background_tasks: BackgroundTasks,
    commit: str = Form(default=None),
    branch: str = Form(default=None),
    format_: str = Form(default=None),
    bom: UploadFile = None,
    project: Project = Depends(verify_api_key),
    db: AsyncSession = Depends(get_db),
):
    """GitLab CI 上傳端點（X-Api-Key 驗證）。"""
    if not bom:
        raise HTTPException(status_code=400, detail="請提供 bom 檔案")
    forced_fmt = _parse_format_field(format_)
    sbom_json, detected_fmt = _validate_sbom(await bom.read(), forced_fmt)
    scan, vuln_count = await _persist_scan(db, project.id, sbom_json, detected_fmt, commit, branch)
    background_tasks.add_task(_enrich_severities, scan.id)
    return {"scan_id": scan.id, "format": detected_fmt, "vulnerabilities_found": vuln_count}


@router.post("/api/projects/{project_id}/scans/upload")
async def upload_sbom_direct(
    project_id: int,
    background_tasks: BackgroundTasks,
    commit: str = Form(default=None),
    branch: str = Form(default=None),
    format_: str = Form(default=None),
    bom: UploadFile = None,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """登入使用者直接上傳端點（JWT 驗證）。"""
    project = await _get_accessible_project(project_id, current_user, db)
    if not bom:
        raise HTTPException(status_code=400, detail="請選擇 SBOM 檔案")
    if not (bom.filename or "").lower().endswith(".json"):
        raise HTTPException(status_code=400, detail="僅接受 .json 格式的檔案")
    forced_fmt = _parse_format_field(format_)
    sbom_json, detected_fmt = _validate_sbom(await bom.read(), forced_fmt)
    scan, vuln_count = await _persist_scan(db, project.id, sbom_json, detected_fmt, commit, branch)
    background_tasks.add_task(_enrich_severities, scan.id)
    return {"scan_id": scan.id, "format": detected_fmt, "vulnerabilities_found": vuln_count}


# ---------------------------------------------------------------------------
# Query endpoints
# ---------------------------------------------------------------------------

@router.get("/api/projects/{project_id}/scans", response_model=list[ScanOut])
async def list_scans(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    result = await db.execute(
        select(ScanResult)
        .where(ScanResult.project_id == project_id)
        .order_by(ScanResult.scanned_at.desc())
    )
    return result.scalars().all()


@router.get("/api/scans/{scan_id}", response_model=ScanOut)
async def get_scan(
    scan_id: int,
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    result = await db.execute(select(ScanResult).where(ScanResult.id == scan_id))
    scan = result.scalar_one_or_none()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    return scan


@router.get("/api/scans/{scan_id}/components", response_model=list[ComponentOut])
async def list_components(
    scan_id: int,
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    result = await db.execute(
        select(SbomComponent)
        .where(SbomComponent.scan_result_id == scan_id)
        .order_by(SbomComponent.name)
    )
    return result.scalars().all()


@router.get("/api/scans/{scan_id}/vulnerabilities", response_model=list[VulnerabilityOut])
async def list_vulnerabilities(
    scan_id: int,
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    result = await db.execute(
        select(Vulnerability)
        .where(Vulnerability.scan_result_id == scan_id)
        .order_by(Vulnerability.severity)
    )
    return result.scalars().all()


# ---------------------------------------------------------------------------
# Global vulnerability list
# ---------------------------------------------------------------------------

@router.get("/api/vulnerabilities", response_model=list[VulnerabilityGlobalOut])
async def list_all_vulnerabilities(
    severity: str | None = Query(default=None),
    status: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """跨所有專案的弱點清單，管理員可見全部，一般使用者只見自己有權限的專案。"""
    user_id = int(current_user["sub"])
    is_admin = current_user.get("role") == "admin"

    if is_admin:
        stmt = (
            select(
                Vulnerability,
                ScanResult.project_id,
                ScanResult.scanned_at,
                Project.name.label("project_name"),
            )
            .join(ScanResult, Vulnerability.scan_result_id == ScanResult.id)
            .join(Project, ScanResult.project_id == Project.id)
        )
    else:
        stmt = (
            select(
                Vulnerability,
                ScanResult.project_id,
                ScanResult.scanned_at,
                Project.name.label("project_name"),
            )
            .join(ScanResult, Vulnerability.scan_result_id == ScanResult.id)
            .join(Project, ScanResult.project_id == Project.id)
            .join(ProjectMember, ProjectMember.project_id == Project.id)
            .where(ProjectMember.user_id == user_id)
        )

    if severity:
        stmt = stmt.where(Vulnerability.severity == severity.upper())
    if status:
        stmt = stmt.where(Vulnerability.status == status)

    stmt = stmt.order_by(
        Vulnerability.severity.nulls_last(),
        ScanResult.scanned_at.desc(),
    )

    rows = await db.execute(stmt)
    results = []
    for vuln, project_id, scanned_at, project_name in rows:
        results.append(
            VulnerabilityGlobalOut(
                id=vuln.id,
                scan_result_id=vuln.scan_result_id,
                project_id=project_id,
                project_name=project_name,
                cve_id=vuln.cve_id,
                package_name=vuln.package_name,
                package_version=vuln.package_version,
                severity=vuln.severity,
                fix_version=vuln.fix_version,
                status=vuln.status,
                updated_at=vuln.updated_at,
                scanned_at=scanned_at,
            )
        )
    return results


# ---------------------------------------------------------------------------
# Excel export
# ---------------------------------------------------------------------------

@router.get("/api/scans/{scan_id}/export/excel")
async def export_excel(
    scan_id: int,
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    """匯出掃描結果為 Excel（兩個工作表：弱點清單 + SBOM 套件清單）。"""
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill

    scan_res = await db.execute(select(ScanResult).where(ScanResult.id == scan_id))
    scan = scan_res.scalar_one_or_none()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")

    vuln_res = await db.execute(
        select(Vulnerability)
        .where(Vulnerability.scan_result_id == scan_id)
        .order_by(Vulnerability.severity)
    )
    vulns = vuln_res.scalars().all()

    comp_res = await db.execute(
        select(SbomComponent)
        .where(SbomComponent.scan_result_id == scan_id)
        .order_by(SbomComponent.name)
    )
    comps = comp_res.scalars().all()

    wb = openpyxl.Workbook()

    _SEV_FILLS = {
        "CRITICAL": PatternFill("solid", fgColor="3B0000"),
        "HIGH":     PatternFill("solid", fgColor="3B1A00"),
        "MEDIUM":   PatternFill("solid", fgColor="3B3000"),
        "LOW":      PatternFill("solid", fgColor="002233"),
    }
    _SEV_FONTS = {
        "CRITICAL": Font(bold=True, color="FF4444"),
        "HIGH":     Font(bold=True, color="FF8800"),
        "MEDIUM":   Font(bold=True, color="FFDD00"),
        "LOW":      Font(bold=True, color="4488FF"),
    }
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="1E293B")
    center = Alignment(horizontal="center", vertical="center")

    def _style_header(ws, headers: list[str], col_widths: list[int]) -> None:
        ws.append(headers)
        for cell, width in zip(ws[1], col_widths):
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = center
            ws.column_dimensions[cell.column_letter].width = width
        ws.row_dimensions[1].height = 20

    ws_v = wb.active
    ws_v.title = "弱點清單"
    _style_header(ws_v, ["嚴重程度", "CVE ID", "套件名稱", "版本", "修復版本", "狀態"],
                  [12, 18, 28, 14, 20, 14])
    for vuln in vulns:
        ws_v.append([
            vuln.severity or "",
            vuln.cve_id,
            vuln.package_name,
            vuln.package_version or "",
            vuln.fix_version or "",
            vuln.status,
        ])
        sev = (vuln.severity or "").upper()
        if sev in _SEV_FILLS:
            for cell in ws_v[ws_v.max_row]:
                cell.fill = _SEV_FILLS[sev]
            ws_v[ws_v.max_row][0].font = _SEV_FONTS[sev]

    ws_c = wb.create_sheet("SBOM 套件清單")
    _style_header(ws_c, ["套件名稱", "版本", "供應商", "類型", "PURL"],
                  [30, 14, 28, 12, 60])
    for comp in comps:
        ws_c.append([
            comp.name,
            comp.version or "",
            comp.supplier or "",
            comp.type or "",
            comp.purl or "",
        ])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    filename = f"scan_{scan_id}_sbom.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
