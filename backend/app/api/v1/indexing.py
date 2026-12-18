"""
Indexing and code intelligence API routes.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from uuid import UUID

from app.db.database import get_db_session
from app.api.deps import get_current_user
from app.models.models import (
    User, Project, Repository, IndexedFile, CodeSymbol,
    IndexJob, JobStatus, ProjectContext
)
from app.services.indexing import IndexingService, RepositorySyncService
from app.core.config import settings

router = APIRouter(prefix="/indexing", tags=["Indexing"])


@router.post("/projects/{project_id}/repositories/{repository_id}/sync", status_code=status.HTTP_202_ACCEPTED)
async def sync_repository(
    project_id: UUID,
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Sync repository with remote."""
    # Verify access
    result = await db.execute(
        select(Repository)
        .where(Repository.id == repository_id)
        .where(Repository.project_id == project_id)
    )
    repository = result.scalar_one_or_none()
    if not repository:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    sync_service = RepositorySyncService(db)
    success = await sync_service.sync_repository(repository)
    
    if not success:
        raise HTTPException(status_code=500, detail=repository.sync_error or "Sync failed")
    
    return {"status": repository.sync_status, "message": "Sync completed"}


@router.post("/projects/{project_id}/repositories/{repository_id}/index", status_code=status.HTTP_202_ACCEPTED)
async def index_repository(
    project_id: UUID,
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Index repository for code intelligence."""
    result = await db.execute(
        select(Repository)
        .where(Repository.id == repository_id)
        .where(Repository.project_id == project_id)
    )
    repository = result.scalar_one_or_none()
    if not repository:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    if repository.sync_status not in ["ready", "cloned", "outdated"]:
        raise HTTPException(status_code=400, detail="Repository must be synced first")
    
    indexing_service = IndexingService(db)
    result = await indexing_service.index_repository(repository)
    
    return {
        "status": "completed",
        "files_processed": result.files_processed,
        "symbols_extracted": result.symbols_extracted,
        "errors": result.errors[:10] if result.errors else [],
    }


@router.get("/projects/{project_id}/files")
async def list_indexed_files(
    project_id: UUID,
    repository_id: UUID = Query(None),
    path: str = Query(None),
    cursor: str = Query(None),
    limit: int = Query(50, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List indexed files."""
    # Verify project access
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    stmt = select(IndexedFile).join(Repository).where(Repository.project_id == project_id)
    
    if repository_id:
        stmt = stmt.where(IndexedFile.repository_id == repository_id)
    if path:
        stmt = stmt.where(IndexedFile.path.ilike(f"%{path}%"))
    
    stmt = stmt.order_by(IndexedFile.path).limit(limit)
    result = await db.execute(stmt)
    files = list(result.scalars().all())
    
    return {
        "items": [
            {
                "id": str(f.id),
                "path": f.path,
                "language": f.language,
                "size_bytes": f.size_bytes,
                "lines_count": f.lines_count,
                "last_indexed_at": f.last_indexed_at.isoformat() if f.last_indexed_at else None,
            }
            for f in files
        ],
        "next_cursor": None,
        "has_more": len(files) == limit,
    }


@router.get("/projects/{project_id}/symbols")
async def search_symbols(
    project_id: UUID,
    q: str = Query(..., min_length=1),
    kind: str = Query(None),
    repository_id: UUID = Query(None),
    limit: int = Query(20, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Search code symbols by name."""
    indexing_service = IndexingService(db)
    
    # Get repositories for project
    repos_result = await db.execute(
        select(Repository.id).where(Repository.project_id == project_id)
    )
    repo_ids = [r[0] for r in repos_result.all()]
    
    if not repo_ids:
        return {"items": []}
    
    if repository_id and repository_id not in repo_ids:
        raise HTTPException(status_code=403, detail="Repository not in project")
    
    search_repo_id = repository_id or repo_ids[0]
    symbols = await indexing_service.search_symbols(search_repo_id, q, kind, limit)
    
    return {
        "items": [
            {
                "id": str(s.id),
                "name": s.name,
                "qualified_name": s.qualified_name,
                "kind": s.kind,
                "signature": s.signature,
                "docstring": s.docstring,
                "start_line": s.start_line,
                "end_line": s.end_line,
                "file_path": "",  # Would need join
            }
            for s in symbols
        ]
    }


@router.post("/projects/{project_id}/search")
async def semantic_search(
    project_id: UUID,
    request: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Semantic code search using embeddings."""
    query = request.get("query", "")
    if not query:
        raise HTTPException(status_code=400, detail="Query is required")
    
    repository_id = request.get("repository_id")
    limit = request.get("limit", 20)
    
    indexing_service = IndexingService(db)
    
    # Get repositories for project
    repos_result = await db.execute(
        select(Repository.id).where(Repository.project_id == project_id)
    )
    repo_ids = [r[0] for r in repos_result.all()]
    
    if not repo_ids:
        return {"items": []}
    
    search_repo_id = repository_id or repo_ids[0]
    if repository_id and repository_id not in repo_ids:
        raise HTTPException(status_code=403, detail="Repository not in project")
    
    results = await indexing_service.semantic_search(search_repo_id, query, limit=limit)
    
    return {
        "items": [
            {
                "type": "text",
                "score": 0.0,  # Would calculate from distance
                "file_path": r.get("path", ""),
                "line_start": r.get("start_line", 0),
                "line_end": r.get("end_line", 0),
                "content": r.get("chunk_text", ""),
            }
            for r in results
        ]
    }


# ============================================================================
# Indexing Job Routes
# ============================================================================

@router.post("/projects/{project_id}/index/jobs", status_code=status.HTTP_201_CREATED)
async def create_indexing_job(
    project_id: UUID,
    repository_id: UUID = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new indexing job."""
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    repo_id = None
    if repository_id:
        repo_result = await db.execute(
            select(Repository)
            .where(Repository.id == repository_id)
            .where(Repository.project_id == project_id)
        )
        repository = repo_result.scalar_one_or_none()
        if not repository:
            raise HTTPException(status_code=404, detail="Repository not found in project")
        repo_id = repository.id
    
    indexing_service = IndexingService(db)
    job = await indexing_service.create_index_job(project_id, JobType.INDEX, repo_id)
    
    return {
        "job_id": str(job.id),
        "status": job.status,
        "job_type": job.job_type,
        "repository_id": str(job.repository_id) if job.repository_id else None,
    }


@router.get("/projects/{project_id}/index/jobs/{job_id}")
async def get_indexing_job(
    project_id: UUID,
    job_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get indexing job status and progress."""
    result = await db.execute(select(IndexJob).where(IndexJob.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.project_id != project_id:
        raise HTTPException(status_code=403, detail="Job does not belong to project")
    
    return {
        "job_id": str(job.id),
        "project_id": str(job.project_id),
        "repository_id": str(job.repository_id) if job.repository_id else None,
        "job_type": job.job_type,
        "status": job.status,
        "progress_percent": job.progress_percent,
        "total_files": job.total_files,
        "files_processed": job.files_processed,
        "files_changed": job.files_changed,
        "symbols_extracted": job.symbols_extracted,
        "embeddings_generated": job.embeddings_generated,
        "errors": job.errors,
        "error": job.error,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


@router.get("/projects/{project_id}/index/jobs")
async def list_indexing_jobs(
    project_id: UUID,
    cursor: str = Query(None),
    limit: int = Query(20, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """List indexing jobs for a project."""
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    stmt = select(IndexJob).where(IndexJob.project_id == project_id).order_by(
        IndexJob.created_at.desc()
    ).limit(limit)
    
    result = await db.execute(stmt)
    jobs = list(result.scalars().all())
    
    return {
        "items": [
            {
                "job_id": str(j.id),
                "job_type": j.job_type,
                "status": j.status,
                "progress_percent": j.progress_percent,
                "repository_id": str(j.repository_id) if j.repository_id else None,
                "total_files": j.total_files,
                "files_processed": j.files_processed,
                "files_changed": j.files_changed,
                "symbols_extracted": j.symbols_extracted,
                "embeddings_generated": j.embeddings_generated,
                "errors": j.errors,
                "error": j.error,
                "started_at": j.started_at.isoformat() if j.started_at else None,
                "completed_at": j.completed_at.isoformat() if j.completed_at else None,
                "created_at": j.created_at.isoformat(),
            }
            for j in jobs
        ],
        "next_cursor": None,
        "has_more": len(jobs) == limit,
    }


@router.post("/projects/{project_id}/index/jobs/{job_id}/cancel")
async def cancel_indexing_job(
    project_id: UUID,
    job_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Cancel an indexing job."""
    result = await db.execute(select(IndexJob).where(IndexJob.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.project_id != project_id:
        raise HTTPException(status_code=403, detail="Job does not belong to project")
    
    if job.status == JobStatus.COMPLETED:
        return {"status": job.status, "message": "Job already completed"}
    
    job.status = JobStatus.CANCELLED
    job.completed_at = datetime.now(timezone.utc)
    await db.flush()
    
    return {"status": job.status, "message": "Job cancelled"}


# ============================================================================
# Project Context Routes
# ============================================================================

from app.models.models import ProjectContext
from app.core.config import settings
from datetime import timezone

@router.get("/projects/{project_id}/context")
async def get_project_context(
    project_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get persistent AI context settings for a project."""
    result = await db.execute(
        select(ProjectContext).where(ProjectContext.project_id == project_id)
    )
    context = result.scalar_one_or_none()
    
    if not context:
        return {
            "project_id": str(project_id),
            "system_prompt": None,
            "selected_model": None,
            "provider_type": None,
            "include_symbols": True,
            "include_memory": True,
            "max_context_files": 5,
            "max_context_symbols": 20,
            "auto_index_enabled": True,
            "context_settings": {},
        }
    
    return {
        "context_id": str(context.id),
        "project_id": str(context.project_id),
        "name": context.name,
        "description": context.description,
        "system_prompt": context.system_prompt,
        "selected_model": context.selected_model,
        "provider_type": context.provider_type,
        "include_symbols": context.include_symbols,
        "include_memory": context.include_memory,
        "max_context_files": context.max_context_files,
        "max_context_symbols": context.max_context_symbols,
        "auto_index_enabled": context.auto_index_enabled,
        "context_settings": context.context_settings,
        "is_active": context.is_active,
        "created_at": context.created_at.isoformat(),
        "updated_at": context.updated_at.isoformat(),
    }


@router.post("/projects/{project_id}/context")
async def upsert_project_context(
    project_id: UUID,
    request: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create or update persistent AI context settings for a project."""
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    existing_result = await db.execute(
        select(ProjectContext).where(ProjectContext.project_id == project_id)
    )
    context = existing_result.scalar_one_or_none()
    
    if context:
        for field_name in ["name", "description", "system_prompt", "selected_model",
                           "provider_type", "include_symbols", "include_memory",
                           "max_context_files", "max_context_symbols", "auto_index_enabled",
                           "context_settings", "is_active"]:
            if field_name in request:
                setattr(context, field_name, request[field_name])
        await db.flush()
    else:
        context = ProjectContext(
            project_id=project_id,
            name=request.get("name", "default"),
            description=request.get("description"),
            system_prompt=request.get("system_prompt"),
            selected_model=request.get("selected_model"),
            provider_type=request.get("provider_type"),
            include_symbols=request.get("include_symbols", True),
            include_memory=request.get("include_memory", True),
            max_context_files=request.get("max_context_files", 5),
            max_context_symbols=request.get("max_context_symbols", 20),
            auto_index_enabled=request.get("auto_index_enabled", True),
            context_settings=request.get("context_settings", {}),
            is_active=request.get("is_active", True),
        )
        db.add(context)
        await db.flush()
        await db.refresh(context)
    
    return {
        "context_id": str(context.id),
        "project_id": str(context.project_id),
        "message": "Context settings saved",
    }