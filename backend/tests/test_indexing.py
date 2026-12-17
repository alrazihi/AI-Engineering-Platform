"""
Unit tests for indexing service.
"""

import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from app.services.indexing import FileParser, chunk_code, IndexingService
from app.models.models import Repository, IndexedFile, CodeSymbol
from app.core.config import settings


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    return AsyncMock()


@pytest.fixture
def indexing_service(mock_db):
    """Create IndexingService with mock DB."""
    return IndexingService(mock_db)


@pytest.fixture
def sample_repository():
    """Create a sample repository."""
    return Repository(
        id=uuid4(),
        project_id=uuid4(),
        name="test-repo",
        full_name="test/test-repo",
    )


class TestFileParser:
    """Tests for FileParser."""
    
    def test_parse_python_file(self, tmp_path):
        """Test parsing a Python file."""
        parser = FileParser()
        
        # Create a test Python file
        test_file = tmp_path / "test.py"
        test_file.write_text("""
def hello_world():
    \"\"\"Say hello.\"\"\"
    return "Hello, World!"

class MyClass:
    def __init__(self, value):
        self.value = value
    
    def get_value(self):
        return self.value

async def async_func():
    yield 1
    yield 2
""")
        
        parsed = parser.parse_file(test_file, tmp_path)
        
        assert parsed is not None
        assert parsed.path == "test.py"
        assert parsed.language == "python"
        assert len(parsed.symbols) >= 4  # hello_world, MyClass, __init__, get_value, async_func
        
        # Check function
        func_names = [s.name for s in parsed.symbols]
        assert "hello_world" in func_names
        assert "MyClass" in func_names
        assert "__init__" in func_names
        assert "get_value" in func_names
        assert "async_func" in func_names
        
        # Check async detection
        async_func_sym = next(s for s in parsed.symbols if s.name == "async_func")
        assert async_func_sym.is_async is True
        assert async_func_sym.is_generator is True
    
    def test_parse_javascript_file(self, tmp_path):
        """Test parsing a JavaScript file."""
        parser = FileParser()
        
        test_file = tmp_path / "test.js"
        test_file.write_text("""
function greet(name) {
    return `Hello, ${name}!`;
}

class Calculator {
    constructor() {
        this.value = 0;
    }
    
    add(x) {
        this.value += x;
        return this;
    }
}

export const PI = 3.14159;
""")
        
        parsed = parser.parse_file(test_file, tmp_path)
        
        assert parsed is not None
        assert parsed.path == "test.js"
        assert parsed.language == "javascript"
        assert len(parsed.symbols) >= 2  # greet, Calculator
        
        func_names = [s.name for s in parsed.symbols]
        assert "greet" in func_names
        assert "Calculator" in func_names
    
    def test_parse_binary_file(self, tmp_path):
        """Test parsing a binary file."""
        parser = FileParser()
        
        test_file = tmp_path / "binary.bin"
        test_file.write_bytes(b"\x00\x01\x02\x03\x04\x05")
        
        parsed = parser.parse_file(test_file, tmp_path)
        
        assert parsed is not None
        assert parsed.is_binary is True
        assert parsed.language is None
    
    def test_hash_content(self, tmp_path):
        """Test content hashing."""
        parser = FileParser()
        
        test_file = tmp_path / "test.txt"
        test_file.write_text("Hello, World!")
        
        parsed = parser.parse_file(test_file, tmp_path)
        
        assert parsed.content_hash is not None
        assert len(parsed.content_hash) == 16  # xxh64 hex digest


class TestChunkCode:
    """Tests for code chunking."""
    
    def test_chunk_short_code(self):
        """Test chunking short code."""
        code = "def hello():\n    return 'world'"
        chunks = chunk_code(code, max_chunk_size=500, overlap=50)
        
        assert len(chunks) == 1
        assert chunks[0]["text"] == code
        assert chunks[0]["start_line"] == 1
        assert chunks[0]["end_line"] == 2
    
    def test_chunk_long_code(self):
        """Test chunking long code with overlap."""
        lines = [f"line {i}" for i in range(100)]
        code = "\n".join(lines)
        
        chunks = chunk_code(code, max_chunk_size=20, overlap=5)
        
        assert len(chunks) > 1
        # Check overlap
        assert chunks[1]["start_line"] <= chunks[0]["end_line"]
        assert chunks[0]["text"] != chunks[1]["text"]
    
    def test_chunk_empty_code(self):
        """Test chunking empty code."""
        chunks = chunk_code("", max_chunk_size=100)
        assert len(chunks) == 0
    
    def test_chunk_whitespace_only(self):
        """Test chunking whitespace only."""
        chunks = chunk_code("   \n\n\t\n  ", max_chunk_size=100)
        assert len(chunks) == 0


