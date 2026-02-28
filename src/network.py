"""
TCP-клиент для дублирования потока: отправка байт без буфера при отключении, переподключение с backoff.
"""
import socket
import threading
import time


class TcpSender:
    """
    Отправка байт по TCP. При отсутствии соединения данные отбрасываются (не буферизуются).
    Сокет в неблокирующем режиме, чтобы send не останавливал мост COM.
    """

    def __init__(self, host: str, port: int):
        self._host = host
        self._port = port
        self._sock: socket.socket | None = None
        self._lock = threading.Lock()

    def try_connect(self) -> bool:
        """Попытаться подключиться. Возвращает True при успехе."""
        with self._lock:
            self._close_socket()
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(5.0)
                s.connect((self._host, self._port))
                s.setblocking(False)
                self._sock = s
                return True
            except Exception:
                return False

    def _close_socket(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None

    def try_send(self, data: bytes) -> None:
        """Отправить байты, если соединение есть. Иначе отбросить. Не блокировать надолго."""
        if not data:
            return
        with self._lock:
            if self._sock is None:
                return
            try:
                self._sock.send(data)
            except BlockingIOError:
                # Буфер полон — отбрасываем, сокет не закрываем
                pass
            except (BrokenPipeError, ConnectionResetError, OSError) as e:
                try:
                    from src.log import get_logger
                    get_logger().info("TCP обрыв: %s:%s — %s", self._host, self._port, e)
                except Exception:
                    pass
                self._close_socket()

    def close(self) -> None:
        with self._lock:
            self._close_socket()

    def is_connected(self) -> bool:
        return self._sock is not None

    def run_reconnect_loop(self, stop_event: threading.Event, reconnect: bool = True) -> None:
        """
        В отдельном потоке: при обрыве пытаться переподключиться с backoff (5, 10, 20, макс 60 с).
        """
        delays = [5, 10, 20, 60]
        idx = 0
        while not stop_event.is_set():
            if reconnect and not self.is_connected():
                if self.try_connect():
                    idx = 0
                else:
                    delay = delays[min(idx, len(delays) - 1)]
                    idx += 1
                    stop_event.wait(timeout=delay)
            else:
                stop_event.wait(timeout=1.0)
