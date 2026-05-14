from __future__ import annotations

import curses
from collections.abc import Callable
from dataclasses import dataclass, field

from nettop_dashboard.aggregator import ProcessRow
from nettop_dashboard.formatting import format_bytes_per_sec, format_bytes_total
from nettop_dashboard.i18n import t
from nettop_dashboard.vpn_monitor import VpnMonitor, VpnState

THEMES = ("retro-green", "amber", "mono")

# (key, min_width, align, priority)
# priority 1=always, 2=terminal>=120cols, 3=terminal>=160cols
_ALL_COLUMNS = (
    ("col_idx",       3,  ">", 1),
    ("col_process",  18,  "<", 1),
    ("col_dns",      24,  "<", 3),
    ("col_pid",       7,  ">", 2),
    ("col_incoming", 22,  ">", 1),
    ("col_outgoing", 22,  ">", 1),
    ("col_total",     9,  ">", 1),
)


def get_active_columns(terminal_width: int) -> tuple:
    if terminal_width >= 115:
        max_priority = 3
    elif terminal_width >= 90:
        max_priority = 2
    else:
        max_priority = 1
    return tuple(col for col in _ALL_COLUMNS if col[3] <= max_priority)


def table_total_width(terminal_width: int = 200) -> int:
    cols = get_active_columns(terminal_width)
    column_count = len(cols)
    return sum(col[1] for col in cols) + column_count + 1


@dataclass(slots=True)
class SummaryView:
    total_rx: float
    total_tx: float
    active_count: int
    uptime: float
    theme: str
    language: str
    paused: bool
    vpn: VpnMonitor
    now: float
    show_system_procs: bool
    alert_mode: int = 6  # 4=off, 5=active, 6=threshold
    status_message: str = ""
    status_until: float = 0.0


def _format_incoming_cell(session_rx: float, down_bps: float) -> str:
    return f"{format_bytes_total(session_rx)}  {format_bytes_per_sec(down_bps)}"


def _format_outgoing_cell(session_tx: float, up_bps: float) -> str:
    return f"{format_bytes_total(session_tx)}  {format_bytes_per_sec(up_bps)}"


def _fit_cell(text: str, width: int, align: str) -> str:
    raw = text if len(text) <= width else (text[: width - 1] + "…") if width > 1 else text[:1]
    if align == ">":
        return f"{raw:>{width}}"
    if align == "^":
        return f"{raw:^{width}}"
    return f"{raw:<{width}}"


def _build_table_row_from_cols(cells: list[str], cols: tuple, align_override: str | None = None) -> str:
    rendered: list[str] = []
    for idx, (key, width, align, priority) in enumerate(cols):
        cell = cells[idx] if idx < len(cells) else ""
        use_align = align_override if align_override is not None else align
        rendered.append(_fit_cell(cell, width, use_align))
    return "|" + "|".join(rendered) + "|"


def build_row_text(index: int, row: ProcessRow, dns: str = "…", terminal_width: int = 200) -> str:
    cols = get_active_columns(terminal_width)
    cells: list[str] = []
    for key, width, align, priority in cols:
        if key == "col_idx":
            cells.append(str(index))
        elif key == "col_process":
            cells.append(row.process)
        elif key == "col_dns":
            cells.append(dns)
        elif key == "col_pid":
            cells.append(str(row.pid))
        elif key == "col_incoming":
            cells.append(_format_incoming_cell(row.session_rx, row.down_bps))
        elif key == "col_outgoing":
            cells.append(_format_outgoing_cell(row.session_tx, row.up_bps))
        elif key == "col_total":
            cells.append(format_bytes_total(row.session_total))
        else:
            cells.append("")
    return _build_table_row_from_cols(cells, cols)


def build_table_header(language: str, terminal_width: int = 200) -> str:
    cols = get_active_columns(terminal_width)
    cells = [t(language, key) for key, width, align, priority in cols]
    return _build_table_row_from_cols(cells, cols, align_override="^")


def build_table_border(terminal_width: int = 200) -> str:
    cols = get_active_columns(terminal_width)
    return "+" + "+".join("-" * width for key, width, align, priority in cols) + "+"


def build_header_line1(summary: SummaryView) -> str:
    lang = summary.language
    title = t(lang, "title")
    rx_label = t(lang, "total_rx")
    tx_label = t(lang, "total_tx")
    return (
        f"{title}  |  {rx_label}: {format_bytes_total(summary.total_rx)}"
        f"  |  {tx_label}: {format_bytes_total(summary.total_tx)}"
    )


def build_header_line2(summary: SummaryView) -> str:
    lang = summary.language
    active_label = t(lang, "active_procs")
    uptime_label = t(lang, "uptime")
    sys_label = t(lang, "sys_hidden") if not summary.show_system_procs else t(lang, "sys_shown")
    alert_label = t(lang, "alert_label")
    alert_mode_names = {
        4: t(lang, "alert_off"),
        5: t(lang, "alert_active"),
        6: t(lang, "alert_threshold"),
    }
    alert_value = alert_mode_names.get(summary.alert_mode, str(summary.alert_mode))
    return (
        f"{active_label}: {summary.active_count}"
        f"  |  {uptime_label}: {int(summary.uptime)}s"
        f"  |  {sys_label}"
        f"  |  {alert_label}: {alert_value}"
    )


