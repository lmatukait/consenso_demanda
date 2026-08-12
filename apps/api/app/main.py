from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.routers import cenarios, colaboracao, dimensoes, health, importacoes


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        debug=settings.app_debug,
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(_request, _exc):  # noqa: ANN001
        return JSONResponse(
            status_code=503,
            content={"detail": "database_unavailable"},
        )

    app.include_router(health.router, prefix="/api")
    app.include_router(cenarios.router, prefix="/api")
    app.include_router(colaboracao.router, prefix="/api")
    app.include_router(dimensoes.router, prefix="/api")
    app.include_router(importacoes.router, prefix="/api")
    return app


app = create_app()
