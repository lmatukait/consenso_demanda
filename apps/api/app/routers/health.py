import logging

from fastapi import APIRouter, HTTPException, status
from app.config import get_settings
from app.database import test_database_connection

router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)


@router.get("/health")
def health_check() -> dict[str, str]:
    settings = get_settings()
    return {"status": "ok", "app": settings.app_name}


@router.get("/health/db")
def database_health_check() -> dict[str, str]:
    try:
        test_database_connection()
    except Exception as exc:
        logger.warning("Health check do banco falhou: %s", exc.__class__.__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="database_unavailable",
        ) from exc

    return {"status": "ok", "database": "connected"}
