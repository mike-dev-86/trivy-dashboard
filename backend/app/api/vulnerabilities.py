"""
弱點狀態管理 API。

讓使用者在 Dashboard 上對每筆弱點進行人工處理：
- 更新狀態（open / accepted / false_positive / resolved）
- 新增備註說明處理原因
- 查詢備註紀錄
"""
from datetime import datetime, UTC

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.models import Vulnerability, VulnComment
from app.schemas import CommentCreate, CommentOut, StatusUpdate

router = APIRouter(prefix="/api/vulnerabilities", tags=["vulnerabilities"])

VALID_STATUSES = {"open", "accepted", "false_positive", "resolved"}


@router.patch("/{vuln_id}")
async def update_status(
    vuln_id: int,
    body: StatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    更新單一弱點的處理狀態。
    狀態變更時同步更新 updated_at 時間戳。
    """
    if body.status not in VALID_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status. Valid values: {VALID_STATUSES}",
        )

    result = await db.execute(select(Vulnerability).where(Vulnerability.id == vuln_id))
    vuln = result.scalar_one_or_none()
    if not vuln:
        raise HTTPException(status_code=404, detail="Vulnerability not found")

    vuln.status = body.status
    vuln.updated_at = datetime.now(UTC)
    await db.commit()
    return {"id": vuln_id, "status": vuln.status}


@router.post("/{vuln_id}/comments", response_model=CommentOut)
async def add_comment(
    vuln_id: int,
    body: CommentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    對某筆弱點新增備註。
    通常用來說明狀態變更的原因，例如接受風險的理由。
    """
    result = await db.execute(select(Vulnerability).where(Vulnerability.id == vuln_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Vulnerability not found")

    comment = VulnComment(
        vuln_id=vuln_id,
        user_id=int(current_user["sub"]),
        comment=body.comment,
    )
    db.add(comment)
    await db.commit()
    await db.refresh(comment)
    return comment


@router.get("/{vuln_id}/comments", response_model=list[CommentOut])
async def list_comments(
    vuln_id: int,
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    """取得某筆弱點的所有備註，依建立時間正序排列"""
    result = await db.execute(
        select(VulnComment)
        .where(VulnComment.vuln_id == vuln_id)
        .order_by(VulnComment.created_at)
    )
    return result.scalars().all()
