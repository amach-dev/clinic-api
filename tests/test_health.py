from unittest.mock import MagicMock, Mock

import pytest
from fastapi import HTTPException, status
from sqlalchemy.exc import SQLAlchemyError

from app.routers import health


def make_engine_with_connection():
    engine = Mock()
    connection = Mock()
    context_manager = MagicMock()
    context_manager.__enter__.return_value = connection
    context_manager.__exit__.return_value = False
    engine.connect.return_value = context_manager
    return engine, connection


def test_health_check_returns_healthy_when_database_query_succeeds(monkeypatch):
    engine, connection = make_engine_with_connection()
    monkeypatch.setattr(health, "engine", engine)

    assert health.health_check() == {"status": "healthy"}

    engine.connect.assert_called_once_with()
    connection.execute.assert_called_once()
    assert str(connection.execute.call_args.args[0]) == "SELECT 1"


@pytest.mark.parametrize("failure_stage", ["connect", "query"])
def test_health_check_returns_503_when_database_is_unavailable(
    monkeypatch,
    failure_stage,
):
    engine, connection = make_engine_with_connection()
    error = SQLAlchemyError("simulated database outage")

    if failure_stage == "connect":
        engine.connect.side_effect = error
    else:
        connection.execute.side_effect = error

    monkeypatch.setattr(health, "engine", engine)

    with pytest.raises(HTTPException) as exc_info:
        health.health_check()

    assert exc_info.value.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert exc_info.value.detail == "Database unavailable"
