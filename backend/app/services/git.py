"""
Git and source control service.
"""

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Dict, Any
from uuid import UUID

from git import Repo, GitCommandError, Commit as GitCommit

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.models import Project, Repository
from app.core.config import settings


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class GitFileStatus:
    path: str
    status: str  # added, modified, deleted, renamed, untracked
    staged: bool = False


@dataclass
class GitDiffHunk:
    old_start: int
    old_lines: int
    new_start: int
    new_lines: int
    lines: List[Dict[str, Any]]


@dataclass
class GitFileDiff:
    path: str
    old_path: str
    status: str
    additions: int
    deletions: int
    hunks: List[GitDiffHunk]


@dataclass
class GitCommitInfo:
    sha: str
    short_sha: str
    message: str
    author_name: str
    author_email: str
    timestamp: datetime
    parents: List[str]


@dataclass
class GitBranchInfo:
    name: str
    commit_sha: str
    is_default: bool
    is_remote: bool


# ============================================================================
# Git Service
# ============================================================================

class GitService:
    """Service for Git operations."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def _get_repo(self, project_id: UUID) -> Optional[Repo]:
        """Get Git repository for a project."""
        repos_path = Path(settings.projects_root) / str(project_id) / "repos"
        result = await self.db.execute(select(Repository).where(Repository.project_id == project_id))
        repo = result.scalar_one_or_none()
        if not repo:
            return None
        
        repo_path = repos_path / repo.name
        if not repo_path.exists():
            return None
        
        try:
            return Repo(repo_path)
        except Exception:
            return None
    
    async def get_status(self, project_id: UUID) -> Dict[str, Any]:
        """Get Git status."""
        repo = await self._get_repo(project_id)
        if not repo:
            return {"error": "Repository not found"}
        
        try:
            status = repo.git.status(porcelain=True)
            staged = []
            unstaged = []
            untracked = []
            
            for line in status.splitlines():
                if not line:
                    continue
                xy = line[:2]
                path = line[3:]
                
                if xy[0] != ' ':
                    staged.append({"path": path, "status": self._parse_status(xy[0])})
                if xy[1] != ' ':
                    if xy[1] == '?':
                        untracked.append(path)
                    else:
                        unstaged.append({"path": path, "status": self._parse_status(xy[1])})
            
            # Get branch info
            try:
                branch = repo.active_branch.name
                ahead = len(list(repo.iter_commits(f'{branch}..origin/{branch}'))) if repo.remotes else 0
                behind = len(list(repo.iter_commits(f'origin/{branch}..{branch}'))) if repo.remotes else 0
            except Exception:
                branch = "detached"
                ahead = 0
                behind = 0
            
            return {
                "branch": branch,
                "ahead": ahead,
                "behind": behind,
                "staged": staged,
                "unstaged": unstaged,
                "untracked": untracked,
            }
        except Exception as e:
            return {"error": str(e)}
    
    def _parse_status(self, char: str) -> str:
        statuses = {
            'A': 'added',
            'M': 'modified',
            'D': 'deleted',
            'R': 'renamed',
            'C': 'copied',
            '?': 'untracked',
        }
        return statuses.get(char, 'unknown')
    
    async def get_diff(self, project_id: UUID, staged: bool = False, file_path: Optional[str] = None) -> Dict[str, Any]:
        """Get Git diff."""
        repo = await self._get_repo(project_id)
        if not repo:
            return {"error": "Repository not found"}
        
        try:
            diff_args = []
            if staged:
                diff_args.append("--cached")
            if file_path:
                diff_args.append(file_path)
            
            diff_output = repo.git.diff(*diff_args)
            
            files = []
            current_file = None
            
            for line in diff_output.splitlines():
                if line.startswith("diff --git"):
                    if current_file:
                        files.append(current_file)
                    parts = line.split()
                    old_path = parts[2][2:] if len(parts) > 2 else ""
                    new_path = parts[3][2:] if len(parts) > 3 else ""
                    current_file = {
                        "path": new_path,
                        "old_path": old_path,
                        "status": "modified",
                        "additions": 0,
                        "deletions": 0,
                        "hunks": [],
                    }
                elif line.startswith("new file mode"):
                    current_file["status"] = "added"
                elif line.startswith("deleted file mode"):
                    current_file["status"] = "deleted"
                elif line.startswith("@@"):
                    # Parse hunk header
                    import re
                    match = re.match(r'@@ -(\d+),?(\d*) \+(\d+),?(\d*) @@', line)
                    if match:
                        old_start = int(match.group(1))
                        old_lines = int(match.group(2)) if match.group(2) else 1
                        new_start = int(match.group(3))
                        new_lines = int(match.group(4)) if match.group(4) else 1
                        current_file["hunks"].append({
                            "old_start": old_start,
                            "old_lines": old_lines,
                            "new_start": new_start,
                            "new_lines": new_lines,
                            "lines": [],
                        })
                elif current_file and current_file["hunks"]:
                    hunk = current_file["hunks"][-1]
                    if line.startswith("+"):
                        hunk["lines"].append({"type": "add", "content": line[1:]})
                        current_file["additions"] += 1
                    elif line.startswith("-"):
                        hunk["lines"].append({"type": "delete", "content": line[1:]})
                        current_file["deletions"] += 1
                    else:
                        hunk["lines"].append({"type": "context", "content": line})
            
            if current_file:
                files.append(current_file)
            
            return {"files": files}
        except Exception as e:
            return {"error": str(e)}
    
    async def commit(
        self,
        project_id: UUID,
        message: str,
        files: Optional[List[str]] = None,
        amend: bool = False,
        signoff: bool = False,
    ) -> Dict[str, Any]:
        """Create a commit."""
        repo = await self._get_repo(project_id)
        if not repo:
            return {"error": "Repository not found"}
        
        try:
            # Stage files if provided
            if files:
                repo.index.add(files)
            else:
                repo.index.add("*")
            
            # Commit
            commit = repo.index.commit(message)
            
            return {
                "sha": commit.hexsha,
                "short_sha": commit.hexsha[:8],
                "message": commit.message.strip(),
                "author": {
                    "name": commit.author.name,
                    "email": commit.author.email,
                },
                "timestamp": datetime.fromtimestamp(commit.committed_date, tz=timezone.utc).isoformat(),
            }
        except Exception as e:
            return {"error": str(e)}
    
    async def push(
        self,
        project_id: UUID,
        remote: str = "origin",
        branch: Optional[str] = None,
        force: bool = False,
        tags: bool = False,
    ) -> Dict[str, Any]:
        """Push commits."""
        repo = await self._get_repo(project_id)
        if not repo:
            return {"error": "Repository not found"}
        
        try:
            push_args = [remote]
            if branch:
                push_args.append(branch)
            if force:
                push_args.append("--force")
            if tags:
                push_args.append("--tags")
            
            repo.git.push(*push_args)
            return {"success": True}
        except Exception as e:
            return {"error": str(e)}
    
    async def pull(
        self,
        project_id: UUID,
        remote: str = "origin",
        branch: Optional[str] = None,
        rebase: bool = False,
    ) -> Dict[str, Any]:
        """Pull changes."""
        repo = await self._get_repo(project_id)
        if not repo:
            return {"error": "Repository not found"}
        
        try:
            pull_args = [remote]
            if branch:
                pull_args.append(branch)
            if rebase:
                pull_args.append("--rebase")
            
            repo.git.pull(*pull_args)
            return {"success": True}
        except Exception as e:
            return {"error": str(e)}
    
    async def list_branches(self, project_id: UUID) -> List[Dict[str, Any]]:
        """List branches."""
        repo = await self._get_repo(project_id)
        if not repo:
            return [{"error": "Repository not found"}]
        
        try:
            branches = []
            for branch in repo.branches:
                branches.append({
                    "name": branch.name,
                    "commit_sha": branch.commit.hexsha,
                    "is_default": branch == repo.active_branch,
                    "is_remote": False,
                })
            
            # Add remote branches
            for remote in repo.remotes:
                for ref in remote.refs:
                    if not ref.name.endswith("/HEAD"):
                        branches.append({
                            "name": ref.remote_head,
                            "commit_sha": ref.commit.hexsha,
                            "is_default": False,
                            "is_remote": True,
                        })
            
            return branches
        except Exception as e:
            return [{"error": str(e)}]
    
    async def list_commits(
        self,
        project_id: UUID,
        branch: Optional[str] = None,
        path: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """List commits."""
        repo = await self._get_repo(project_id)
        if not repo:
            return [{"error": "Repository not found"}]
        
        try:
            rev = branch or repo.active_branch.name
            commits = list(repo.iter_commits(rev, paths=path, max_count=limit))
            
            return [
                {
                    "sha": c.hexsha,
                    "short_sha": c.hexsha[:8],
                    "message": c.message.strip(),
                    "author": {
                        "name": c.author.name,
                        "email": c.author.email,
                    },
                    "timestamp": datetime.fromtimestamp(c.committed_date, tz=timezone.utc).isoformat(),
                    "parents": [p.hexsha for p in c.parents],
                }
                for c in commits
            ]
        except Exception as e:
            return [{"error": str(e)}]
    
    async def stage_files(self, project_id: UUID, files: List[str]) -> Dict[str, Any]:
        """Stage files."""
        repo = await self._get_repo(project_id)
        if not repo:
            return {"error": "Repository not found"}
        
        try:
            repo.index.add(files)
            return {"success": True, "staged": files}
        except Exception as e:
            return {"error": str(e)}
    
    async def unstage_files(self, project_id: UUID, files: List[str]) -> Dict[str, Any]:
        """Unstage files."""
        repo = await self._get_repo(project_id)
        if not repo:
            return {"error": "Repository not found"}
        
        try:
            # Use reset HEAD to unstage
            repo.index.reset(files)
            return {"success": True, "unstaged": files}
        except Exception as e:
            return {"error": str(e)}
    
    async def checkout_branch(self, project_id: UUID, branch_name: str, create_new: bool = False) -> Dict[str, Any]:
        """Checkout a branch."""
        repo = await self._get_repo(project_id)
        if not repo:
            return {"error": "Repository not found"}
        
        try:
            if create_new:
                # Create and checkout new branch
                new_branch = repo.create_head(branch_name)
                new_branch.checkout()
            else:
                # Checkout existing branch (local or remote)
                try:
                    branch = repo.branches[branch_name]
                    branch.checkout()
                except IndexError:
                    # Try remote branch
                    for remote in repo.remotes:
                        try:
                            ref = remote.refs[branch_name]
                            branch = repo.create_head(branch_name, ref)
                            branch.set_tracking_branch(ref)
                            branch.checkout()
                            break
                        except (IndexError, KeyError):
                            continue
                    else:
                        return {"error": f"Branch '{branch_name}' not found"}
            
            return {"success": True, "branch": branch_name}
        except Exception as e:
            return {"error": str(e)}
    
    async def revert_commit(self, project_id: UUID, commit_sha: str) -> Dict[str, Any]:
        """Revert a commit."""
        repo = await self._get_repo(project_id)
        if not repo:
            return {"error": "Repository not found"}
        
        try:
            commit = repo.commit(commit_sha)
            # Use git revert
            repo.git.revert(commit_sha, "--no-commit")
            return {"success": True, "reverted": commit_sha}
        except Exception as e:
            return {"error": str(e)}