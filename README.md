# wm-netport

Утилита в системном трее: мост COM ↔ COM (виртуальная пара com0com + реальный порт табло) с дублированием потока по TCP.

- **Python 3.10+**
- Документация: [docs/](docs/)
- Запуск: `python src/main.py` — режим трея (иконка в трее); `python src/main.py --console` — консольный выбор портов и мост. Тесты: `pytest` (из корня, после `pip install -r requirements.txt`).
