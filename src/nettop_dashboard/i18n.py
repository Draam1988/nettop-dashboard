from __future__ import annotations

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "title": "Network Task Manager",
        "total_rx": "Total RX",
        "total_tx": "Total TX",
        "total": "Total",
        "proc_sum": "Process Sum",
        "vpn_tunnel": "VPN Tunnel",
        "uptime": "Uptime",
        "theme": "Theme",
        "language": "Language",
        "col_idx": "#",
        "col_process": "Process",
        "col_pid": "PID",
        "col_down": "Down",
        "col_up": "Up",
        "col_now": "Total",
        "col_session_rx": "Sess In",
        "col_session_tx": "Sess Out",
        "col_session_total": "Sess Total",
        "help": "1/2/3 Theme  l Language  r Reset  p Pause  q Quit",
        "paused": "PAUSED",
    },
    "ru": {
        "title": "Сетевой Диспетчер Задач",
        "total_rx": "Принято",
        "total_tx": "Отправлено",
        "total": "Итого",
        "proc_sum": "Сумма процессов",
        "vpn_tunnel": "VPN Tunnel",
        "uptime": "Время",
        "theme": "Тема",
        "language": "Язык",
        "col_idx": "#",
        "col_process": "Процесс",
        "col_pid": "PID",
        "col_down": "Вход",
        "col_up": "Выход",
        "col_now": "Всего",
        "col_session_rx": "Сесс.Вход",
        "col_session_tx": "Сесс.Выход",
        "col_session_total": "Сесс.Итого",
        "help": "1/2/3 Тема  l Язык  r Сброс  p Пауза  q Выход",
        "paused": "ПАУЗА",
    },
}


def t(language: str, key: str) -> str:
    lang = TRANSLATIONS.get(language, TRANSLATIONS["en"])
    if key in lang:
        return lang[key]
    return TRANSLATIONS["en"].get(key, key)
