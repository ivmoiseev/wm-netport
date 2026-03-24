"""
Тесты TCP-сервера копии потока: рассылка клиентам, снятие при ошибке send.
"""
import errno
from unittest.mock import MagicMock, patch

from src.network import TcpMirrorServer


def test_try_send_calls_send_on_each_client():
    """try_send передаёт байты в send() каждого клиента в списке."""
    srv = TcpMirrorServer(9000)
    m1, m2 = MagicMock(), MagicMock()
    srv._clients.extend([m1, m2])
    srv.try_send(b"hello")
    m1.send.assert_called_once_with(b"hello")
    m2.send.assert_called_once_with(b"hello")


def test_try_send_does_nothing_when_no_clients():
    """Без клиентов try_send не падает."""
    srv = TcpMirrorServer(9000)
    srv.try_send(b"hello")


def test_try_send_removes_client_on_broken_pipe():
    """При BrokenPipeError клиент закрывается и убирается из списка."""
    srv = TcpMirrorServer(9000)
    bad = MagicMock()
    bad.send.side_effect = BrokenPipeError()
    good = MagicMock()
    srv._clients.extend([bad, good])
    srv.try_send(b"x")
    assert bad not in srv._clients
    assert good in srv._clients
    bad.close.assert_called_once()


def test_try_send_on_blocking_io_error_keeps_client():
    """При BlockingIOError клиент остаётся в списке."""
    mock_sock = MagicMock()
    mock_sock.send.side_effect = BlockingIOError
    srv = TcpMirrorServer(9000)
    srv._clients.append(mock_sock)
    srv.try_send(b"x")
    assert mock_sock in srv._clients


@patch("src.network.socket.socket")
def test_start_returns_false_on_bind_error(mock_socket_cls):
    """При ошибке bind start() возвращает False, поток accept не обязан жить."""
    mock_sock = MagicMock()
    mock_sock.bind.side_effect = OSError(errno.EADDRINUSE, "in use")
    mock_socket_cls.return_value = mock_sock
    srv = TcpMirrorServer(9000)
    import threading

    stop = threading.Event()
    assert srv.start(stop) is False
    assert srv._listen_sock is None
