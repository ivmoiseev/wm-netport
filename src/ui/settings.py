"""
Окно настроек: порты входа/выхода, параметры COM, TCP, флаги. Сохранить / Отмена.
"""
import tkinter as tk
from tkinter import ttk, messagebox

from src.bridge import list_ports
from src.config import load_config, save_config, DEFAULT_CONFIG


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

    # COM-порты
    ttk.Label(f_main, text="Порт входа (виртуальная пара):").grid(row=0, column=0, sticky=tk.W, pady=2)
    ports = list_ports()
    port_names = [p.device for p in ports] if ports else [""]
    var_port_in = tk.StringVar(value=config.get("com_port_in") or "")
    cb_port_in = ttk.Combobox(f_main, textvariable=var_port_in, values=port_names, width=12)
    if port_names and not var_port_in.get() and port_names[0]:
        var_port_in.set(port_names[0])
    cb_port_in.grid(row=0, column=1, sticky=tk.W, pady=2)

    ttk.Label(f_main, text="Порт выхода (табло):").grid(row=1, column=0, sticky=tk.W, pady=2)
    var_port_out = tk.StringVar(value=config.get("com_port_out") or "")
    cb_port_out = ttk.Combobox(f_main, textvariable=var_port_out, values=port_names, width=12)
    if port_names and not var_port_out.get() and port_names[0]:
        var_port_out.set(port_names[0])
    cb_port_out.grid(row=1, column=1, sticky=tk.W, pady=2)

    # COM-параметры
    ttk.Label(f_main, text="Скорость (бод):").grid(row=2, column=0, sticky=tk.W, pady=2)
    var_baud = tk.StringVar(value=str(config.get("baudrate", 9600)))
    cb_baud = ttk.Combobox(f_main, textvariable=var_baud, values=["9600", "19200", "38400", "57600", "115200"], width=10)
    cb_baud.grid(row=2, column=1, sticky=tk.W, pady=2)

    ttk.Label(f_main, text="Данные/чётность/стоп (8N1):").grid(row=3, column=0, sticky=tk.W, pady=2)
    f_com = ttk.Frame(f_main)
    f_com.grid(row=3, column=1, sticky=tk.W, pady=2)
    var_bits = tk.StringVar(value=str(config.get("data_bits", 8)))
    var_parity = tk.StringVar(value=config.get("parity") or "N")
    var_stop = tk.StringVar(value=str(config.get("stop_bits", 1)))
    ttk.Spinbox(f_com, from_=7, to=8, textvariable=var_bits, width=3).pack(side=tk.LEFT, padx=(0, 4))
    ttk.Combobox(f_com, textvariable=var_parity, values=["N", "E", "O"], width=2, state="readonly").pack(side=tk.LEFT, padx=(0, 4))
    ttk.Combobox(f_com, textvariable=var_stop, values=["1", "2"], width=2, state="readonly").pack(side=tk.LEFT)

    # TCP
    ttk.Label(f_main, text="TCP сервер (IP или host):").grid(row=4, column=0, sticky=tk.W, pady=2)
    var_tcp_host = tk.StringVar(value=config.get("tcp_host") or "")
    ttk.Entry(f_main, textvariable=var_tcp_host, width=20).grid(row=4, column=1, sticky=tk.W, pady=2)

    ttk.Label(f_main, text="Порт TCP:").grid(row=5, column=0, sticky=tk.W, pady=2)
    var_tcp_port = tk.StringVar(value=str(config.get("tcp_port", 9000)))
    ttk.Entry(f_main, textvariable=var_tcp_port, width=8).grid(row=5, column=1, sticky=tk.W, pady=2)

    var_connect_start = tk.BooleanVar(value=config.get("tcp_connect_on_start", False))
    ttk.Checkbutton(f_main, text="Подключаться к серверу при старте", variable=var_connect_start).grid(row=6, column=0, columnspan=2, sticky=tk.W, pady=2)
    var_reconnect = tk.BooleanVar(value=config.get("tcp_reconnect_on_disconnect", True))
    ttk.Checkbutton(f_main, text="Переподключаться при обрыве", variable=var_reconnect).grid(row=7, column=0, columnspan=2, sticky=tk.W, pady=2)

    def do_save():
        port_in = (var_port_in.get() or "").strip()
        port_out = (var_port_out.get() or "").strip()
        if port_in and port_out and port_in == port_out:
            messagebox.showerror("Ошибка", "Порты входа и выхода должны различаться.")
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
            "tcp_host": (var_tcp_host.get() or "").strip(),
            "tcp_port": tcp_port,
            "tcp_connect_on_start": var_connect_start.get(),
            "tcp_reconnect_on_disconnect": var_reconnect.get(),
        }
        save_config(new_config)
        if on_save:
            on_save()
        root.destroy()

    def do_cancel():
        root.destroy()

    f_btn = ttk.Frame(f_main)
    f_btn.grid(row=8, column=0, columnspan=2, pady=10)
    ttk.Button(f_btn, text="Сохранить", command=do_save).pack(side=tk.LEFT, padx=4)
    ttk.Button(f_btn, text="Отмена", command=do_cancel).pack(side=tk.LEFT, padx=4)

    return root


def show_settings(parent=None, on_save=None):
    """Показать окно настроек (модально или как Toplevel)."""
    _create_settings_window(parent, on_save)
