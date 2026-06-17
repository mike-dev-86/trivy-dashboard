"""
弱點狀態繼承邏輯。

新一批掃描結果寫入時，若同一個專案的同一個 (cve_id, package_name)
在前一次掃描已被人工標記為 accepted 或 false_positive，
自動繼承該狀態，避免每次掃描後都要重新人工處理同一筆弱點。
"""
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import ScanResult, Vulnerability

# 只有這兩個狀態需要繼承：
# - accepted：已知風險，刻意接受
# - false_positive：確認為誤報
# open 和 resolved 不繼承，讓每次掃描重新判斷
INHERITABLE_STATUSES = {"accepted", "false_positive"}


async def resolve_initial_status(
    db: AsyncSession,
    project_id: int,
    cve_id: str,
    package_name: str,
) -> str:
    """
    查詢同專案最近一筆含有相同 (cve_id, package_name) 的弱點狀態。
    若狀態屬於可繼承的類型則回傳該狀態，否則回傳 'open'。

    Args:
        db: 資料庫 session
        project_id:   專案 ID
        cve_id:       CVE 編號，例如 CVE-2024-1234
        package_name: 套件名稱，例如 django

    Returns:
        str: 'accepted' | 'false_positive' | 'open'
    """
    stmt = (
        select(Vulnerability.status)
        .join(ScanResult, Vulnerability.scan_result_id == ScanResult.id)
        .where(
            ScanResult.project_id == project_id,
            Vulnerability.cve_id == cve_id,
            Vulnerability.package_name == package_name,
        )
        # 取最新一筆掃描的狀態
        .order_by(desc(ScanResult.scanned_at))
        .limit(1)
    )
    result = await db.execute(stmt)
    previous_status = result.scalar_one_or_none()

    if previous_status in INHERITABLE_STATUSES:
        return previous_status
    return "open"