# Development Guide

## Getting Started

### Prerequisites

- **Python 3.11+**
- **Node.js 18+** (LTS) with npm
- **Docker** + **Docker Compose** (for integration testing)
- **PostgreSQL 14+** locally (optional, can use Docker)
- **Redis 7+** locally (optional, can use Docker)
- **uv** (Python package manager, recommended for speed)

### Local Setup

```bash
# 1. Clone repository
git clone <url> sowft-coder
cd sowft-coder

# 2. Install Python dependencies
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Install frontend dependencies
cd ../frontend
npm install

# 4. Create .env file
cp .env.example .env
# Edit .env with local config values

# 5. Start infrastructure
cd ..
docker compose up -d postgres redis minio

# 6. Apply database migrations
cd backend
alembic upgrade head

# 7. Start backend server
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 8. Start frontend dev server
cd frontend
npm run dev -- --host 0.0.0.0 --port 3000
```

### Development Workflow

```bash
# Feature branch
git checkout -b feature/new-thing
# ... make changes ...

# Run tests
cd backend
python -m pytest tests/ -q

# Run lint
cd backend
ruff check app/
ruff check frontend/
# Or: ruff .

# Run type check (if mypy configured)
cd backend
mypy app/ 2>&1 | head -20 || echo "mypy config may not exist"

# Format
cd backend
ruff format app/

# Frontend build test
cd frontend
npm run build

# Commit and PR
git add .
git commit -m "feat: ..."
git push origin feature/new-thing
```

## Code Style

### Python

- **Formatter**: `ruff format` (based on Black)
- **Linter**: `ruff` (replaces flake8, isort, pyupgrade)
- **Type Checking**: `mypy` with strict mode (planned)
- **Imports**: Standard library → third-party → local
- **Naming**: snake_case functions/variables, PascalCase classes, SCREAMING_SNAKE_CASE constants
- **Docstrings**: Google-style, every module/class/function/method

### Type Annotations

- All public functions/methods annotated
- Optional uses `Optional[X]` not `X = None`
- Union uses `X | None` (Python 3.10+) or `Union[X, None]`
- Pydantic v2 models with `model_config = ConfigDict(from_attributes=True)`

### Git Conventions

- **Branches**: `feature/desc`, `bugfix/desc`, `hotfix/desc`, `release/x.y`
- **Commit Format**: `type(scope): description`
  - `feat`: New feature
  - `fix`: Bug fix
  - `docs`: Documentation
  - `refactor`: Code restructure
  - `test`: Adding/fixing tests
  - `chore`: Maintenance/dependency bump
- **PR Template**: Required, includes checklist

## Project Structure

```
backend/
├── app/
│   ├── api/           # Versioned API routers (/v1/)
│   ├── core/          # Config, dependencies, settings
│   ├── db/            # Database setup, session management
│   ├── models/        # SQLAlchemy models
│   ├── services/      # Business logic (agents, terminal, secrets, etc.)
│   ├── middleware/    # FastAPI middleware (audit, rate limit, security)
│   ├── workers/       # Background agents
│   ├── api/deps.py    # Dependency injection (get_current_user, etc.)
│   ├── main.py        # App entry point, middleware registration
│   └── schemas/       # Pydantic v2 models
├── alembic/           # Database migrations
├── tests/             # Test suite
├── Dockerfile         # Production build
├── requirements.txt   # Python deps
└── .env.example      # Example environment variables

frontend/
├── src/
│   ├── app/           # App shell, routing
│   ├── components/    # Reusable UI components
│   ├── features/      # Feature modules (workspace, editor, agents, etc.)
│   ├── services/      # API clients, WebSocket client
│   ├── store/         # Zustand store
│   ├── pages/         # Page-level components
│   └── main.tsx       # Entry point
├── package.json       # Deps, scripts
├── vite.config.ts     # Vite config
├── tailwind.config.js # Tailwind config
└── tsconfig.json      # TypeScript config
```

## Adding New Dependencies

### Python

```bash
cd backend
uv add package-name    # uv is faster than pip
# Or: pip install package-name

# Add to requirements.txt
pip freeze > requirements.txt  # After testing

# mypy type stubs if needed
# If package has no stubs, add: MYPYPATH=. mypy ...
```

### Node.js

```bash
cd frontend
npm install package-name

# Add dev dependency
npm install --save-dev package-name
```

## Adding New API Endpoints

1. **Define schema** in `app/schemas/auth.py` (or appropriate schemas file)
2. **Add route** in `app/api/v1/<router>.py`
3. **Add service logic** in `app/services/<relevant>.py`
4. **Register router** in `app/api/v1/__init__.py`
5. **Add test** in `backend/tests/test_*.py`
6. **Update docs** if API contract changes

## WebSocket Integration

New WebSocket events:

1. Define event types in shared constants
2. Add handler in `app/services/connection_manager.py`
3. Add endpoint in `app/api/v1/terminal.py` or agents router
4. Client: Listen with `socket.on('event-type', handler)`
5. Test with WebSocket test client

## Debugging

- **Backend**: `uvicorn app.main:app --reload --port 8000`, check `/health`
- **Frontend**: `npm run dev`, use React DevTools
- **Docker**: `docker compose logs -f backend`, check health
- **Database**: `alembic current`, `alembic heads`
- **Redis**: `docker exec redis-cli ping`

## Common Gotchas

1. **Circular imports**: Break by moving shared code to `app/core/`
2. **Alembic upgrade head** after model changes: Ensure model matches migration
3. **Test database**: Uses in-memory SQLite via SQLAlchemy `create_engine`; production uses PostgreSQL asyncpg
4. **CORS**: Development uses `allow_origins=["*"]`, production uses specific domains
5. **MFA**: Requires `pyotp` and setup before login; recovery codes generated once
6. **Terminal**: Command allowlist enforced; disallowed commands raise HTTP 403

## Verification Steps (Phase 1 Completion)

1. ✓ `python -m pytest tests/ -q` → 73 passed, 2 skipped
2. ✓ `npm run build` → successful
3. ✓ `alembic upgrade head` → migrations apply successfully
4. ✓ Docker Compose startup → all services healthy
5. ✓ Authentication flow → register → login → access protected endpoints
6. ✓ Project CRUD → create, rename, delete projects
7. ✓ Organization isolation → different users cannot access each other's data
8. ✓ API import → all routers import without errors
9. ✓ Frontend build → Monaco editor loads, UI renders

## Outstanding Issues (Post-Phase 1)

1. Redis integration tests (currently using mock)
2. Docker Compose production config hardening
3. Prompt-injection defenses (Phase 2)
4. Distributed rate limiting (Phase 2)
5. Seccomp/AppArmor for execution containers (Phase 2)
6. Full IDE features (Phase 2: Monaco features, drag-drop, etc.)
7. Autonomous agent orchestration (Phase 3+)
8. Provider-agnostic AI adapter (Phase 2+)