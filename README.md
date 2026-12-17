# AI Engineering Platform

A production-grade, browser-accessible AI development workspace inspired by Qoder, Cursor, and Windsurf.

## Features

- **Project & Repository Management**: Connect GitHub, GitLab, Bitbucket repositories
- **Code Intelligence**: Semantic search, symbol navigation, dependency graphs
- **AI Assistant**: Context-aware chat with codebase understanding
- **Autonomous Agents**: Plan and execute multi-step development tasks
- **Full IDE Experience**: Monaco editor, integrated terminal, Git workflow
- **Code Review**: Pull request management with inline comments
- **Project Memory**: Persistent knowledge base with semantic search
- **Multi-tenant**: Organizations, workspaces, projects with RBAC
- **Secure Execution**: Docker-based isolated environments with resource limits

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Frontend (React)                       │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐   │
│  │ Explorer │ │  Editor  │ │Assistant │ │  Terminal    │   │
│  └──────────┘ └──────────┘ └──────────┘ └──────────────┘   │
└──────────────────────────┬──────────────────────────────────┘
                           │ WebSocket + REST
┌──────────────────────────┴──────────────────────────────────┐
│                     Backend (FastAPI)                       │
│  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌──────────┐  │
│  │  Auth  │ │ Projects│ │ Agents │ │ Indexing│ │ Providers│  │
│  └────────┘ └────────┘ └────────┘ └────────┘ └──────────┘  │
└──────────────────────────┬──────────────────────────────────┘
                           │
        ┌──────────────────┼──────────────────┐
        ▼                  ▼                  ▼
   ┌─────────┐        ┌─────────┐        ┌─────────┐
   │PostgreSQL│        │  Redis  │        │ Docker  │
   └─────────┘        └─────────┘        └─────────┘
```

## Tech Stack

### Frontend
- React 18 + TypeScript
- Vite + Tailwind CSS
- Monaco Editor
- xterm.js
- TanStack Query + Zustand

### Backend
- FastAPI (Python 3.11+)
- PostgreSQL 15+ with SQLAlchemy 2.0
- Redis 7+
- pgvector for embeddings
- Docker SDK for execution environments

### AI/ML
- Provider-agnostic LLM integration
- OpenAI, Anthropic, Google, local models
- Tree-sitter for code parsing
- Custom agent framework

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Node.js 20+ (for local frontend dev)
- Python 3.11+ (for local backend dev)

### Development Setup

1. **Clone and configure**
   ```bash
   git clone <repository>
   cd ai-engineering-platform
   cp backend/.env.example backend/.env
   # Edit .env with your settings
   ```

2. **Start with Docker Compose**
   ```bash
   docker compose up -d
   ```

3. **Access the application**
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8000
   - API Docs: http://localhost:8000/docs

### Local Development

**Backend**
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

**Frontend**
```bash
cd frontend
npm install
npm run dev
```

## Project Structure

```
ai-engineering-platform/
├── backend/
│   ├── app/
│   │   ├── api/v1/         # API routes
│   │   ├── core/           # Config, security
│   │   ├── db/             # Database, models
│   │   ├── models/         # SQLAlchemy models
│   │   ├── schemas/        # Pydantic schemas
│   │   ├── services/       # Business logic
│   │   └── main.py         # FastAPI app
│   ├── alembic/            # Migrations
│   ├── tests/              # Test suite
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/     # React components
│   │   ├── pages/          # Page components
│   │   ├── hooks/          # Custom hooks
│   │   ├── services/       # API services
│   │   ├── store/          # State management
│   │   ├── types/          # TypeScript types
│   │   └── utils/          # Utilities
│   ├── public/
│   ├── package.json
│   ├── vite.config.ts
│   └── Dockerfile
├── docs/
│   └── api/
│       └── openapi.yaml    # OpenAPI spec
├── docker-compose.yml
├── ARCHITECTURE.md
├── ROADMAP.md
├── SECURITY.md
└── README.md
```

## API Documentation

See [OpenAPI Specification](docs/api/openapi.yaml) for complete API reference.

Interactive docs available at `/docs` when running locally.

## Security

- JWT authentication with refresh token rotation
- Role-based access control (Organization → Workspace → Project)
- Encrypted secrets storage (envelope encryption)
- Docker container isolation with resource limits
- Audit logging for all sensitive operations
- Prompt injection protection for AI features

See [SECURITY.md](SECURITY.md) for detailed security model.

## Roadmap

See [ROADMAP.md](ROADMAP.md) for implementation phases and milestones.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests and linting
5. Submit a pull request

## License

Proprietary - All rights reserved.