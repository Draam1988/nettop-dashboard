import curses

from nettop_dashboard.tui import SummaryView, build_header_text, build_table_header, render_screen


class _SmallBrokenWindow:
    def erase(self) -> None:
        pass

    def getmaxyx(self) -> tuple[int, int]:
        return (2, 10)

    def addnstr(self, y: int, x: int, text: str, n: int, color: int) -> None:
        raise curses.error("simulated draw failure")

    def refresh(self) -> None:
        pass


def test_header_contains_uptime_tag():
    text = build_header_text(total_rx=0, total_tx=0, uptime=5, theme="retro-green", language="ru")
    assert "Сессия" in text


def test_table_header_has_cell_separators():
    text = build_table_header("ru")
    assert "|" in text


def test_render_screen_tolerates_curses_draw_errors(monkeypatch):
    import nettop_dashboard.tui as tui

    monkeypatch.setattr(tui, "init_colors", lambda _theme: 0)
    summary = SummaryView(
        total_rx=0,
        total_tx=0,
        total=0,
        proc_sum_total=0,
        vpn_tunnel_total=0,
        uptime=1,
        theme="retro-green",
        language="ru",
        paused=False,
    )

    render_screen(_SmallBrokenWindow(), summary, rows=[], rows_limit=0)
