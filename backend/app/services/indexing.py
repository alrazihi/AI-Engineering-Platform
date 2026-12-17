"""
Repository indexing service using Tree-sitter for code parsing.
"""

import os
import hashlib
import json
from pathlib import Path
from typing import Optional, List, Dict, Any, Generator
from dataclasses import dataclass, field
from uuid import UUID, uuid4
from datetime import datetime, timezone

import xxhash
from git import Repo, GitCommandError
from tree_sitter import Language, Parser, Node, Tree
import tree_sitter_python as tspython
import tree_sitter_javascript as tsjavascript

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, update
from sqlalchemy.dialects.postgresql import insert

from app.models.models import (
    Repository, IndexedFile, CodeSymbol, SymbolReference, FileEmbedding
)
from app.core.config import settings


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class ParsedSymbol:
    """Extracted code symbol."""
    name: str
    qualified_name: str
    kind: str
    signature: Optional[str] = None
    docstring: Optional[str] = None
    start_line: int = 0
    end_line: int = 0
    start_column: int = 0
    end_column: int = 0
    is_exported: bool = False
    is_async: bool = False
    is_generator: bool = False
    decorators: List[str] = field(default_factory=list)
    type_parameters: List[str] = field(default_factory=list)
    parameters: List[Dict[str, Any]] = field(default_factory=list)
    return_type: Optional[str] = None
    complexity: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ParsedFile:
    """Parsed file result."""
    path: str
    language: Optional[str]
    size_bytes: int
    lines_count: int
    content_hash: str
    encoding: str = "utf-8"
    is_binary: bool = False
    is_generated: bool = False
    symbols: List[ParsedSymbol] = field(default_factory=list)
    imports: List[Dict[str, Any]] = field(default_factory=list)
    exports: List[str] = field(default_factory=list)


@dataclass
class IndexResult:
    """Result of indexing operation."""
    repository_id: UUID
    files_processed: int = 0
    files_skipped: int = 0
    files_failed: int = 0
    symbols_extracted: int = 0
    embeddings_generated: int = 0
    errors: List[str] = field(default_factory=list)
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None


# ============================================================================
# Language Configuration
# ============================================================================

LANGUAGE_CONFIG = {
    ".py": {"language": "python", "ts_language": "python"},
    ".js": {"language": "javascript", "ts_language": "javascript"},
    ".jsx": {"language": "javascript", "ts_language": "javascript"},
    ".ts": {"language": "typescript", "ts_language": "typescript"},
    ".tsx": {"language": "typescript", "ts_language": "tsx"},
    ".go": {"language": "go", "ts_language": "go"},
    ".rs": {"language": "rust", "ts_language": "rust"},
    ".java": {"language": "java", "ts_language": "java"},
    ".cpp": {"language": "cpp", "ts_language": "cpp"},
    ".cc": {"language": "cpp", "ts_language": "cpp"},
    ".cxx": {"language": "cpp", "ts_language": "cpp"},
    ".c": {"language": "c", "ts_language": "c"},
    ".h": {"language": "c", "ts_language": "c"},
    ".hpp": {"language": "cpp", "ts_language": "cpp"},
    ".cs": {"language": "c_sharp", "ts_language": "c_sharp"},
    ".php": {"language": "php", "ts_language": "php"},
    ".rb": {"language": "ruby", "ts_language": "ruby"},
    ".ex": {"language": "elixir", "ts_language": "elixir"},
    ".exs": {"language": "elixir", "ts_language": "elixir"},
    ".kt": {"language": "kotlin", "ts_language": "kotlin"},
    ".swift": {"language": "swift", "ts_language": "swift"},
    ".scala": {"language": "scala", "ts_language": "scala"},
    ".clj": {"language": "clojure", "ts_language": "clojure"},
    ".hs": {"language": "haskell", "ts_language": "haskell"},
    ".ml": {"language": "ocaml", "ts_language": "ocaml"},
    ".fs": {"language": "fsharp", "ts_language": "fsharp"},
    ".vue": {"language": "vue", "ts_language": "vue"},
    ".svelte": {"language": "svelte", "ts_language": "svelte"},
}

