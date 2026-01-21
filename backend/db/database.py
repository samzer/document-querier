import os
import ssl
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import StaticPool
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "")


def convert_database_url(url: str) -> tuple:
    """Convert database URL for asyncpg compatibility."""
    if not url:
        return "", {}

    # Handle SQLite URLs (for testing)
    if url.startswith("sqlite"):
        return url, {}

    # Parse the URL
    parsed = urlparse(url)

    # Check for sslmode in query params
    query_params = parse_qs(parsed.query)
    use_ssl = "sslmode" in query_params and query_params["sslmode"][0] in ["require", "verify-ca", "verify-full"]

    # Remove ALL query params - asyncpg doesn't accept most of them
    # (sslmode, channel_binding, etc. are not supported)
    # Rebuild URL with postgresql+asyncpg scheme and NO query params
    new_scheme = "postgresql+asyncpg" if parsed.scheme == "postgresql" else parsed.scheme
    new_parsed = parsed._replace(scheme=new_scheme, query="")
    new_url = urlunparse(new_parsed)

    # Build connect_args for SSL
    connect_args = {}
    if use_ssl:
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE
        connect_args["ssl"] = ssl_context

    return new_url, connect_args


ASYNC_DATABASE_URL, connect_args = convert_database_url(DATABASE_URL)

# Configure engine based on database type
if ASYNC_DATABASE_URL.startswith("sqlite"):
    # SQLite configuration for testing
    engine = create_async_engine(
        ASYNC_DATABASE_URL,
        echo=False,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
else:
    # PostgreSQL configuration for production
    engine = create_async_engine(
        ASYNC_DATABASE_URL,
        echo=False,
        connect_args=connect_args,
        pool_recycle=300,  # Recycle connections after 5 minutes
        pool_pre_ping=True,  # Test connections before using them
        pool_size=5,  # Number of connections to keep open
        max_overflow=10,  # Max additional connections beyond pool_size
    )

async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with async_session() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db():
    """Initialize database tables."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
