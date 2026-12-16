import os

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base

# Set SQLALCHEMY_DATABASE_URL (or DATABASE_URL) to point at another database.
# docker-compose.yml sets it to the bundled Postgres service.
SQLALCHEMY_DATABASE_URL = (
    os.getenv("SQLALCHEMY_DATABASE_URL")
    or os.getenv("DATABASE_URL")
    or "postgresql+asyncpg://postgres:postgres@localhost:5432/genesisweb"
)

# SQL statement logging is off unless SQL_ECHO=1.
engine = create_async_engine(SQLALCHEMY_DATABASE_URL, echo=os.getenv("SQL_ECHO") == "1")
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

Base = declarative_base()

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
