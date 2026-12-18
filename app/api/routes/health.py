from fastapi import APIRouter
from sqlalchemy import text
from app.core.database import engine

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Application health")
def health():
    return {"status": "ok", "service": "paylink-api"}


@router.get("/health/database", summary="Database health")
def database_health():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}
