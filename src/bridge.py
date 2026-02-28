"""
Мост COM ↔ COM и отправка копии по TCP.
Этап 1–6: чтение порта, мост, TCP, обработка ошибок (порт занят, COM отключён).
"""
import threading
import time

import serial
import serial.tools.list_ports


class PortOpenError(Exception):
    """Ошибка открытия COM-порта (порт занят или недоступен)."""
    def __init__(self, port: str, message: str):
        self.port = port
        super().__init__(message)

# Соответствие parity из конфига и pyserial
PARITY_MAP = {
    "N": serial.PARITY_NONE,
    "E": serial.PARITY_EVEN,
    "O": serial.PARITY_ODD,
}

STOPBITS_MAP = {1: serial.STOPBITS_ONE, 2: serial.STOPBITS_TWO}


def open_serial_port(
    port: str,
    baudrate: int = 9600,
    data_bits: int = 8,
    parity: str = "N",
    stop_bits: int = 1,
    timeout: float = 0.1,
) -> serial.Serial:
    """Открыть COM-порт с заданными параметрами. Возвращает объект Serial."""
    return serial.Serial(
        port=port,
        baudrate=baudrate,
        bytesize=data_bits,
        parity=PARITY_MAP.get(parity, serial.PARITY_NONE),
        stopbits=STOPBITS_MAP.get(stop_bits, serial.STOPBITS_ONE),
        timeout=timeout,
    )


def read_available_and_callback(port: serial.Serial, callback) -> None:
    """
    Прочитать все доступные байты из порта (in_waiting) и передать в callback.
    Не опирается на паузы — только на объём данных в буфере.
    """
    n = port.in_waiting
    if n <= 0:
        return
    data = port.read(n)
    if data:
        callback(data)


def run_read_loop(port: serial.Serial, on_data=None):
    """
    Цикл чтения из порта до Ctrl+C.
    on_data(bytes) — вызывается при получении данных; по умолчанию — вывод в консоль (hex).
    """
    if on_data is None:
        on_data = lambda data: print(data.hex() if data else None)
    try:
        while True:
            read_available_and_callback(port, on_data)
            if port.in_waiting == 0:
                time.sleep(0.05)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            port.close()
        except Exception:
            pass


def list_ports():
    """Список доступных COM-портов (для выбора в консоли/UI)."""
    return list(serial.tools.list_ports.comports())


def _forward_loop(
    port_from: serial.Serial,
    port_to: serial.Serial,
    stop_event: threading.Event,
    tcp_sender=None,
    result_holder: list | None = None,
    _log_fn=None,
) -> None:
    """Один поток: читать из port_from, писать в port_to и (копию) в TCP. При ошибке COM — stop_event, result_holder, лог."""
    def on_chunk(data: bytes) -> None:
        port_to.write(data)
        if tcp_sender:
            tcp_sender.try_send(data)

    try:
        while not stop_event.is_set():
            read_available_and_callback(port_from, on_chunk)
            if port_from.in_waiting == 0:
                stop_event.wait(timeout=0.05)
    except Exception as e:
        if _log_fn:
            _log_fn("COM отключён или ошибка: %s", str(e))
        if result_holder is not None:
            result_holder.clear()
            result_holder.append("com_error")
        stop_event.set()


def run_bridge(
    port_in_name: str,
    port_out_name: str,
    baudrate: int = 9600,
    data_bits: int = 8,
    parity: str = "N",
    stop_bits: int = 1,
    tcp_host: str | None = None,
    tcp_port: int = 9000,
    tcp_connect_on_start: bool = False,
    tcp_reconnect_on_disconnect: bool = True,
    stop_event: threading.Event | None = None,
    result_holder: list | None = None,
    on_com_error=None,
) -> None:
    """
    Двунаправленный мост: порт входа ↔ порт выхода (два потока).
    При заданных tcp_host и tcp_connect_on_start — копия потока уходит в TCP; при отключении данные отбрасываются.
    Работает до установки stop_event или Ctrl+C; затем закрывает порты и TCP.
    """
    from src.network import TcpSender

    if stop_event is None:
        stop_event = threading.Event()
    if result_holder is None:
        result_holder = []
    port_in = None
    port_out = None
    tcp_sender = None
    reconnect_thread = None

    def _log(msg: str, *args) -> None:
        try:
            from src.log import get_logger
            get_logger().info(msg, *args)
        except Exception:
            pass

    if (tcp_host or "").strip() and tcp_connect_on_start:
        tcp_sender = TcpSender((tcp_host or "").strip(), tcp_port)
        if tcp_sender.try_connect():
            _log("TCP подключён: %s:%s", (tcp_host or "").strip(), tcp_port)
        else:
            _log("TCP недоступен: %s:%s", (tcp_host or "").strip(), tcp_port)
        if tcp_reconnect_on_disconnect:
            reconnect_thread = threading.Thread(
                target=tcp_sender.run_reconnect_loop,
                args=(stop_event, True),
                daemon=True,
            )
            reconnect_thread.start()

    try:
        try:
            port_in = open_serial_port(port_in_name, baudrate=baudrate, data_bits=data_bits, parity=parity, stop_bits=stop_bits)
        except (serial.SerialException, OSError) as e:
            _log("Порт %s занят или недоступен: %s", port_in_name, e)
            raise PortOpenError(port_in_name, str(e)) from e
        try:
            port_out = open_serial_port(port_out_name, baudrate=baudrate, data_bits=data_bits, parity=parity, stop_bits=stop_bits)
        except (serial.SerialException, OSError) as e:
            if port_in:
                try:
                    port_in.close()
                except Exception:
                    pass
            _log("Порт %s занят или недоступен: %s", port_out_name, e)
            raise PortOpenError(port_out_name, str(e)) from e

        _log("Порты открыты: %s ↔ %s", port_in_name, port_out_name)
        t1 = threading.Thread(
            target=_forward_loop,
            args=(port_in, port_out, stop_event, tcp_sender),
            kwargs={"result_holder": result_holder, "_log_fn": _log},
            daemon=True,
        )
        t2 = threading.Thread(
            target=_forward_loop,
            args=(port_out, port_in, stop_event, tcp_sender),
            kwargs={"result_holder": result_holder, "_log_fn": _log},
            daemon=True,
        )
        t1.start()
        t2.start()
        try:
            while not stop_event.is_set():
                stop_event.wait(timeout=0.25)
        except KeyboardInterrupt:
            stop_event.set()
        stop_event.set()
        t1.join(timeout=1.0)
        t2.join(timeout=1.0)
        if result_holder and result_holder[0] == "com_error" and on_com_error:
            on_com_error("COM отключён. Переподключите кабель и запустите мост снова.")
    finally:
        _log("Закрытие портов и TCP")
        for p in (port_in, port_out):
            if p is not None:
                try:
                    p.close()
                except Exception:
                    pass
        if tcp_sender is not None:
            tcp_sender.close()
