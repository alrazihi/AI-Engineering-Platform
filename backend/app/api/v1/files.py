"""
File operations API routes.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID
from pathlib import Path
from typing import Optional, List
import os

from app.db.database import get_db_session
from app.api.deps import get_current_user, _verify_project_access
from app.models.models import User, Project, Repository
from app.core.config import settings

router = APIRouter(prefix="/projects/{project_id}/files", tags=["Files"])


def _get_project_root(project_id: UUID) -> Path:
    """Get the project root directory."""
    return Path(settings.projects_root) / str(project_id)


def _get_repo_path(project_id: UUID, repository_id: Optional[UUID] = None) -> Optional[Path]:
    """Get the repository path for a project."""
    repos_root = _get_project_root(project_id) / "repos"
    if not repos_root.exists():
        return None

    repos = list(repos_root.iterdir())
    if repos:
        return repos[0]
    return None


@router.get("/tree")
async def get_file_tree(
    project_id: UUID,
    repository_id: Optional[UUID] = Query(None),
    path: str = Query(""),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get file tree for a project."""
    # Verify project access
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    repo_path = _get_repo_path(project_id, repository_id)
    if not repo_path:
        return {"tree": [], "message": "No repository found"}
    
    target_path = repo_path / path.lstrip("/")
    if not target_path.exists() or not target_path.is_dir():
        raise HTTPException(status_code=404, detail="Directory not found")
    
    # Security: ensure path is within repo
    try:
        target_path.resolve().relative_to(repo_path.resolve())
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    def build_tree(dir_path: Path, relative_path: str = "") -> List[dict]:
        items = []
        try:
            for entry in sorted(dir_path.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
                # Skip hidden files/dirs and common ignore patterns
                if entry.name.startswith(".") and entry.name not in [".gitignore", ".env.example"]:
                    continue
                if entry.name in ["node_modules", "__pycache__", ".git", "dist", "build", ".venv", "venv"]:
                    continue
                
                rel = f"{relative_path}/{entry.name}" if relative_path else entry.name
                item = {
                    "name": entry.name,
                    "path": rel,
                    "type": "directory" if entry.is_dir() else "file",
                    "size": entry.stat().st_size if entry.is_file() else None,
                }
                if entry.is_dir():
                    item["children"] = build_tree(entry, rel)
                items.append(item)
        except PermissionError:
            # Skip directories we cannot access (security: don't expose path info)
            pass
        return items
    
    tree = build_tree(target_path)
    return {"tree": tree, "root_path": path}


@router.get("/content")
async def get_file_content(
    project_id: UUID,
    path: str = Query(...),
    repository_id: Optional[UUID] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get file content."""
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    repo_path = _get_repo_path(project_id, repository_id)
    if not repo_path:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    file_path = repo_path / path.lstrip("/")
    
    # Security: ensure path is within repo
    try:
        file_path.resolve().relative_to(repo_path.resolve())
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    
    # Check file size limit (10MB)
    if file_path.stat().st_size > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large")
    
    try:
        content = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="File is not a text file")
    
    # Detect language from extension
    language = _detect_language(file_path.suffix)
    
    return {
        "path": path,
        "content": content,
        "language": language,
        "size": file_path.stat().st_size,
        "lines": content.count("\n") + 1,
    }


@router.put("/content")
async def save_file_content(
    project_id: UUID,
    request: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Save file content."""
    path = request.get("path")
    content = request.get("content", "")
    repository_id = request.get("repository_id")
    
    if not path:
        raise HTTPException(status_code=400, detail="Path is required")
    
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    repo_path = _get_repo_path(project_id, repository_id)
    if not repo_path:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    file_path = repo_path / path.lstrip("/")
    
    # Security: ensure path is within repo
    try:
        file_path.resolve().relative_to(repo_path.resolve())
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Create parent directories if needed
    file_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Write file
    file_path.write_text(content, encoding="utf-8")
    
    return {
        "path": path,
        "size": file_path.stat().st_size,
        "lines": content.count("\n") + 1,
        "message": "File saved successfully",
    }


@router.post("/create")
async def create_file(
    project_id: UUID,
    request: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new file."""
    path = request.get("path")
    content = request.get("content", "")
    repository_id = request.get("repository_id")
    
    if not path:
        raise HTTPException(status_code=400, detail="Path is required")
    
    # Reuse save logic
    return await save_file_content(project_id, {"path": path, "content": content, "repository_id": repository_id}, current_user, db)


@router.delete("/delete")
async def delete_file(
    project_id: UUID,
    path: str = Query(...),
    repository_id: Optional[UUID] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Delete a file."""
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    repo_path = _get_repo_path(project_id, repository_id)
    if not repo_path:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    file_path = repo_path / path.lstrip("/")
    
    # Security: ensure path is within repo
    try:
        file_path.resolve().relative_to(repo_path.resolve())
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    
    file_path.unlink()
    
    return {"message": "File deleted successfully"}


@router.post("/rename")
async def rename_file(
    project_id: UUID,
    request: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Rename a file or folder."""
    old_path = request.get("old_path")
    new_path = request.get("new_path")
    repository_id = request.get("repository_id")
    
    if not old_path or not new_path:
        raise HTTPException(status_code=400, detail="Old path and new path are required")
    
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    repo_path = _get_repo_path(project_id, repository_id)
    if not repo_path:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    old_file_path = repo_path / old_path.lstrip("/")
    new_file_path = repo_path / new_path.lstrip("/")
    
    # Security: ensure paths are within repo
    try:
        old_file_path.resolve().relative_to(repo_path.resolve())
        new_file_path.resolve().relative_to(repo_path.resolve())
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    if not old_file_path.exists():
        raise HTTPException(status_code=404, detail="Source file not found")
    
    if new_file_path.exists():
        raise HTTPException(status_code=409, detail="Destination already exists")
    
    # Create parent directories if needed
    new_file_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Rename (move)
    old_file_path.rename(new_file_path)
    
    return {
        "old_path": old_path,
        "new_path": new_path,
        "message": "File renamed successfully",
    }


@router.post("/mkdir")
async def create_folder(
    project_id: UUID,
    request: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new folder."""
    path = request.get("path")
    repository_id = request.get("repository_id")
    
    if not path:
        raise HTTPException(status_code=400, detail="Path is required")
    
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    repo_path = _get_repo_path(project_id, repository_id)
    if not repo_path:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    folder_path = repo_path / path.lstrip("/")
    
    # Security: ensure path is within repo
    try:
        folder_path.resolve().relative_to(repo_path.resolve())
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    if folder_path.exists():
        raise HTTPException(status_code=409, detail="Folder already exists")
    
    folder_path.mkdir(parents=True, exist_ok=True)
    
    return {
        "path": path,
        "message": "Folder created successfully",
    }


@router.get("/search")
async def search_files(
    project_id: UUID,
    q: str = Query(..., min_length=1, description="Search query"),
    repository_id: Optional[UUID] = Query(None),
    file_type: Optional[str] = Query(None, description="Filter by file extension"),
    limit: int = Query(50, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Search files by name and content."""
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await _verify_project_access(project_id, current_user, db)
    
    repo_path = _get_repo_path(project_id, repository_id)
    if not repo_path:
        return {"results": [], "total": 0}
    
    # Security: ensure path is within repo
    try:
        repo_path.resolve().relative_to(repo_path.resolve())
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    results = []
    query_lower = q.lower()
    
    for root, dirs, files in os.walk(repo_path):
        # Skip ignored directories
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ["node_modules", "__pycache__", ".git", "dist", "build", ".venv", "venv"]]
        
        for file in files:
            if file.startswith(".") and file not in [".gitignore", ".env.example"]:
                continue
            
            if file_type and not file.endswith(file_type):
                continue
            
            file_path = Path(root) / file
            rel_path = file_path.relative_to(repo_path)
            rel_path_str = str(rel_path).replace("\\", "/")
            
            # Check filename match
            filename_match = query_lower in file.lower()
            content_match = False
            matched_lines = []
            
            # Check content match for text files
            if file_path.stat().st_size < 1024 * 1024:  # 1MB limit for content search
                try:
                    content = file_path.read_text(encoding="utf-8")
                    lines = content.split("\n")
                    for i, line in enumerate(lines):
                        if query_lower in line.lower():
                            content_match = True
                            matched_lines.append({
                                "line_number": i + 1,
                                "content": line.strip()[:200],
                            })
                            if len(matched_lines) >= 5:  # Limit matches per file
                                break
                except (UnicodeDecodeError, PermissionError):
                    # Skip files that cannot be decoded (binary files, permissions)
                    pass
            
            if filename_match or content_match:
                results.append({
                    "path": rel_path_str,
                    "name": file,
                    "type": "file",
                    "size": file_path.stat().st_size,
                    "filename_match": filename_match,
                    "content_match": content_match,
                    "matches": matched_lines,
                })
                
                if len(results) >= limit:
                    break
        
        if len(results) >= limit:
            break
    
    return {"results": results, "total": len(results)}


def _detect_language(extension: str) -> str:
    """Detect Monaco language from file extension."""
    lang_map = {
        ".py": "python",
        ".js": "javascript",
        ".jsx": "javascript",
        ".ts": "typescript",
        ".tsx": "typescript",
        ".json": "json",
        ".yaml": "yaml",
        ".yml": "yaml",
        ".md": "markdown",
        ".txt": "plaintext",
        ".toml": "toml",
        ".ini": "ini",
        ".cfg": "ini",
        ".conf": "ini",
        ".sh": "shell",
        ".bash": "shell",
        ".zsh": "shell",
        ".fish": "shell",
        ".dockerfile": "dockerfile",
        ".gitignore": "gitignore",
        ".env": "plaintext",
        ".sql": "sql",
        ".graphql": "graphql",
        ".proto": "protobuf",
        ".rs": "rust",
        ".go": "go",
        ".java": "java",
        ".kt": "kotlin",
        ".swift": "swift",
        ".cpp": "cpp",
        ".cc": "cpp",
        ".cxx": "cpp",
        ".c": "c",
        ".h": "c",
        ".hpp": "cpp",
        ".cs": "csharp",
        ".php": "php",
        ".rb": "ruby",
        ".pl": "perl",
        ".lua": "lua",
        ".r": "r",
        ".m": "objective-c",
        ".scala": "scala",
        ".clj": "clojure",
        ".ex": "elixir",
        ".exs": "elixir",
        ".elm": "elm",
        ".hs": "haskell",
        ".ml": "ocaml",
        ".fs": "fsharp",
        ".vim": "vim",
        ".ps1": "powershell",
        ".bat": "bat",
        ".cmd": "bat",
        ".html": "html",
        ".htm": "html",
        ".css": "css",
        ".scss": "scss",
        ".sass": "scss",
        ".less": "less",
        ".xml": "xml",
        ".svg": "xml",
    }
    return lang_map.get(extension.lower(), "plaintext")
