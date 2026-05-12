from __future__ import annotations

import curses
from dataclasses import dataclass

from nettop_dashboard.aggregator import ProcessRow
from nettop_dashboard.formatting import format_bytes_per_sec, format_bytes_total, sparkline
from nettop_dashboard.i18n import t

THEMES = ("retro-green", "amber", "mono")
SORT_KEYS = ("now", "down", "up", "session_total")


@dataclass(slots=True)
class SummaryView:
    total_rx: float
    total_tx: float
    total: float
    uptime: float
    theme: str
    language: str
    paused: bool
    sort_by: str


def build_header_text(total_rx: float, total_tx: float, uptime: float, theme: str, language: str) -> str:
    total = total_rx + total_tx
    return (
        f"{t(language, 'title')} | "
        f"{t(language, 'total_rx')}: {format_bytes_total(total_rx)} | "
        f"{t(language, 'total_tx')}: {format_bytes_total(total_tx)} | "
        f"{t(language, 'total')}: {format_bytes_total(total)} | "
        f"{t(language, 'uptime')}: {int(uptime)}s | "
        f"{t(language, 'theme')}: {theme} | "
        f"{t(language, 'language')}: {language.upper()}"
    )


def build_table_header(language: str) -> str:
    labels = [
        t(language, "col_idx"),
        t(language, "col_process"),
        t(language, "col_pid"),
        t(language, "col_down"),
        t(language, "col_up"),
        t(language, "col_now"),
        t(language, "col_session_rx"),
        t(language, "col_session_tx"),
        t(language, "col_session_total"),
        t(language, "col_trend"),
    ]
    return f"{labels[0]:>2} {labels[1]:<16} {labels[2]:>6} {labels[3]:>10} {labels[4]:>10} {labels[5]:>10} {labels[6]:>11} {labels[7]:>11} {labels[8]:>13} {labels[9]}"


def build_row_text(index: int, row: ProcessRow) -> str:
    return (
        f"{index:>2} "
        f"{row.process[:16]:<16} "
        f"{row.pid:>6} "
        f"{format_bytes_per_sec(row.down_bps):>10} "
        f"{format_bytes_per_sec(row.up_bps):>10} "
        f"{format_bytes_per_sec(row.now_bps):>10} "
        f"{format_bytes_total(row.session_rx):>11} "
        f"{format_bytes_total(row.session_tx):>11} "
        f"{format_bytes_total(row.session_total):>13} "
        f"{sparkline(row.trend, width=10)}"
    )


def build_footer_text(language: str, paused: bool, sort_by: str) -> str:
    pause_mark = f" [{t(language, 'paused')}]" if paused else ""
    return f"{t(language, 'help')} | sort={sort_by}{pause_mark}"


def init_colors(theme: str) -> int:
    if not curses.has_colors():
        return 0

    curses.start_color()
    if theme == "retro-green":
        curses.init_pair(1, curses.COLOR_GREEN, curses.COLOR_BLACK)
    elif theme == "amber":
        curses.init_pair(1, curses.COLOR_YELLOW, curses.COLOR_BLACK)
    else:
        curses.init_pair(1, curses.COLOR_WHITE, curses.COLOR_BLACK)
    return curses.color_pair(1)


def _safe_addnstr(stdscr: curses.window, y: int, x: int, text: str, width: int, color: int) -> None:
    try:
        stdscr.addnstr(y, x, text, max(1, width), color)
    except curses.error:
        # Terminal can be too small or resized mid-draw.
        return


def render_screen(stdscr: curses.window, summary: SummaryView, rows: list[ProcessRow], rows_limit: int) -> None:
    stdscr.erase()
    color = init_colors(summary.theme)
    height, width = stdscr.getmaxyx()
    if height <= 0 or width <= 0:
        return

    max_width = max(1, width - 1)

    header = build_header_text(
        total_rx=summary.total_rx,
        total_tx=summary.total_tx,
        uptime=summary.uptime,
        theme=summary.theme,
        language=summary.language,
    )
    _safe_addnstr(stdscr, 0, 0, header, max_width, color)

    if height > 1:
        _safe_addnstr(stdscr, 1, 0, build_table_header(summary.language), max_width, color)

    limit = max(0, rows_limit)
    for idx, row in enumerate(rows[:limit], start=1):
        y = 1 + idx
        if y >= height - 1:
            break
        _safe_addnstr(stdscr, y, 0, build_row_text(idx, row), max_width, color)

    footer = build_footer_text(summary.language, paused=summary.paused, sort_by=summary.sort_by)
    _safe_addnstr(stdscr, height - 1, 0, footer, max_width, color)
    stdscr.refresh()