# Symbol kinds mapping (Tree-sitter node types to our kinds)
SYMBOL_KINDS = {
    "function_definition": "function",
    "function_declaration": "function",
    "method_definition": "method",
    "method_declaration": "method",
    "arrow_function": "function",
    "function_expression": "function",
    "class_definition": "class",
    "class_declaration": "class",
    "interface_declaration": "interface",
    "type_alias_declaration": "type",
    "enum_declaration": "enum",
    "struct_specifier": "struct",
    "trait_declaration": "trait",
    "impl_block": "impl",
    "variable_declaration": "variable",
    "const_declaration": "constant",
    "property_signature": "property",
    "method_signature": "method",
    "getter": "property",
    "setter": "property",
    "import_statement": "import",
    "export_statement": "export",
    "module": "module",
    "namespace": "namespace",
}


# ============================================================================
# Parser Manager
# ============================================================================

# Language mapping to tree-sitter language modules
LANGUAGE_MODULES = {
    "python": tspython,
    "javascript": tsjavascript,
    "typescript": tsjavascript,  # TypeScript uses the same parser as JavaScript
    "tsx": tsjavascript,
}

class ParserManager:
    """Manages Tree-sitter parsers for different languages."""
    
    def __init__(self):
        self._parsers: Dict[str, Parser] = {}
        self._languages: Dict[str, Language] = {}
    
    def get_parser(self, language: str) -> Optional[Parser]:
        """Get parser for language."""
        if language in self._parsers:
            return self._parsers[language]
        
        try:
            module = LANGUAGE_MODULES.get(language)
            if module is None:
                return None
            lang = Language(module.language())
            parser = Parser(lang)
            self._parsers[language] = parser
            self._languages[language] = lang
            return parser
        except Exception:
            return None
    
    def get_language(self, language: str) -> Optional[Language]:
        """Get Tree-sitter language."""
        if language in self._languages:
            return self._languages[language]
        
        try:
            module = LANGUAGE_MODULES.get(language)
            if module is None:
                return None
            lang = Language(module.language())
            self._languages[language] = lang
            return lang
        except Exception:
            return None


# Global parser manager
parser_manager = ParserManager()


# ============================================================================
# File Parser
# ============================================================================

