"""
Main API router.
"""

from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.users import router as users_router
from app.api.v1.organizations import router as organizations_router
from app.api.v1.workspaces import router as workspaces_router
from app.api.v1.projects import router as projects_router
from app.api.v1.repositories import router as repositories_router
from app.api.v1.indexing import router as indexing_router
from app.api.v1.assistant import router as assistant_router
from app.api.v1.agents import router as agents_router
from app.api.v1.editor import router as editor_router
from app.api.v1.terminal import router as terminal_router
from app.api.v1.git import router as git_router
from app.api.v1.reviews import router as reviews_router
from app.api.v1.memory import router as memory_router
from app.api.v1.providers import router as providers_router
from app.api.v1.monitoring import router as monitoring_router
from app.api.v1.admin import router as admin_router


api_router = APIRouter()

# Public routes
api_router.include_router(auth_router, prefix="/auth", tags=["Authentication"])

# Protected routes
api_router.include_router(users_router, prefix="/users", tags=["Users"])
api_router.include_router(organizations_router, prefix="/organizations", tags=["Organizations"])
api_router.include_router(workspaces_router, prefix="/workspaces", tags=["Workspaces"])
api_router.include_router(projects_router, prefix="/projects", tags=["Projects"])
api_router.include_router(repositories_router, prefix="/repositories", tags=["Repositories"])
api_router.include_router(indexing_router, prefix="/indexing", tags=["Indexing"])
api_router.include_router(assistant_router, prefix="/assistant", tags=["Assistant"])
api_router.include_router(agents_router, prefix="/agents", tags=["Agents"])
api_router.include_router(editor_router, prefix="/editor", tags=["Editor"])
api_router.include_router(terminal_router, prefix="/terminal", tags=["Terminal"])
api_router.include_router(git_router, prefix="/git", tags=["Git"])
api_router.include_router(reviews_router, prefix="/reviews", tags=["Reviews"])
api_router.include_router(memory_router, prefix="/memory", tags=["Memory"])
api_router.include_router(providers_router, prefix="/providers", tags=["Providers"])
api_router.include_router(monitoring_router, prefix="/monitoring", tags=["Monitoring"])
api_router.include_router(admin_router, prefix="/admin", tags=["Admin"])