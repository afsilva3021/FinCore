from unittest.mock import MagicMock, patch

from fincore.presentation.health import database_is_ready


def test_database_is_ready_when_query_succeeds() -> None:
    cursor = MagicMock()
    cursor.__enter__.return_value = cursor
    with patch("fincore.presentation.health.connection.cursor", return_value=cursor):
        assert database_is_ready() is True
    cursor.execute.assert_called_once_with("SELECT 1")


def test_database_is_not_ready_when_query_fails() -> None:
    cursor = MagicMock()
    cursor.__enter__.return_value = cursor
    cursor.execute.side_effect = RuntimeError("database unavailable")
    with patch("fincore.presentation.health.connection.cursor", return_value=cursor):
        assert database_is_ready() is False
