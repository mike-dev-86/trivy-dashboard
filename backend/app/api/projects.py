"""
專案管理 API。

權限規則：
- 只有專案成員（owner 或 member）可以查看專案
- 只有 owner 可以新增 / 移除成員
- admin 可以存取所有專案
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.models import Project, ProjectMember, User
from app.schemas import ProjectCreate, ProjectMemberAdd, ProjectMemberOut, ProjectOut

router = APIRouter(prefix="/api/projects", tags=["projects"])


async def _get_accessible_project(
    project_id: int,
    current_user: dict,
    db: AsyncSession,
) -> Project:
    """取得使用者有權存取的專案，不存在或無權限一律回傳 404。"""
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


async def _require_owner(
    project: Project,
    current_user: dict,
    db: AsyncSession,
) -> None:
    """確認使用者是該專案的 owner（admin 可繞過）。"""
    if current_user.get("role") == "admin":
        return
    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == int(current_user["sub"]),
            ProjectMember.role == "owner",
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Project owner required")


@router.get("", response_model=list[ProjectOut])
async def list_projects(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """列出目前使用者有權存取的專案（admin 看全部）。"""
    if current_user.get("role") == "admin":
        stmt = select(Project).order_by(Project.created_at.desc())
    else:
        stmt = (
            select(Project)
            .join(ProjectMember, ProjectMember.project_id == Project.id)
            .where(ProjectMember.user_id == int(current_user["sub"]))
            .order_by(Project.created_at.desc())
        )
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("", response_model=ProjectOut)
async def create_project(
    body: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """新增專案，建立者自動成為 owner 並加入 project_members。"""
    if body.gitlab_project_id is not None:
        existing = await db.execute(
            select(Project).where(Project.gitlab_project_id == body.gitlab_project_id)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Project already exists")

    project = Project(
        gitlab_project_id=body.gitlab_project_id,
        name=body.name,
        owner_id=int(current_user["sub"]),
    )
    db.add(project)
    await db.flush()

    membership = ProjectMember(
        project_id=project.id,
        user_id=int(current_user["sub"]),
        role="owner",
    )
    db.add(membership)
    await db.commit()
    await db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return await _get_accessible_project(project_id, current_user, db)


@router.get("/{project_id}/members", response_model=list[ProjectMemberOut])
async def list_members(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """列出專案成員（需有專案存取權）。"""
    await _get_accessible_project(project_id, current_user, db)

    result = await db.execute(
        select(ProjectMember)
        .options(selectinload(ProjectMember.user))
        .where(ProjectMember.project_id == project_id)
    )
    members = result.scalars().all()
    return [
        ProjectMemberOut(
            user_id=m.user_id,
            username=m.user.username,
            role=m.role,
            added_at=m.added_at,
        )
        for m in members
    ]


@router.post("/{project_id}/members", response_model=ProjectMemberOut)
async def add_member(
    project_id: int,
    body: ProjectMemberAdd,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """新增專案成員（僅 owner / admin 可操作）。"""
    project = await _get_accessible_project(project_id, current_user, db)
    await _require_owner(project, current_user, db)

    user_result = await db.execute(select(User).where(User.username == body.username))
    target_user = user_result.scalar_one_or_none()
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")

    existing = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == target_user.id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="User is already a member")

    member = ProjectMember(
        project_id=project_id,
        user_id=target_user.id,
        role="member",
    )
    db.add(member)
    await db.commit()
    await db.refresh(member)
    return ProjectMemberOut(
        user_id=member.user_id,
        username=target_user.username,
        role=member.role,
        added_at=member.added_at,
    )


@router.delete("/{project_id}/members/{user_id}", status_code=204)
async def remove_member(
    project_id: int,
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """移除專案成員（owner 不可移除自己）。"""
    project = await _get_accessible_project(project_id, current_user, db)
    await _require_owner(project, current_user, db)

    if user_id == project.owner_id:
        raise HTTPException(status_code=400, detail="Cannot remove the project owner")

    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user_id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    await db.delete(member)
    await db.commit()
