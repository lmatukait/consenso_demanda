from unittest.mock import Mock, call

import pyodbc
import pytest
from fastapi.routing import APIRoute

from app import database
from app.config import Settings
from app.main import create_app


def test_get_db_rolls_back_before_closing_session(monkeypatch) -> None:
    session = Mock()
    monkeypatch.setattr(database, "get_engine", Mock())
    monkeypatch.setattr(database, "SessionLocal", Mock(return_value=session))

    dependency = database.get_db()

    assert next(dependency) is session
    dependency.close()

    assert session.method_calls == [
        call.rollback(),
        call.close(),
    ]


def test_get_db_rolls_back_and_closes_after_endpoint_error(monkeypatch) -> None:
    session = Mock()
    monkeypatch.setattr(database, "get_engine", Mock())
    monkeypatch.setattr(database, "SessionLocal", Mock(return_value=session))
    dependency = database.get_db()
    next(dependency)

    with pytest.raises(RuntimeError, match="endpoint failed"):
        dependency.throw(RuntimeError("endpoint failed"))

    assert session.method_calls == [
        call.rollback(),
        call.close(),
    ]


def test_get_db_closes_session_even_if_rollback_fails(monkeypatch) -> None:
    session = Mock()
    session.rollback.side_effect = RuntimeError("connection lost")
    monkeypatch.setattr(database, "get_engine", Mock())
    monkeypatch.setattr(database, "SessionLocal", Mock(return_value=session))
    dependency = database.get_db()
    next(dependency)

    with pytest.raises(RuntimeError, match="connection lost"):
        dependency.close()

    session.close.assert_called_once_with()


def test_engine_uses_single_pool_and_explicit_rollback_reset(monkeypatch) -> None:
    captured: dict[str, object] = {}
    expected_engine = Mock()
    listen = Mock()

    def fake_create_engine(url, **kwargs):  # noqa: ANN001, ANN003
        captured["url"] = url
        captured.update(kwargs)
        return expected_engine

    monkeypatch.setattr(database, "create_engine", fake_create_engine)
    monkeypatch.setattr(database.event, "listen", listen)
    monkeypatch.setattr(pyodbc, "pooling", True)
    settings = Settings(
        app_name="consenso-demanda-api",
        db_host="sql.example.internal",
        db_name="consenso",
        db_user="service-user",
        db_password="secret",
    )

    engine = database.create_sqlalchemy_engine(settings)

    assert engine is expected_engine
    assert pyodbc.pooling is False
    assert captured["pool_reset_on_return"] is None
    assert captured["url"].query["APP"] == "consenso-demanda-api"
    assert listen.call_args_list == [
        call(expected_engine, "reset", database._reset_mssql_connection),
        call(expected_engine, "checkout", database._record_pool_checkout),
        call(expected_engine, "checkin", database._log_long_pool_checkout),
    ]


def test_mssql_pool_reset_clears_server_and_driver_transaction_state() -> None:
    connection = Mock()
    reset_state = Mock(terminate_only=False)

    database._reset_mssql_connection(connection, Mock(), reset_state)

    assert connection.method_calls == [
        call.execute("{call sys.sp_reset_connection}"),
        call.rollback(),
    ]


def test_terminated_connection_only_resets_driver_transaction_state() -> None:
    connection = Mock()
    reset_state = Mock(terminate_only=True)

    database._reset_mssql_connection(connection, Mock(), reset_state)

    connection.execute.assert_not_called()
    connection.rollback.assert_called_once_with()


def test_all_request_database_dependencies_close_before_response_is_sent() -> None:
    database_dependencies = [
        dependency
        for route in create_app().routes
        if isinstance(route, APIRoute)
        for dependency in route.dependant.dependencies
        if dependency.call is database.get_db
    ]

    assert database_dependencies
    assert all(dependency.scope == "function" for dependency in database_dependencies)
