from __future__ import annotations

import curses
from dataclasses import dataclass

from nettop_dashboard.aggregator import ProcessRow
from nettop_dashboard.formatting import format_bytes_per_sec, format_bytes_total
from nettop_dashboard.i18n import t

THEMES = ("retro-green", "amber", "mono")
COLUMN_LAYOUT = (
    ("col_idx", 3, ">"),
    ("col_process", 18, "<"),
    ("col_pid", 7, ">"),
    ("col_down", 11, ">"),
    ("col_up", 11, ">"),
    ("col_now", 11, ">"),
    ("col_session_rx", 14, ">"),
    ("col_session_tx", 14, ">"),
    ("col_session_total", 14, ">"),
)


@dataclass(slots=True)
class SummaryView:
    total_rx: float
    total_tx: float
    total: float
    proc_sum_total: float
    vpn_tunnel_total: float
    uptime: float
    theme: str
    language: str
    paused: bool


def build_header_text(
    total_rx: float,
    total_tx: float,
    uptime: float,
    theme: str,
    language: str,
    proc_sum_total: float | None = None,
    vpn_tunnel_total: float | None = None,
) -> str:
    total = total_rx + total_tx
    proc_sum = total if proc_sum_total is None else proc_sum_total
    vpn_sum = 0.0 if vpn_tunnel_total is None else vpn_tunnel_total
    return (
        f"{t(language, 'title')} | "
        f"{t(language, 'total_rx')}: {format_bytes_total(total_rx)} | "
        f"{t(language, 'total_tx')}: {format_bytes_total(total_tx)} | "
        f"{t(language, 'total')}: {format_bytes_total(total)} | "
        f"{t(language, 'proc_sum')}: {format_bytes_total(proc_sum)} | "
        f"{t(language, 'vpn_tunnel')}: {format_bytes_total(vpn_sum)} | "
        f"{t(language, 'uptime')}: {int(uptime)}s"
    )


def build_table_header(language: str) -> str:
    cells = [t(language, key) for key, _width, _align in COLUMN_LAYOUT]
    return _build_table_row(cells, align_override="^")


def build_row_text(index: int, row: ProcessRow) -> str:
    cells = [
        str(index),
        row.process,
        str(row.pid),
        format_bytes_per_sec(row.down_bps),
        format_bytes_per_sec(row.up_bps),
        format_bytes_per_sec(row.now_bps),
        format_bytes_total(row.session_rx),
        format_bytes_total(row.session_tx),
        format_bytes_total(row.session_total),
    ]
    return _build_table_row(cells)


def build_table_border() -> str:
    return "+" + "+".join("-" * width for _key, width, _align in COLUMN_LAYOUT) + "+"


def table_total_width() -> int:
    # Row format: "|" + each-cell + separators + "|" -> sum(widths) + columns + 1
    column_count = len(COLUMN_LAYOUT)
    return sum(width for _key, width, _align in COLUMN_LAYOUT) + column_count + 1


def build_footer_text(language: str, paused: bool) -> str:
    pause_mark = f" [{t(language, 'paused')}]" if paused else ""
    return f"{t(language, 'help')}{pause_mark}"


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


def _fit_cell(text: str, width: int, align: str) -> str:
    raw = text if len(text) <= width else (text[: width - 1] + "…") if width > 1 else text[:1]
    if align == ">":
        return f"{raw:>{width}}"
    if align == "^":
        return f"{raw:^{width}}"
    return f"{raw:<{width}}"


def _build_table_row(cells: list[str], align_override: str | None = None) -> str:
    rendered: list[str] = []
    for idx, (_key, width, align) in enumerate(COLUMN_LAYOUT):
        cell = cells[idx] if idx < len(cells) else ""
        use_align = align_override if align_override is not None else align
        rendered.append(_fit_cell(cell, width, use_align))
    return "|" + "|".join(rendered) + "|"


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
        proc_sum_total=summary.proc_sum_total,
        vpn_tunnel_total=summary.vpn_tunnel_total,
    )
    _safe_addnstr(stdscr, 0, 0, header, max_width, color)

    table_top = 3
    if height > table_top:
        _safe_addnstr(stdscr, table_top, 0, build_table_border(), max_width, color)
    if height > table_top + 1:
        _safe_addnstr(stdscr, table_top + 1, 0, build_table_header(summary.language), max_width, color)
    if height > table_top + 2:
        _safe_addnstr(stdscr, table_top + 2, 0, build_table_border(), max_width, color)

    limit = len(rows) if rows_limit <= 0 else rows_limit
    last_row_y = table_top + 2
    for idx, row in enumerate(rows[:limit], start=1):
        y = table_top + 2 + idx
        if y >= height - 1:
            break
        _safe_addnstr(stdscr, y, 0, build_row_text(idx, row), max_width, color)
        last_row_y = y

    border_y = last_row_y + 1
    if border_y < height - 1:
        _safe_addnstr(stdscr, border_y, 0, build_table_border(), max_width, color)

    footer = build_footer_text(summary.language, paused=summary.paused)
    _safe_addnstr(stdscr, height - 1, 0, footer, max_width, color)
    stdscr.refresh()