class FileParser:
    """Parses source files using Tree-sitter."""
    
    def __init__(self):
        self.supported_extensions = set(LANGUAGE_CONFIG.keys())
    
    def parse_file(self, file_path: Path, repo_root: Path) -> Optional[ParsedFile]:
        """Parse a single file."""
        try:
            # Read file
            content = self._read_file(file_path)
            if content is None:
                return None
            
            # Check if binary
            if self._is_binary(content):
                return ParsedFile(
                    path=str(file_path.relative_to(repo_root)),
                    language=None,
                    size_bytes=file_path.stat().st_size,
                    lines_count=0,
                    content_hash=self._hash_content(content),
                    is_binary=True,
                )
            
            # Get language config
            ext = file_path.suffix.lower()
            if ext not in LANGUAGE_CONFIG:
                return self._parse_generic(file_path, repo_root, content)
            
            lang_config = LANGUAGE_CONFIG[ext]
            parser = parser_manager.get_parser(lang_config["ts_language"])
            
            if parser is None:
                return self._parse_generic(file_path, repo_root, content)
            
            # Parse with Tree-sitter
            tree = parser.parse(content.encode('utf-8'))
            symbols = self._extract_symbols(tree.root_node, content, lang_config["language"])
            
            return ParsedFile(
                path=str(file_path.relative_to(repo_root)),
                language=lang_config["language"],
                size_bytes=len(content),
                lines_count=content.count('\n') + 1,
                content_hash=self._hash_content(content),
                symbols=symbols,
            )
            
        except Exception as e:
            return ParsedFile(
                path=str(file_path.relative_to(repo_root)),
                language=None,
                size_bytes=file_path.stat().st_size,
                lines_count=0,
                content_hash=self._hash_content(file_path.read_bytes()),
                is_generated=True,
            )
    
    def _read_file(self, file_path: Path) -> Optional[str]:
        """Read file with encoding detection."""
        try:
            return file_path.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            try:
                return file_path.read_text(encoding='latin-1')
            except Exception:
                return None
    
    def _is_binary(self, content: str) -> bool:
        """Check if content is binary."""
        if '\x00' in content:
            return True
        # Check for high ratio of non-printable chars
        printable = sum(1 for c in content[:1000] if c.isprintable() or c in '\n\r\t')
        return printable / max(len(content[:1000]), 1) < 0.7
    
    def _hash_content(self, content: str | bytes) -> str:
        """Generate content hash."""
        if isinstance(content, str):
            content = content.encode('utf-8')
        return xxhash.xxh64(content).hexdigest()
    
    def _parse_generic(self, file_path: Path, repo_root: Path, content: str) -> ParsedFile:
        """Generic parsing for unsupported languages."""
        return ParsedFile(
            path=str(file_path.relative_to(repo_root)),
            language=None,
            size_bytes=len(content),
            lines_count=content.count('\n') + 1,
            content_hash=self._hash_content(content.encode('utf-8')),
        )
    
    def _extract_symbols(self, node: Node, content: str, language: str) -> List[ParsedSymbol]:
        """Extract symbols from AST."""
        symbols = []
        
        def visit(node: Node, parent_qualified: str = ""):
            if node.type in SYMBOL_KINDS:
                symbol = self._create_symbol(node, content, language, parent_qualified)
                if symbol:
                    symbols.append(symbol)
                    # Use this symbol's qualified name for children
                    new_parent = symbol.qualified_name
                else:
                    new_parent = parent_qualified
            else:
                new_parent = parent_qualified
            
            for child in node.children:
                visit(child, new_parent)
        
        visit(node)
        return symbols
    
    def _create_symbol(self, node: Node, content: str, language: str, parent_qualified: str) -> Optional[ParsedSymbol]:
        """Create symbol from AST node."""
        kind = SYMBOL_KINDS.get(node.type)
        if not kind:
            return None
        
        # Get symbol name
        name = self._get_symbol_name(node, content, language)
        if not name:
            return None
        
        qualified = f"{parent_qualified}.{name}" if parent_qualified else name
        
        # Get location
        start_line = node.start_point[0] + 1
        end_line = node.end_point[0] + 1
        start_column = node.start_point[1]
        end_column = node.end_point[1]
        
        # Get signature/docstring
        signature = self._get_signature(node, content, language)
        docstring = self._get_docstring(node, content, language)
        
        # Get decorators/modifiers
        decorators = self._get_decorators(node, content, language)
        is_async = self._is_async(node, content, language)
        is_generator = self._is_generator(node, content, language)
        
        return ParsedSymbol(
            name=name,
            qualified_name=qualified,
            kind=kind,
            signature=signature,
            docstring=docstring,
            start_line=start_line,
            end_line=end_line,
            start_column=start_column,
            end_column=end_column,
            is_exported=self._is_exported(node, content, language),
            is_async=is_async,
            is_generator=is_generator,
            decorators=decorators,
        )
    
    def _get_symbol_name(self, node: Node, content: str, language: str) -> Optional[str]:
        """Extract symbol name from node."""
        # Language-specific name extraction
        name_field = "name" if language in ["python", "javascript", "typescript", "go", "rust", "java", "cpp", "c_sharp"] else "identifier"
        
        for child in node.children:
            if child.type == name_field:
                return content[child.start_byte:child.end_byte]
        
        # Fallback: try to find identifier
        for child in node.children:
            if child.type in ["identifier", "name", "type_identifier"]:
                return content[child.start_byte:child.end_byte]
        
        return None
    
    def _get_signature(self, node: Node, content: str, language: str) -> Optional[str]:
        """Extract function/method signature."""
        if node.type not in ["function_definition", "function_declaration", "method_definition", "arrow_function"]:
            return None
        
        # Get from start to opening brace or colon
        end_markers = {"{": True, ":": True, "=": True}
        for i in range(node.start_byte, min(node.end_byte, node.start_byte + 500)):
            if content[i] in end_markers:
                return content[node.start_byte:i+1].strip()
        return content[node.start_byte:min(node.end_byte, node.start_byte + 200)].strip()
    
    def _get_docstring(self, node: Node, content: str, language: str) -> Optional[str]:
        """Extract docstring/comment."""
        # Look for string literal after function/class definition
        for child in node.children:
            if child.type in ["string", "docstring", "comment"]:
                text = content[child.start_byte:child.end_byte].strip()
                if text.startswith(('"""', "'''", '"""', "'''")) or text.startswith("#") or text.startswith("//"):
                    return text[:500]
        return None
    
    def _get_decorators(self, node: Node, content: str, language: str) -> List[str]:
        """Extract decorators/annotations."""
        decorators = []
        # Check direct children
        for child in node.children:
            if child.type in ["decorator", "annotation", "attribute"]:
                decorators.append(content[child.start_byte:child.end_byte].strip())
        
        # For Python, check parent if it's a decorated_definition
        if language == "python" and node.parent and node.parent.type == "decorated_definition":
            for child in node.parent.children:
                if child.type == "decorator":
                    decorators.append(content[child.start_byte:child.end_byte].strip())
        
        return decorators
    
    def _is_async(self, node: Node, content: str, language: str) -> bool:
        """Check if function is async."""
        for child in node.children:
            if child.type == "async" or (language == "python" and "async " in content[node.start_byte:child.start_byte]):
                return True
        return False
    
    def _is_generator(self, node: Node, content: str, language: str) -> bool:
        """Check if function is generator."""
        if language == "python":
            return "yield" in content[node.start_byte:node.end_byte]
        if language in ["javascript", "typescript"]:
            return "*" in content[node.start_byte:min(node.start_byte + 50, node.end_byte)]
        return False
    
    def _is_exported(self, node: Node, content: str, language: str) -> bool:
        """Check if symbol is exported."""
        if language in ["javascript", "typescript"]:
            return "export" in content[max(0, node.start_byte - 50):node.start_byte]
        if language == "go":
            return node.text[0].isupper() if node.text else False
        if language == "rust":
            return "pub " in content[max(0, node.start_byte - 20):node.start_byte]
        return False


