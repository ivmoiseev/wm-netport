"""
TCP-сервер для дублирования потока: клиенты подключаются к ПК с табло, получают копию байт.
Неблокирующая отправка; при обрыве клиент отключается; без буфера, если никто не подключён.
"""
import socket
import threading


class TcpMirrorServer:
    """
    Слушает порт, принимает соединения, рассылает каждый chunk всем клиентам.
    """

    def __init__(self, port: int, bind_host: str = "0.0.0.0"):
        self._port = port
        self._bind_host = bind_host
        self._listen_sock: socket.socket | None = None
        self._clients: list[socket.socket] = []
        self._lock = threading.Lock()
        self._accept_thread: threading.Thread | None = None

    def start(self, stop_event: threading.Event) -> bool:
        """
        Занять порт и запустить поток accept. False — порт занят или ошибка bind.
        """
        with self._lock:
            self._close_listen_unlocked()
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind((self._bind_host, self._port))
                s.listen(8)
                s.settimeout(0.5)
                self._listen_sock = s
            except OSError:
                try:
                    from src.log import get_logger

                    get_logger().warning(
                        "TCP: не удалось слушать порт %s (занят или нет прав)",
                        self._port,
                    )
                except Exception:
                    pass
                return False

        def accept_loop() -> None:
            while not stop_event.is_set() and self._listen_sock is not None:
                try:
                    conn, addr = self._listen_sock.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                try:
                    conn.setblocking(False)
                    with self._lock:
                        if self._listen_sock is None:
                            conn.close()
                            continue
                        self._clients.append(conn)
                    try:
                        from src.log import get_logger

                        get_logger().info("TCP: подключился клиент %s:%s", addr[0], addr[1])
                    except Exception:
                        pass
                except Exception:
                    try:
                        conn.close()
                    except Exception:
                        pass

        self._accept_thread = threading.Thread(target=accept_loop, daemon=True)
        self._accept_thread.start()
        return True

    def _close_listen_unlocked(self) -> None:
        if self._listen_sock is not None:
            try:
                self._listen_sock.close()
            except Exception:
                pass
            self._listen_sock = None

    def try_send(self, data: bytes) -> None:
        """Разослать байты всем клиентам; при ошибке клиент снимается. Не блокировать надолго."""
        if not data:
            return
        with self._lock:
            clients = list(self._clients)
        dead: list[socket.socket] = []
        for c in clients:
            try:
                c.send(data)
            except BlockingIOError:
                pass
            except (BrokenPipeError, ConnectionResetError, OSError) as e:
                dead.append(c)
                try:
                    from src.log import get_logger

                    get_logger().info("TCP: клиент отключён — %s", e)
                except Exception:
                    pass
        if not dead:
            return
        with self._lock:
            for c in dead:
                if c in self._clients:
                    self._clients.remove(c)
                try:
                    c.close()
                except Exception:
                    pass

    def close(self) -> None:
        with self._lock:
            self._close_listen_unlocked()
            clients = self._clients
            self._clients = []
            t = self._accept_thread
            self._accept_thread = None
        for c in clients:
            try:
                c.close()
            except Exception:
                pass
        if t is not None and t.is_alive():
            t.join(timeout=2.0)
