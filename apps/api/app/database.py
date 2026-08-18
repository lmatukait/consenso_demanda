import logging
from collections.abc import Generator
from time import monotonic

import pyodbc
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine, URL
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)
POOL_CHECKOUT_WARNING_SECONDS = 60.0


def _reset_mssql_connection(dbapi_connection, _connection_record, reset_state) -> None:  # noqa: ANN001
    """Reset SQL Server state even when SQLAlchemy considers the transaction closed."""
    try:
        if not reset_state.terminate_only:
            dbapi_connection.execute("{call sys.sp_reset_connection}")
    finally:
        # Keep pyodbc's own transaction tracking synchronized with SQL Server.
        dbapi_connection.rollback()


def _record_pool_checkout(_dbapi_connection, connection_record, _connection_proxy) -> None:  # noqa: ANN001
    connection_record.info["checked_out_at"] = monotonic()


def _log_long_pool_checkout(dbapi_connection, connection_record) -> None:  # noqa: ANN001
    checked_out_at = connection_record.info.pop("checked_out_at", None)
    if checked_out_at is None:
        return

    elapsed_seconds = monotonic() - checked_out_at
    if elapsed_seconds >= POOL_CHECKOUT_WARNING_SECONDS:
        logger.warning(
            "Conexao SQL permaneceu %.1fs fora do pool antes do check-in (conexao=%s).",
            elapsed_seconds,
            id(dbapi_connection),
        )


def build_connection_url(settings: Settings | None = None) -> URL:
    settings = settings or get_settings()
    if not settings.is_sql_server:
        raise ValueError("DB_TYPE deve ser mssql para esta versao do portal.")

    common_query = {
        "driver": settings.db_driver,
        "Encrypt": settings.db_encrypt,
        "TrustServerCertificate": settings.db_trust_server_certificate,
        "APP": settings.app_name,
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
    # SQLAlchemy already owns the application connection pool. Disabling the
    # second pool maintained by pyodbc prevents recycled/disposed connections
    # from remaining as unidentified sleeping sessions in SQL Server.
    pyodbc.pooling = False
    connection_url = build_connection_url(settings)
    engine = create_engine(
        connection_url,
        pool_pre_ping=True,
        pool_recycle=1800,
        # A rotina de reset abaixo substitui o rollback padrão do QueuePool.
        pool_reset_on_return=None,
        future=True,
        fast_executemany=True,
    )
    event.listen(engine, "reset", _reset_mssql_connection)
    event.listen(engine, "checkout", _record_pool_checkout)
    event.listen(engine, "checkin", _log_long_pool_checkout)
    return engine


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
        # SELECTs also autobegin a transaction with SQLAlchemy/pyodbc. Make the
        # rollback explicit before returning the connection to the pool so a
        # read-only request can never leave an idle transaction in SQL Server.
        try:
            db.rollback()
        finally:
            db.close()


def test_database_connection() -> None:
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Falha ao testar conexao com o SQL Server.")
        raise
