from __future__ import annotations

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "title": "Network Task Manager",
        "total_rx": "Received",
        "total_tx": "Sent",
        "active_procs": "Active",
        "uptime": "Uptime",
        "col_idx": "#",
        "col_process": "Process",
        "col_dns": "DNS",
        "col_pid": "PID",
        "col_incoming": "Incoming",
        "col_outgoing": "Outgoing",
        "col_total": "Total",
        "vpn_absent": "VPN: not detected",
        "vpn_detected": "VPN detected, starting analysis",
        "vpn_active": "VPN",
        "vpn_disconnected": "VPN disconnected",
        "vpn_coverage": "Coverage",
        "vpn_leak": "Leak",
        "vpn_session": "VPN session",
        "help": "1/2/3 Theme  4/5/6 Alert  l Lang  r Reset  p Pause  h Sys  e Export  q Quit",
        "paused": "PAUSED",
        "sys_hidden": "sys:hidden",
        "sys_shown": "sys:shown",
        "exported": "Exported",
    },
    "ru": {
        "title": "Сетевой Диспетчер Задач",
        "total_rx": "Принято",
        "total_tx": "Отправлено",
        "active_procs": "Активных",
        "uptime": "Сессия",
        "col_idx": "#",
        "col_process": "Процесс",
        "col_dns": "DNS",
        "col_pid": "PID",
        "col_incoming": "Входящий",
        "col_outgoing": "Исходящий",
        "col_total": "Всего",
        "vpn_absent": "VPN: не обнаружен",
        "vpn_detected": "VPN обнаружен, начинаем анализ",
        "vpn_active": "VPN",
        "vpn_disconnected": "VPN отключён",
        "vpn_coverage": "Покрытие",
        "vpn_leak": "Утечка",
        "vpn_session": "VPN-сессия",
        "help": "1/2/3 Тема  4/5/6 Алерт  l Язык  r Сброс  p Пауза  h Сис  e Экспорт  q Выход",
        "paused": "ПАУЗА",
        "sys_hidden": "сис:скрыты",
        "sys_shown": "сис:видны",
        "exported": "Экспорт",
    },
}


def t(language: str, key: str) -> str:
    lang = TRANSLATIONS.get(language, TRANSLATIONS["en"])
    if key in lang:
        return lang[key]
    return TRANSLATIONS["en"].get(key, key)
