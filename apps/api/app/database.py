import logging
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, URL
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


def build_connection_url(settings: Settings | None = None) -> URL:
    settings = settings or get_settings()
    if not settings.is_sql_server:
        raise ValueError("DB_TYPE deve ser mssql para esta versao do portal.")

    common_query = {
        "driver": settings.db_driver,
        "Encrypt": settings.db_encrypt,
        "TrustServerCertificate": settings.db_trust_server_certificate,
    }

    if settings.db_use_windows_auth:
        return URL.create(
            "mssql+pyodbc",
            host=settings.db_host,
            port=settings.db_port,
            database=settings.db_name,
            query={**common_query, "Trusted_Connection": "yes"},
        )

    return URL.create(
        "mssql+pyodbc",
        username=settings.db_user,
        password=settings.db_password,
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
        query=common_query,
    )


def create_sqlalchemy_engine(settings: Settings | None = None) -> Engine:
    connection_url = build_connection_url(settings)
    return create_engine(
        connection_url,
        pool_pre_ping=True,
        pool_recycle=1800,
        future=True,
        fast_executemany=True,
    )


_engine: Engine | None = None
SessionLocal = sessionmaker(autocommit=False, autoflush=False, future=True)


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = create_sqlalchemy_engine()
        SessionLocal.configure(bind=_engine)
    return _engine


def get_db() -> Generator[Session, None, None]:
    get_engine()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_database_connection() -> None:
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Falha ao testar conexao com o SQL Server.")
        raise
