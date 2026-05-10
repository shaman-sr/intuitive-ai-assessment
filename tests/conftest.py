"""
Shared test fixtures.

Provides:
- In-memory SQLite database for test isolation
- Async HTTP test client with overridden dependencies
- Mock provider injection (zero delay)
- API key for authenticated requests
"""

from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from vm_manager.core.config import Settings
from vm_manager.db.base import Base
from vm_manager.db.session import get_db_session
from vm_manager.main import create_app
from vm_manager.providers.factory import get_cloud_provider
from vm_manager.providers.mock_provider import MockProvider

# Test API key
TEST_API_KEY = "test-api-key-12345"

# In-memory test engine (shared across all tests in a session)
_test_engine = create_async_engine(
    "sqlite+aiosqlite:///:memory:",
    connect_args={"check_same_thread": False},
)
_test_session_factory = async_sessionmaker(
    bind=_test_engine, class_=AsyncSession, expire_on_commit=False
)


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide a clean database session for each test."""
    async with _test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with _test_session_factory() as session:
        try:
            yield session
        finally:
            await session.rollback()

    async with _test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
def mock_provider() -> MockProvider:
    """Provide a fresh MockProvider with zero delay."""
    provider = MockProvider()
    provider._delay = 0.0
    return provider


@pytest_asyncio.fixture
async def client(
    db_session: AsyncSession, mock_provider: MockProvider
) -> AsyncGenerator[AsyncClient, None]:
    """Provide an async HTTP test client with overridden dependencies."""
    app = create_app()

    # Set test settings on app.state so middleware can read them
    test_settings = Settings(
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        API_KEY=TEST_API_KEY,
        CLOUD_PROVIDER="mock",
        SIMULATE_DELAY_SECONDS=0.0,
        ENVIRONMENT="testing",
        LOG_LEVEL="WARNING",
    )
    app.state.settings = test_settings

    # Override FastAPI dependencies
    async def _get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db_session] = _get_db
    app.dependency_overrides[get_cloud_provider] = lambda: mock_provider

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
def auth_headers() -> dict[str, str]:
    """Headers with a valid API key."""
    return {"X-API-Key": TEST_API_KEY}
