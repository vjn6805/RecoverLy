from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.config import settings
from backend.app.database import init_db, get_db
from backend.app.utils.logging import setup_logging, get_logger
from backend.app.api import health, dataset, cases, batch, metrics, dashboard

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    logger.info("Starting Recoverly backend", extra={"app_env": settings.app_env})
    init_db()
    logger.info("Database initialized")
    yield
    logger.info("Shutting down Recoverly backend")


app = FastAPI(
    title="Recoverly API",
    description="AI-powered payment recovery agent with diagnosis-first approach",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(dataset.router, prefix="/api", tags=["dataset"])
app.include_router(cases.router, prefix="/api", tags=["cases"])
app.include_router(batch.router, prefix="/api", tags=["batch"])
app.include_router(metrics.router, prefix="/api", tags=["metrics"])
app.include_router(dashboard.router, prefix="/api", tags=["dashboard"])


@app.get("/")
async def root():
    return {
        "name": "Recoverly API",
        "version": "0.1.0",
        "status": "running",
        "docs": "/docs",
    }