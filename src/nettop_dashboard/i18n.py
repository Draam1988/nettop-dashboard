from __future__ import annotations

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "title": "Network Task Manager",
        "total_rx": "Total RX",
        "total_tx": "Total TX",
        "total": "Total",
        "uptime": "Uptime",
        "theme": "Theme",
        "language": "Language",
        "col_idx": "#",
        "col_process": "Process",
        "col_pid": "PID",
        "col_down": "Down",
        "col_up": "Up",
        "col_now": "Now",
        "col_session_rx": "Session RX",
        "col_session_tx": "Session TX",
        "col_session_total": "Session Total",
        "col_trend": "Trend",
        "help": "1/2/3 Theme  l Language  r Reset  p Pause  q Quit  | auto: Session Total",
        "paused": "PAUSED",
    },
    "ru": {
        "title": "Сетевой Диспетчер Задач",
        "total_rx": "Принято",
        "total_tx": "Отправлено",
        "total": "Итого",
        "uptime": "Время",
        "theme": "Тема",
        "language": "Язык",
        "col_idx": "#",
        "col_process": "Процесс",
        "col_pid": "PID",
        "col_down": "Вход",
        "col_up": "Выход",
        "col_now": "Сейчас",
        "col_session_rx": "Сессия Вход",
        "col_session_tx": "Сессия Выход",
        "col_session_total": "Сессия Итого",
        "col_trend": "Тренд",
        "help": "1/2/3 Тема  l Язык  r Сброс  p Пауза  q Выход  | авто: Сессия Итого",
        "paused": "ПАУЗА",
    },
}


def t(language: str, key: str) -> str:
    lang = TRANSLATIONS.get(language, TRANSLATIONS["en"])
    if key in lang:
        return lang[key]
    return TRANSLATIONS["en"].get(key, key)