# ============================================================================
# Embedding Generator
# ============================================================================

class EmbeddingGenerator:
    """Generates embeddings for code chunks."""
    
    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.model_name = model_name
        self._model = None
    
    @property
    def model(self):
        """Lazy load model."""
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
        return self._model
    
    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts."""
        embeddings = self.model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)
        return embeddings.tolist()
    
    def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for single text."""
        embedding = self.model.encode(text, convert_to_numpy=True, normalize_embeddings=True)
        return embedding.tolist()


# Global embedding generator
embedding_generator = EmbeddingGenerator()


# ============================================================================
# Chunking Strategy
# ============================================================================

def chunk_code(content: str, max_chunk_size: int = 500, overlap: int = 50) -> List[Dict[str, Any]]:
    """Chunk code into overlapping segments for embedding."""
    lines = content.split('\n')
    chunks = []
    
    for i in range(0, len(lines), max_chunk_size - overlap):
        chunk_lines = lines[i:i + max_chunk_size]
        chunk_text = '\n'.join(chunk_lines)
        
        if chunk_text.strip():
            chunks.append({
                "text": chunk_text,
                "start_line": i + 1,
                "end_line": min(i + max_chunk_size, len(lines)),
            })
    
    return chunks


# ============================================================================
# Indexing Service
# ============================================================================