def build_header_line3(summary: SummaryView) -> str:
    lang = summary.language
    vpn = summary.vpn
    now = summary.now
    state = vpn.state

    if state == VpnState.ABSENT:
        return t(lang, "vpn_absent")

    if state == VpnState.DETECTED:
        # Blink: show text on even ticks, empty on odd
        if int(now * 2) % 2 == 0:
            return t(lang, "vpn_detected")
        return ""

    if state == VpnState.ACTIVE:
        coverage_pct = vpn.coverage * 100.0
        leak_str = format_bytes_total(vpn.leak_bytes)
        session_uptime = vpn.session_uptime(now)
        vpn_label = t(lang, "vpn_active")
        coverage_label = t(lang, "vpn_coverage")
        leak_label = t(lang, "vpn_leak")
        session_label = t(lang, "vpn_session")
        return (
            f"{vpn_label} ●  |  {coverage_label}: {coverage_pct:.1f}%"
            f"  |  {leak_label}: {leak_str}"
            f"  |  {session_label}: {int(session_uptime)}s"
        )

    if state == VpnState.DISCONNECTED:
        if int(now * 2) % 2 == 0:
            return t(lang, "vpn_disconnected")
        return ""

    return ""


def build_footer_text(summary: SummaryView) -> str:
    lang = summary.language
    help_str = t(lang, "help")
    pause_mark = f" [{t(lang, 'paused')}]" if summary.paused else ""
    status_part = ""
    if summary.now < summary.status_until and summary.status_message:
        status_part = f"  >>  {summary.status_message}"
    return f"{help_str}{pause_mark}{status_part}"


def _is_alert(
    row: ProcessRow,
    alert_mode: int,
    alert_speed_mbps: float,
    alert_session_mb: float,
) -> bool:
    """Return True if the row should be highlighted.

    alert_mode 4 — always False (alerts off)
    alert_mode 5 — True when the process has any traffic right now
    alert_mode 6 — True when speed ≥ threshold OR session ≥ threshold
    """
    if alert_mode == 4:
        return False
    if alert_mode == 5:
        return row.now_bps > 0
    # mode 6 (default)
    speed_threshold = alert_speed_mbps * 1024 * 1024
    session_threshold = alert_session_mb * 1024 * 1024
    return row.now_bps >= speed_threshold or row.session_total >= session_threshold


def init_colors(theme: str) -> tuple[int, int]:
    if not curses.has_colors():
        return 0, 0

    curses.start_color()
    if theme == "retro-green":
        fg = curses.COLOR_GREEN
    elif theme == "amber":
        fg = curses.COLOR_YELLOW
    else:
        fg = curses.COLOR_WHITE

    curses.init_pair(1, fg, curses.COLOR_BLACK)
    curses.init_pair(2, curses.COLOR_BLACK, fg)
    return curses.color_pair(1), curses.color_pair(2)


def _safe_addnstr(stdscr: curses.window, y: int, x: int, text: str, width: int, color: int) -> None:
    try:
        # Use addstr with manual Python-char truncation instead of addnstr(n),
        # because curses counts n in UTF-8 bytes — Cyrillic chars (2 bytes each)
        # cause premature clipping when the byte limit is hit mid-string.
        safe = text[: max(0, width)]
        stdscr.addstr(y, x, safe, color)
    except curses.error:
        # Terminal can be too small or resized mid-draw.
        return


def render_screen(
    stdscr: curses.window,
    summary: SummaryView,
    rows: list[ProcessRow],
    rows_limit: int,
    dns_fn: Callable[[int], str],
    alert_mode: int = 6,
    alert_speed_mbps: float = 1.0,
    alert_session_mb: float = 100.0,
) -> None:
    stdscr.erase()
    normal_color, alert_color = init_colors(summary.theme)
    height, width = stdscr.getmaxyx()
    if height <= 0 or width <= 0:
        return

    max_width = max(1, width - 1)

    # Row 0: header line 1
    _safe_addnstr(stdscr, 0, 0, build_header_line1(summary), max_width, normal_color)
    # Row 1: header line 2
    if height > 1:
        _safe_addnstr(stdscr, 1, 0, build_header_line2(summary), max_width, normal_color)
    # Row 2: header line 3 (VPN)
    if height > 2:
        _safe_addnstr(stdscr, 2, 0, build_header_line3(summary), max_width, normal_color)
    # Row 3: blank (skip)
    # Row 4: table border
    if height > 4:
        _safe_addnstr(stdscr, 4, 0, build_table_border(width), max_width, normal_color)
    # Row 5: table header
    if height > 5:
        _safe_addnstr(stdscr, 5, 0, build_table_header(summary.language, width), max_width, normal_color)
    # Row 6: table border
    if height > 6:
        _safe_addnstr(stdscr, 6, 0, build_table_border(width), max_width, normal_color)

    # Rows 7+: data rows
    limit = len(rows) if rows_limit <= 0 else rows_limit
    last_row_y = 6
    for idx, row in enumerate(rows[:limit], start=1):
        y = 6 + idx
        if y >= height - 1:
            break
        dns = dns_fn(row.pid)
        row_text = build_row_text(idx, row, dns=dns, terminal_width=width)
        row_color = alert_color if _is_alert(row, alert_mode, alert_speed_mbps, alert_session_mb) else normal_color
        _safe_addnstr(stdscr, y, 0, row_text, max_width, row_color)
        last_row_y = y

    # Closing border after last row
    border_y = last_row_y + 1
    if border_y < height - 1:
        _safe_addnstr(stdscr, border_y, 0, build_table_border(width), max_width, normal_color)

    # Last row (height-1): footer
    footer = build_footer_text(summary)
    _safe_addnstr(stdscr, height - 1, 0, footer, max_width, normal_color)
    stdscr.refresh()
