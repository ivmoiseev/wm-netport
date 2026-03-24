"""
Окно настроек: порты входа/выхода, параметры COM, TCP, флаги. Сохранить / Отмена.
Режим без родителя (трей): только одно окно — повторный вызов поднимает существующее.
"""
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from src.bridge import list_ports
from src.config import load_config, save_config, DEFAULT_CONFIG

_settings_standalone_lock = threading.Lock()
_settings_standalone_root: tk.Tk | None = None

_settings_embedded_lock = threading.Lock()
_settings_embedded_window: tk.Toplevel | None = None


def _create_settings_window(parent=None, on_save=None):
    """Создать окно настроек, заполнить из конфига. on_save() вызывается после успешного сохранения."""
    config = load_config()
    root = tk.Toplevel(parent) if parent else tk.Tk()
    root.title("Настройки wm-netport")
    root.resizable(True, True)

    f_main = ttk.Frame(root, padding=10)
    f_main.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
    root.columnconfigure(0, weight=1)
    root.rowconfigure(0, weight=1)

    # COM-порты: сначала физический к табло, затем виртуальный для ПО
    ttk.Label(f_main, text="Мост COM").grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 2))
    ttk.Label(
        f_main,
        text=(
            "Нужны два разных порта. Первый — реальный порт компьютера, к которому подключено табло "
            "(USB‑адаптер или встроенный COM). Второй — виртуальный порт из пары com0com: "
            "именно его укажите в своей программе там, где раньше выбирали порт табло. "
            "Сам мост после сохранения настроек нужно запустить из меню значка в трее — «Запустить мост»."
        ),
        wraplength=420,
    ).grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=(0, 8))

    ports = list_ports()
    port_names = [p.device for p in ports] if ports else [""]
    var_port_out = tk.StringVar(value=config.get("com_port_out") or "")
    cb_port_out = ttk.Combobox(f_main, textvariable=var_port_out, values=port_names, width=12)
    if port_names and not var_port_out.get() and port_names[0]:
        var_port_out.set(port_names[0])
    ttk.Label(f_main, text="Порт к табло (физический на этом ПК):").grid(row=2, column=0, sticky=tk.W, pady=2)
    cb_port_out.grid(row=2, column=1, sticky=tk.W, pady=2)

    var_port_in = tk.StringVar(value=config.get("com_port_in") or "")
    cb_port_in = ttk.Combobox(f_main, textvariable=var_port_in, values=port_names, width=12)
    if port_names and not var_port_in.get() and port_names[0]:
        var_port_in.set(port_names[0])
    ttk.Label(f_main, text="Порт для вашей программы (виртуальная пара com0com):").grid(
        row=3, column=0, sticky=tk.W, pady=2
    )
    cb_port_in.grid(row=3, column=1, sticky=tk.W, pady=2)

    # COM-параметры
    ttk.Label(f_main, text="Скорость (бод):").grid(row=4, column=0, sticky=tk.W, pady=2)
    var_baud = tk.StringVar(value=str(config.get("baudrate", 9600)))
    cb_baud = ttk.Combobox(f_main, textvariable=var_baud, values=["9600", "19200", "38400", "57600", "115200"], width=10)
    cb_baud.grid(row=4, column=1, sticky=tk.W, pady=2)

    ttk.Label(f_main, text="Данные/чётность/стоп (8N1):").grid(row=5, column=0, sticky=tk.W, pady=2)
    f_com = ttk.Frame(f_main)
    f_com.grid(row=5, column=1, sticky=tk.W, pady=2)
    var_bits = tk.StringVar(value=str(config.get("data_bits", 8)))
    var_parity = tk.StringVar(value=config.get("parity") or "N")
    var_stop = tk.StringVar(value=str(config.get("stop_bits", 1)))
    ttk.Spinbox(f_com, from_=7, to=8, textvariable=var_bits, width=3).pack(side=tk.LEFT, padx=(0, 4))
    ttk.Combobox(f_com, textvariable=var_parity, values=["N", "E", "O"], width=2, state="readonly").pack(side=tk.LEFT, padx=(0, 4))
    ttk.Combobox(f_com, textvariable=var_stop, values=["1", "2"], width=2, state="readonly").pack(side=tk.LEFT)

    # TCP-сервер только пока работает мост (после «Запустить мост» в трее)
    ttk.Label(f_main, text="Копия потока по сети (TCP)").grid(
        row=6, column=0, columnspan=2, sticky=tk.W, pady=(10, 2)
    )
    ttk.Label(
        f_main,
        text=(
            "Пока мост запущен (меню значка в трее), можно дополнительно поднять TCP-сервер на этом ПК — "
            "наблюдатели подключаются к нему с других машин. Если мост остановлен, сетевая копия не идёт."
        ),
        wraplength=420,
    ).grid(row=7, column=0, columnspan=2, sticky=tk.W, pady=(0, 6))

    ttk.Label(f_main, text="Порт для подключений:").grid(row=8, column=0, sticky=tk.W, pady=2)
    var_tcp_port = tk.StringVar(value=str(config.get("tcp_port", 9000)))
    ttk.Entry(f_main, textvariable=var_tcp_port, width=8).grid(row=8, column=1, sticky=tk.W, pady=2)

    var_listen = tk.BooleanVar(value=config.get("tcp_listen_on_start", False))
    ttk.Checkbutton(
        f_main,
        text="Включить TCP-сервер (при работе моста слушать порт и отдавать копию)",
        variable=var_listen,
    ).grid(row=9, column=0, columnspan=2, sticky=tk.W, pady=2)

    def do_save():
        port_in = (var_port_in.get() or "").strip()
        port_out = (var_port_out.get() or "").strip()
        if port_in and port_out and port_in == port_out:
            messagebox.showerror(
                "Ошибка",
                "Порт к табло и порт для программы должны быть разными COM-портами.",
            )
            return
        try:
            baud = int(var_baud.get() or 9600)
        except ValueError:
            baud = 9600
        try:
            tcp_port = int(var_tcp_port.get() or 9000)
        except ValueError:
            tcp_port = 9000
        new_config = {
            **DEFAULT_CONFIG,
            "com_port_in": port_in,
            "com_port_out": port_out,
            "baudrate": baud,
            "data_bits": int(var_bits.get() or 8),
            "parity": var_parity.get() or "N",
            "stop_bits": int(var_stop.get() or 1),
            "tcp_port": tcp_port,
            "tcp_listen_on_start": var_listen.get(),
        }
        save_config(new_config)
        if on_save:
            on_save()
        root.destroy()

    def do_cancel():
        root.destroy()

    f_btn = ttk.Frame(f_main)
    f_btn.grid(row=10, column=0, columnspan=2, pady=10)
    ttk.Button(f_btn, text="Сохранить", command=do_save).pack(side=tk.LEFT, padx=4)
    ttk.Button(f_btn, text="Отмена", command=do_cancel).pack(side=tk.LEFT, padx=4)

    return root