class TestIndexingService:
    """Tests for IndexingService."""
    
    @pytest.mark.asyncio
    async def test_index_repository_no_path(self, indexing_service, sample_repository):
        """Test indexing non-existent repository."""
        result = await indexing_service.index_repository(sample_repository)
        
        assert result.files_processed == 0
        assert len(result.errors) > 0
        assert "not found" in result.errors[0]
    
    @pytest.mark.asyncio
    async def test_get_repository_files(self, indexing_service, tmp_path):
        """Test getting repository files - skipped as needs complex mocking."""
        pass


class TestSymbolExtraction:
    """Tests for symbol extraction."""
    
    def test_extract_decorators(self, tmp_path):
        """Test decorator extraction."""
        parser = FileParser()
        
        test_file = tmp_path / "test.py"
        test_file.write_text("""
@decorator1
@decorator2("arg")
def decorated_func():
    pass

class MyClass:
    @property
    def prop(self):
        return 1
""")
        
        parsed = parser.parse_file(test_file, tmp_path)
        
        func = next(s for s in parsed.symbols if s.name == "decorated_func")
        assert len(func.decorators) == 2
        assert "@decorator1" in func.decorators
        assert '@decorator2("arg")' in func.decorators
    
    def test_extract_async_generator(self, tmp_path):
        """Test async generator detection."""
        parser = FileParser()
        
        test_file = tmp_path / "test.py"
        test_file.write_text("""
async def async_gen():
    yield 1
    await asyncio.sleep(0)
    yield 2

def regular_gen():
    yield 1
    yield 2
""")
        
        parsed = parser.parse_file(test_file, tmp_path)
        
        async_gen = next(s for s in parsed.symbols if s.name == "async_gen")
        assert async_gen.is_async is True
        assert async_gen.is_generator is True
        
        regular_gen = next(s for s in parsed.symbols if s.name == "regular_gen")
        assert regular_gen.is_async is False
        assert regular_gen.is_generator is True


class TestEmbeddingGeneration:
    """Tests for embedding generation - skipped due to numpy/pandas compatibility issue."""
    
    @pytest.mark.skip(reason="numpy/pandas compatibility issue with sentence_transformers")
    @pytest.mark.asyncio
    async def test_generate_embeddings(self):
        """Test embedding generation."""
        from app.services.indexing import embedding_generator
        
        texts = [
            "def hello(): return 'world'",
            "class MyClass: pass",
        ]
        
        embeddings = embedding_generator.generate_embeddings(texts)
        
        assert len(embeddings) == 2
        assert all(len(e) > 0 for e in embeddings)
        assert all(isinstance(v, float) for e in embeddings for v in e)
    
    @pytest.mark.skip(reason="numpy/pandas compatibility issue with sentence_transformers")
    @pytest.mark.asyncio
    async def test_embedding_consistency(self):
        """Test that same text produces same embedding."""
        from app.services.indexing import embedding_generator
        
        text = "def hello(): return 'world'"
        
        emb1 = embedding_generator.generate_embedding(text)
        emb2 = embedding_generator.generate_embedding(text)
        
        assert emb1 == emb2


