import os
from pathlib import Path

from dotenv import load_dotenv

# Values in backend/.env (for example OPENAI_API_KEY) fill in anything the shell has not set.
# This runs before the app modules are imported, because some read the environment at import time.
load_dotenv(Path(__file__).resolve().parent / ".env", override=False)

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.db.session import engine, Base
from app.api.api_v1 import api_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # For development only: create tables on startup. 
    # In production, Alembic migrations should be used.
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    except Exception as e:
        print(f"⚠️ Could not connect to PostgreSQL database during startup: {e}")
        print("⚠️ Genesis Engine REST APIs will still function, but Database APIs may fail.")
    yield
    try:
        await engine.dispose()
    except Exception:
        pass

app = FastAPI(
    title="GenesisWeb AI",
    description="Autonomous Software Development Platform API",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    # Explicit origins for credentials; override with ALLOWED_ORIGINS (comma-separated)
    allow_origins=[
        origin.strip()
        for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")

@app.get("/health")
async def health_check():
    return {"status": "ok"}