class IndexingService:
    """Main indexing service."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
        self.parser = FileParser()
    
    async def index_repository(self, repository: Repository) -> IndexResult:
        """Index a full repository."""
        result = IndexResult(repository_id=repository.id)
        repo_path = Path(settings.projects_root) / str(repository.project_id) / "repos" / repository.name
        
        if not repo_path.exists():
            result.errors.append(f"Repository path not found: {repo_path}")
            return result
        
        # Update status
        repository.sync_status = "indexing"
        await self.db.flush()
        
        try:
            # Get all files
            files = self._get_repository_files(repo_path)
            result.files_processed = len(files)
            
            # Process each file
            for file_path in files:
                try:
                    parsed = self.parser.parse_file(file_path, repo_path)
                    if parsed:
                        await self._index_file(repository, parsed, file_path.read_bytes())
                        result.symbols_extracted += len(parsed.symbols)
                except Exception as e:
                    result.files_failed += 1
                    result.errors.append(f"{file_path}: {str(e)}")
            
            # Update repository stats
            repository.sync_status = "ready"
            repository.indexed_at = datetime.now(timezone.utc)
            repository.file_count = result.files_processed - result.files_failed
            repository.commit_count = self._get_commit_count(repo_path)
            
            await self.db.flush()
            
        except Exception as e:
            repository.sync_status = "error"
            repository.sync_error = str(e)
            result.errors.append(str(e))
        
        result.completed_at = datetime.now(timezone.utc)
        return result
    
    async def _index_file(self, repository: Repository, parsed: ParsedFile, content_bytes: bytes):
        """Index a single parsed file."""
        # Upsert file
        file_stmt = insert(IndexedFile).values(
            repository_id=repository.id,
            path=parsed.path,
            language=parsed.language,
            size_bytes=parsed.size_bytes,
            lines_count=parsed.lines_count,
            content_hash=parsed.content_hash,
            encoding=parsed.encoding,
            is_binary=parsed.is_binary,
            is_generated=parsed.is_generated,
            last_indexed_at=datetime.now(timezone.utc),
        ).on_conflict_do_update(
            index_elements=["repository_id", "path"],
            set_={
                "language": parsed.language,
                "size_bytes": parsed.size_bytes,
                "lines_count": parsed.lines_count,
                "content_hash": parsed.content_hash,
                "encoding": parsed.encoding,
                "is_binary": parsed.is_binary,
                "is_generated": parsed.is_generated,
                "last_indexed_at": datetime.now(timezone.utc),
            }
        ).returning(IndexedFile.id)
        
        result = await self.db.execute(file_stmt)
        file_id = result.scalar_one()
        
        # Delete old symbols and embeddings
        await self.db.execute(delete(CodeSymbol).where(CodeSymbol.file_id == file_id))
        await self.db.execute(delete(FileEmbedding).where(FileEmbedding.file_id == file_id))
        
        # Insert symbols
        if parsed.symbols:
            symbol_data = []
            for sym in parsed.symbols:
                symbol_data.append({
                    "repository_id": repository.id,
                    "file_id": file_id,
                    "name": sym.name,
                    "qualified_name": sym.qualified_name,
                    "kind": sym.kind,
                    "signature": sym.signature,
                    "docstring": sym.docstring,
                    "start_line": sym.start_line,
                    "end_line": sym.end_line,
                    "start_column": sym.start_column,
                    "end_column": sym.end_column,
                    "is_exported": sym.is_exported,
                    "is_async": sym.is_async,
                    "is_generator": sym.is_generator,
                    "decorators": sym.decorators,
                    "type_parameters": sym.type_parameters,
                    "parameters": sym.parameters,
                    "return_type": sym.return_type,
                    "complexity": sym.complexity,
                    "extra_metadata": sym.metadata,
                })
            
            await self.db.execute(insert(CodeSymbol).values(symbol_data))
        
        # Generate embeddings
        if not parsed.is_binary and parsed.size_bytes > 0:
            content = content_bytes.decode('utf-8', errors='ignore')
            chunks = chunk_code(content)
            
            if chunks:
                texts = [c["text"] for c in chunks]
                embeddings = embedding_generator.generate_embeddings(texts)
                
                embedding_data = []
                for i, (chunk, emb) in enumerate(zip(chunks, embeddings)):
                    embedding_data.append({
                        "repository_id": repository.id,
                        "file_id": file_id,
                        "chunk_index": i,
                        "chunk_text": chunk["text"],
                        "start_line": chunk["start_line"],
                        "end_line": chunk["end_line"],
                        "embedding": emb,
                        "model": embedding_generator.model_name,
                        "dimensions": len(emb),
                    })
                
                await self.db.execute(insert(FileEmbedding).values(embedding_data))
    
    def _get_repository_files(self, repo_path: Path) -> List[Path]:
        """Get all files in repository."""
        files = []
        ignore_patterns = {'.git', '__pycache__', 'node_modules', '.venv', 'venv', 'dist', 'build', '.next', 'target'}
        
        for file_path in repo_path.rglob('*'):
            if file_path.is_file():
                # Check if any parent is ignored
                if any(part in ignore_patterns for part in file_path.parts):
                    continue
                files.append(file_path)
        
        return files
    
    def _get_commit_count(self, repo_path: Path) -> int:
        """Get commit count."""
        try:
            repo = Repo(repo_path)
            return len(list(repo.iter_commits()))
        except Exception:
            return 0
    
    async def search_symbols(
        self,
        repository_id: UUID,
        query: str,
        kind: Optional[str] = None,
        limit: int = 20
    ) -> List[CodeSymbol]:
        """Search code symbols by name."""
        stmt = select(CodeSymbol).where(
            CodeSymbol.repository_id == repository_id,
            CodeSymbol.name.ilike(f"%{query}%")
        )
        
        if kind:
            stmt = stmt.where(CodeSymbol.kind == kind)
        
        stmt = stmt.limit(limit)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())
    
    async def semantic_search(
        self,
        repository_id: UUID,
        query: str,
        model: str = "sentence-transformers/all-MiniLM-L6-v2",
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """Semantic search using vector embeddings."""
        query_embedding = embedding_generator.generate_embedding(query)
        
        # Use pgvector for similarity search
        from sqlalchemy import text
        
        stmt = text("""
            SELECT fe.*, if.path, if.language
            FROM file_embeddings fe
            JOIN indexed_files if ON fe.file_id = if.id
            WHERE fe.repository_id = :repo_id
            AND fe.model = :model
            ORDER BY fe.embedding <=> :embedding
            LIMIT :limit
        """)
        
        result = await self.db.execute(stmt, {
            "repo_id": str(repository_id),
            "model": model,
            "embedding": query_embedding,
            "limit": limit,
        })
        
        return [dict(row._mapping) for row in result]


# ============================================================================
# Repository Sync Service
# ============================================================================

class RepositorySyncService:
    """Handles repository cloning and syncing."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def clone_repository(self, repository: Repository) -> bool:
        """Clone repository to local path."""
        repo_path = Path(settings.projects_root) / str(repository.project_id) / "repos" / repository.name
        repo_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            # Use credentials if available
            clone_url = repository.clone_url
            if repository.credentials_encrypted:
                # Decrypt and inject credentials
                pass  # TODO: implement credential injection
            
            Repo.clone_from(clone_url, repo_path, branch=repository.default_branch, depth=1)
            
            repository.sync_status = "cloned"
            repository.last_synced_at = datetime.now(timezone.utc)
            await self.db.flush()
            return True
            
        except GitCommandError as e:
            repository.sync_status = "error"
            repository.sync_error = str(e)
            await self.db.flush()
            return False
    
    async def sync_repository(self, repository: Repository) -> bool:
        """Sync repository with remote."""
        repo_path = Path(settings.projects_root) / str(repository.project_id) / "repos" / repository.name
        
        if not repo_path.exists():
            return await self.clone_repository(repository)
        
        try:
            repo = Repo(repo_path)
            origin = repo.remotes.origin
            origin.fetch()
            
            # Check if behind
            current = repo.head.commit
            remote = repo.commit(f"origin/{repository.default_branch}")
            
            if current != remote:
                repo.git.pull()
                repository.sync_status = "outdated"
            else:
                repository.sync_status = "ready"
            
            repository.last_synced_at = datetime.now(timezone.utc)
            await self.db.flush()
            return True
            
        except Exception as e:
            repository.sync_status = "error"
            repository.sync_error = str(e)
            await self.db.flush()
            return False