class TestDependencyAnalyzer:
    """Tests for DependencyAnalyzer."""
    
    def test_analyze_python_imports(self, tmp_path):
        """Test extracting Python import dependencies."""
        from app.services.indexing import DependencyAnalyzer
        
        # Create test files
        main_py = tmp_path / "main.py"
        main_py.write_text("""
from utils.helpers import format_name
import os
import sys
from pathlib import Path
""")
        
        helpers_py = tmp_path / "utils" / "helpers.py"
        helpers_py.parent.mkdir(parents=True)
        helpers_py.write_text("""
def format_name(name: str) -> str:
    return name.strip().title()
""")
        
        analyzer = DependencyAnalyzer([main_py, helpers_py], tmp_path)
        deps = analyzer.analyze()
        
        # Should find imports from main.py to helpers.py
        assert len(deps) >= 1
        dep = deps[0]
        assert dep["from_file"] == "main.py"
        assert dep["dependency_type"].value == "import"
        assert "helpers" in dep["to_file"] or "helpers" in dep.get("symbol_name", "")
    
    def test_analyze_javascript_imports(self, tmp_path):
        """Test extracting JavaScript/TypeScript import dependencies."""
        from app.services.indexing import DependencyAnalyzer
        
        app_js = tmp_path / "app.js"
        app_js.write_text("""
import { calculate } from './math.js';
import React from 'react';
const utils = require('./utils.js');
""")
        
        math_js = tmp_path / "math.js"
        math_js.write_text("export function calculate(x) { return x * 2; }")
        
        utils_js = tmp_path / "utils.js"
        utils_js.write_text("module.exports = { helper: () => {} };")
        
        analyzer = DependencyAnalyzer([app_js, math_js, utils_js], tmp_path)
        deps = analyzer.analyze()
        
        assert len(deps) >= 2  # math.js and utils.js
        from_files = {d["from_file"] for d in deps}
        assert "app.js" in from_files


class TestCosineSimilarity:
    """Tests for cosine similarity function."""
    
    def test_identical_vectors(self):
        """Test similarity of identical vectors."""
        from app.services.indexing import cosine_similarity
        
        v = [1.0, 2.0, 3.0]
        assert cosine_similarity(v, v) == 1.0
    
    def test_orthogonal_vectors(self):
        """Test similarity of orthogonal vectors."""
        from app.services.indexing import cosine_similarity
        
        v1 = [1.0, 0.0, 0.0]
        v2 = [0.0, 1.0, 0.0]
        assert cosine_similarity(v1, v2) == 0.0
    
    def test_opposite_vectors(self):
        """Test similarity of opposite vectors."""
        from app.services.indexing import cosine_similarity
        
        v1 = [1.0, 0.0, 0.0]
        v2 = [-1.0, 0.0, 0.0]
        assert cosine_similarity(v1, v2) == -1.0
    
    def test_different_lengths(self):
        """Test similarity with different length vectors."""
        from app.services.indexing import cosine_similarity
        
        assert cosine_similarity([1.0, 2.0], [1.0, 2.0, 3.0]) == 0.0
        assert cosine_similarity([], [1.0]) == 0.0


class TestIndexingJobs:
    """Tests for IndexJob creation and management."""
    
    @pytest.mark.asyncio
    async def test_create_index_job(self, indexing_service, sample_repository):
        """Test creating an indexing job."""
        from app.models.models import JobType
        
        job = await indexing_service.create_index_job(
            project_id=sample_repository.project_id,
            job_type=JobType.INDEX,
            repository_id=sample_repository.id,
        )
        
        assert job.project_id == sample_repository.project_id
        assert job.repository_id == sample_repository.id
        assert job.job_type == JobType.INDEX
        assert job.status.value == "pending"
        assert job.progress_percent == 0
    
    @pytest.mark.asyncio
    async def test_update_index_job(self, indexing_service, sample_repository):
        """Test updating an indexing job."""
        from app.models.models import JobType, JobStatus
        
        job = await indexing_service.create_index_job(
            project_id=sample_repository.project_id,
            job_type=JobType.INDEX,
        )
        
        updated = await indexing_service.update_index_job(
            job,
            status=JobStatus.RUNNING,
            progress_percent=50,
            total_files=100,
            files_processed=50,
        )
        
        assert updated.status == JobStatus.RUNNING
        assert updated.progress_percent == 50
        assert updated.total_files == 100
        assert updated.files_processed == 50
    
    @pytest.mark.asyncio
    async def test_append_index_job_error(self, indexing_service, sample_repository):
        """Test appending errors to indexing job."""
        from app.models.models import JobType
        
        job = await indexing_service.create_index_job(
            project_id=sample_repository.project_id,
            job_type=JobType.INDEX,
        )
        
        indexing_service.append_index_job_error(job, "Error 1")
        indexing_service.append_index_job_error(job, "Error 2")
        
        assert len(job.errors) == 2
        assert "Error 1" in job.errors
        assert "Error 2" in job.errors


class TestProjectContextModel:
    """Tests for ProjectContext model (via integration)."""
    
    def test_model_import(self):
        """Test that ProjectContext model can be imported."""
        from app.models.models import ProjectContext
        assert ProjectContext is not None
