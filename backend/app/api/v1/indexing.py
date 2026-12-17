"""
Indexing and code intelligence API routes.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID

from app.db.database import get_db_session
from app.api.deps import get_current_user
from app.models.models import User, Project, Repository, IndexedFile, CodeSymbol
from app.services.indexing import IndexingService, RepositorySyncService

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