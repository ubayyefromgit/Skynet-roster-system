from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import InstrumentedAttribute
import os
from typing import AsyncGenerator

# Use standard postgresql driver for sync operations (migrations) and asyncpg for async operations
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://skynet:skynet@localhost:5433/skynet_roster")

engine = create_async_engine(
    DATABASE_URL,
    echo=os.getenv("SQL_ECHO", "False").lower() == "true",
    pool_pre_ping=True,
    pool_size=20,
    max_overflow=10
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False
)

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
