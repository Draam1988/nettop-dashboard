import curses

from nettop_dashboard.aggregator import ProcessRow
from nettop_dashboard.tui import (
    SummaryView,
    _is_alert,
    build_header_line1,
    build_header_line2,
    build_row_text,
    build_table_header,
    get_active_columns,
    render_screen,
)
from nettop_dashboard.vpn_monitor import VpnMonitor


def _make_summary(**kwargs) -> SummaryView:
    defaults = dict(
        total_rx=0.0,
        total_tx=0.0,
        active_count=0,
        uptime=1.0,
        theme="retro-green",
        language="ru",
        paused=False,
        vpn=VpnMonitor(),
        now=0.0,
        show_system_procs=False,
    )
    defaults.update(kwargs)
    return SummaryView(**defaults)


class _SmallBrokenWindow:
    def erase(self) -> None:
        pass

    def getmaxyx(self) -> tuple[int, int]:
        return (2, 10)

    def addnstr(self, y: int, x: int, text: str, n: int, color: int) -> None:
        raise curses.error("simulated draw failure")

    def refresh(self) -> None:
        pass


def test_header_line1_contains_received_and_sent():
    summary = _make_summary(total_rx=1024 * 1024, total_tx=512 * 1024, language="en")
    text = build_header_line1(summary)
    assert "Received" in text
    assert "Sent" in text
    assert "MB" in text


def test_header_line2_contains_uptime():
    summary = _make_summary(uptime=5, language="ru")
    text = build_header_line2(summary)
    assert "Сессия" in text
    assert "5s" in text


def test_table_header_has_cell_separators():
    text = build_table_header("ru")
    assert "|" in text


def test_render_screen_tolerates_curses_draw_errors(monkeypatch):
    import nettop_dashboard.tui as tui

    monkeypatch.setattr(tui, "init_colors", lambda _theme: (0, 0))
    summary = _make_summary()

    render_screen(_SmallBrokenWindow(), summary, rows=[], rows_limit=0, dns_fn=lambda pid: "")


def test_get_active_columns_narrow():
    cols = get_active_columns(80)
    keys = [c[0] for c in cols]
    assert "col_dns" not in keys
    assert "col_pid" not in keys
    assert "col_process" in keys


def test_get_active_columns_medium():
    # width=100: >=90 so PID shows, <115 so DNS hidden
    cols = get_active_columns(100)
    keys = [c[0] for c in cols]
    assert "col_pid" in keys
    assert "col_dns" not in keys


def test_get_active_columns_wide():
    cols = get_active_columns(200)
    keys = [c[0] for c in cols]
    assert "col_dns" in keys


def test_build_row_combines_session_and_speed():
    row = ProcessRow(
        process="App",
        pid=1,
        down_bps=1024.0,
        up_bps=512.0,
        now_bps=1536.0,
        session_rx=1024 * 1024,
        session_tx=512 * 1024,
        session_total=1536 * 1024,
        trend=[],
    )
    text = build_row_text(1, row, dns="example.com", terminal_width=200)
    assert "App" in text
    assert "example.com" in text
    assert "MB" in text
    assert "B/s" in text


def test_is_alert_speed():
    row = ProcessRow(
        process="X",
        pid=1,
        down_bps=0,
        up_bps=0,
        now_bps=2 * 1024 * 1024,
        session_rx=0,
        session_tx=0,
        session_total=0,
        trend=[],
    )
    assert _is_alert(row, alert_speed_mbps=1.0, alert_session_mb=100.0)


def test_is_alert_session():
    row = ProcessRow(
        process="X",
        pid=1,
        down_bps=0,
        up_bps=0,
        now_bps=0,
        session_rx=0,
        session_tx=0,
        session_total=200 * 1024 * 1024,
        trend=[],
    )
    assert _is_alert(row, alert_speed_mbps=1.0, alert_session_mb=100.0)


def test_is_not_alert():
    row = ProcessRow(
        process="X",
        pid=1,
        down_bps=0,
        up_bps=0,
        now_bps=100,
        session_rx=0,
        session_tx=0,
        session_total=1024,
        trend=[],
    )
    assert not _is_alert(row, alert_speed_mbps=1.0, alert_session_mb=100.0)
