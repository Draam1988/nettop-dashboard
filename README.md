# nettop-dashboard

Терминальный сетевой дашборд для macOS: показывает процессы с интернет-активностью, текущую скорость и счётчики трафика за сессию.

## Быстрый старт

1. Создай и активируй виртуальное окружение:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install pytest
```

2. Проверка CLI:

```bash
PYTHONPATH=src python -m nettop_dashboard.main --help
```

3. Запуск дашборда (нужен `sudo` для точных данных):

```bash
sudo -E PYTHONPATH=src python -m nettop_dashboard.main
```

Или через скрипт:

```bash
./scripts/run.sh
```

## Управление в интерфейсе

- `1` / `2` / `3` — смена темы (`retro-green`, `amber`, `mono`)
- `l` — переключение языка (`RU`/`EN`)
- `s` — смена сортировки
- `r` — сброс сессионных счётчиков
- `p` — пауза
- `q` — выход

## Конфиг

Файл конфига сохраняется в:

`~/.nettop-dashboard/config.json`

По умолчанию:

- `theme`: `retro-green`
- `language`: `ru`
- `refresh_interval`: `1.0`
- `rows_limit`: `20`

## Тесты

```bash
source .venv/bin/activate
python -m pytest -v
```
