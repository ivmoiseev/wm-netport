"""
Тесты для TCP-отправки: при подключённом сокете — send(), при отключении — отброс.
"""
from unittest.mock import MagicMock, patch

import pytest

from src.network import TcpSender


def test_try_send_calls_send_when_connected():
    """При подключённом сокете try_send(data) вызывает send() с этими байтами."""
    mock_sock = MagicMock()
    mock_sock.send.return_value = 5
    sender = TcpSender("127.0.0.1", 9000)
    sender._sock = mock_sock
    sender.try_send(b"hello")
    mock_sock.send.assert_called_once_with(b"hello")


def test_try_send_does_nothing_when_not_connected():
    """При отсутствии соединения try_send не вызывает send, данные отбрасываются."""
    sender = TcpSender("127.0.0.1", 9000)
    sender._sock = None
    sender.try_send(b"hello")
    # Нет сокета — send не вызывается (ничего не падает)


def test_try_send_clears_sock_on_error():
    """При ошибке send (например BrokenPipeError) сокет сбрасывается, данные отброшены."""
    mock_sock = MagicMock()
    mock_sock.send.side_effect = BrokenPipeError
    sender = TcpSender("127.0.0.1", 9000)
    sender._sock = mock_sock
    sender.try_send(b"x")
    assert sender._sock is None


def test_try_send_on_blocking_io_error_does_not_clear_socket():
    """При BlockingIOError (буфер полон) сокет остаётся — следующие отправки возможны."""
    mock_sock = MagicMock()
    mock_sock.send.side_effect = BlockingIOError
    sender = TcpSender("127.0.0.1", 9000)
    sender._sock = mock_sock
    sender.try_send(b"x")
    assert sender._sock is mock_sock