def _bring_standalone_to_front(w: tk.Tk) -> None:
    """Поднять уже открытое окно (безопасно из другого потока — через очередь Tk)."""
    def _lift() -> None:
        try:
            if w.winfo_exists():
                w.lift()
                w.focus_force()
        except tk.TclError:
            pass

    try:
        w.after(0, _lift)
    except tk.TclError:
        pass


def _register_standalone_destroy(root: tk.Tk) -> None:
    global _settings_standalone_root

    def on_destroy(event: tk.Event) -> None:
        global _settings_standalone_root
        if event.widget is root:
            with _settings_standalone_lock:
                if _settings_standalone_root is root:
                    _settings_standalone_root = None

    root.bind("<Destroy>", on_destroy, add=True)


def _register_embedded_destroy(tl: tk.Toplevel) -> None:
    global _settings_embedded_window

    def on_destroy(event: tk.Event) -> None:
        global _settings_embedded_window
        if event.widget is tl:
            with _settings_embedded_lock:
                if _settings_embedded_window is tl:
                    _settings_embedded_window = None

    tl.bind("<Destroy>", on_destroy, add=True)


def show_settings(parent=None, on_save=None):
    """
    Показать окно настроек.
    parent is None — отдельный Tk + mainloop (консоль и т.п.).
    parent — Toplevel + wait_window; вызывать только из потока, где крутится mainloop родителя.
    """
    global _settings_standalone_root, _settings_embedded_window

    if parent is None:
        with _settings_standalone_lock:
            existing = _settings_standalone_root
            if existing is not None:
                try:
                    if existing.winfo_exists():
                        _bring_standalone_to_front(existing)
                        return
                except tk.TclError:
                    pass
                _settings_standalone_root = None
            root = _create_settings_window(parent, on_save)
            _settings_standalone_root = root
            _register_standalone_destroy(root)
        root.update_idletasks()
        root.lift()
        root.focus_force()
        root.mainloop()
        return

    # Уже открыто — только поднять; до deiconify/try/finally, иначе лишний withdraw и дубли окон.
    with _settings_embedded_lock:
        _already = _settings_embedded_window
    if _already is not None:
        try:
            if _already.winfo_exists():
                _already.lift()
                _already.focus_force()
                return
        except tk.TclError:
            pass
        with _settings_embedded_lock:
            if _settings_embedded_window is _already:
                _settings_embedded_window = None

    # Скрытый master в wm_state "withdrawn" на Windows ломает дочерний Toplevel (мигает и пропадает).
    try:
        _pstate = str(parent.wm_state())
    except tk.TclError:
        _pstate = ""
    _restore_withdraw = _pstate == "withdrawn"
    if _restore_withdraw:
        parent.deiconify()
        parent.update_idletasks()

    try:
        with _settings_embedded_lock:
            existing = _settings_embedded_window
            if existing is not None:
                try:
                    if existing.winfo_exists():
                        existing.lift()
                        existing.focus_force()
                        return
                except tk.TclError:
                    pass
                _settings_embedded_window = None
            root = _create_settings_window(parent, on_save)
            _settings_embedded_window = root
            _register_embedded_destroy(root)

        root.update_idletasks()
        root.lift()
        root.focus_force()
        root.transient(parent)
        root.grab_set()
        try:
            parent.wait_window(root)
        finally:
            try:
                root.grab_release()
            except tk.TclError:
                pass
    finally:
        if _restore_withdraw:
            try:
                parent.withdraw()
            except tk.TclError:
                pass
