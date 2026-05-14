from __future__ import annotations

import argparse
import curses
from dataclasses import dataclass
import locale
from pathlib import Path
import time

from nettop_dashboard.aggregator import Aggregator, Sample
from nettop_dashboard.collector import NettopCollector
from nettop_dashboard.config import AppConfig
from nettop_dashboard.dns_resolver import DnsResolver
from nettop_dashboard.parser import parse_nettop_line
from nettop_dashboard.tui import THEMES, SummaryView, render_screen
from nettop_dashboard.vpn_monitor import VpnMonitor

DEFAULT_CONFIG_PATH = Path.home() / ".nettop-dashboard" / "config.json"

_SYSTEM_PROCS = frozenset({
    "mDNSResponder", "configd", "trustd", "launchd", "logd",
    "symptomsd", "rapportd", "sharingd", "distnoted", "UserEventAgent",
    "nsurlsessiond", "cloudd", "birds", "akd", "swcd",
    "com.apple.WebKit.Networking", "com.apple.appstored",
})


@dataclass(slots=True)
class AppState:
    language: str
    theme: str = "retro-green"
    paused: bool = False
    running: bool = True
    show_system_procs: bool = False
    export_requested: bool = False
    status_message: str = ""
    status_until: float = 0.0
    alert_mode: int = 6  # 4=off, 5=active traffic, 6=threshold

    def toggle_language(self) -> None:
        self.language = "en" if self.language == "ru" else "ru"

    def set_theme_from_key(self, key: str) -> None:
        mapping = {"1": "retro-green", "2": "amber", "3": "mono"}
        next_theme = mapping.get(key)
        if next_theme:
            self.theme = next_theme

    def set_alert_mode_from_key(self, key: str) -> None:
        if key in {"4", "5", "6"}:
            self.alert_mode = int(key)

    def toggle_pause(self) -> None:
        self.paused = not self.paused

    def request_quit(self) -> None:
        self.running = False

    def toggle_system_procs(self) -> None:
        self.show_system_procs = not self.show_system_procs

    def request_export(self) -> None:
        self.export_requested = True

    def clear_export(self) -> None:
        self.export_requested = False

    def set_status(self, msg: str, duration: float, now: float) -> None:
        self.status_message = msg
        self.status_until = now + duration


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Terminal network dashboard for macOS")
    parser.add_argument("--interval", type=float, default=1.0, help="Refresh interval in seconds")
    parser.add_argument("--rows", type=int, default=0, help="Max displayed process rows (0 = auto)")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH, help="Config file path")
    return parser


def _persist_ui_preferences(config: AppConfig, state: AppState, path: Path) -> None:
    config.theme = state.theme
    config.language = state.language
    config.save(path)


def _handle_key(
    key: int,
    state: AppState,
    config: AppConfig,
    config_path: Path,
    aggregator: Aggregator,
    now: float,
) -> None:
    if key == -1:
        return

    char = chr(key) if 0 <= key <= 255 else ""
    if char in {"1", "2", "3"}:
        state.set_theme_from_key(char)
        _persist_ui_preferences(config, state, config_path)
    elif char in {"4", "5", "6"}:
        state.set_alert_mode_from_key(char)
    elif char.lower() == "l":
        state.toggle_language()
        _persist_ui_preferences(config, state, config_path)
    elif char.lower() == "r":
        aggregator.reset_session()
    elif char.lower() == "p":
        state.toggle_pause()
    elif char.lower() == "q":
        state.request_quit()
    elif char.lower() == "h":
        state.toggle_system_procs()
    elif char.lower() == "e":
        state.request_export()


def _normalize_theme(theme: str) -> str:
    if theme in THEMES:
        return theme
    return THEMES[0]


def _normalize_language(language: str) -> str:
    return "en" if language == "en" else "ru"


def _parse_samples(raw_lines: list[str]) -> list[Sample]:
    latest_by_process: dict[tuple[str, int], Sample] = {}
    for line in raw_lines:
        parsed = parse_nettop_line(line)
        if parsed is None:
            continue
        key = (parsed.process, parsed.pid)
        latest_by_process[key] = Sample(parsed.process, parsed.pid, parsed.rx_bytes, parsed.tx_bytes)
    return list(latest_by_process.values())


def _export_report(rows: list, dns_fn, now: float) -> Path:
    from nettop_dashboard.formatting import format_bytes_total
    ts = time.strftime("%Y%m%d-%H%M%S")
    path = Path.home() / "Desktop" / f"nettop-report-{ts}.txt"
    lines = [
        f"Nettop Dashboard Report — {time.strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        f"{'#':<4} {'Process':<20} {'DNS':<30} {'PID':<8} {'RX':>12} {'TX':>12} {'Total':>12}",
        "-" * 100,
    ]
    for idx, row in enumerate(rows, 1):
        dns = dns_fn(row.pid)
        lines.append(
            f"{idx:<4} {row.process:<20} {dns:<30} {row.pid:<8} "
            f"{format_bytes_total(row.session_rx):>12} "
            f"{format_bytes_total(row.session_tx):>12} "
            f"{format_bytes_total(row.session_total):>12}"
        )
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def run_dashboard(stdscr: curses.window, config: AppConfig, config_path: Path) -> int:
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    stdscr.nodelay(True)

    state = AppState(
        language=_normalize_language(config.language),
        theme=_normalize_theme(config.theme),
        show_system_procs=config.show_system_procs,
    )
    aggregator = Aggregator(ttl_seconds=max(60.0, config.refresh_interval * 120.0))
    start_ts = time.monotonic()

    dns_resolver = DnsResolver()
    vpn_monitor = VpnMonitor(hint_name=config.vpn_process_name)

    dns_resolver.start()
    try:
        with NettopCollector(interval=config.refresh_interval) as collector:
            while state.running:
                loop_now = time.monotonic()
                if not state.paused:
                    raw_lines = collector.drain(max_items=512)
                    samples = _parse_samples(raw_lines)
                    aggregator.apply(samples, now=loop_now)

                all_rows = aggregator.rows()
                total_rx, total_tx, _total = aggregator.totals()

                # Filter system processes if hidden
                if not state.show_system_procs:
                    visible_rows = [r for r in all_rows if r.process not in _SYSTEM_PROCS]
                else:
                    visible_rows = all_rows

                active_count = sum(1 for r in visible_rows if r.now_bps > 0)

                vpn_monitor.update(
                    {r.process: (r.session_rx, r.session_tx) for r in all_rows},
                    now=loop_now,
                )

                # Handle export
                if state.export_requested:
                    state.clear_export()
                    try:
                        export_path = _export_report(visible_rows, dns_resolver.get, loop_now)
                        state.set_status(f"Exported → {export_path.name}", 5.0, loop_now)
                    except Exception as exc:
                        state.set_status(f"Export failed: {exc}", 5.0, loop_now)

                summary = SummaryView(
                    total_rx=total_rx,
                    total_tx=total_tx,
                    active_count=active_count,
                    uptime=loop_now - start_ts,
                    theme=state.theme,
                    language=state.language,
                    paused=state.paused,
                    vpn=vpn_monitor,
                    now=loop_now,
                    show_system_procs=state.show_system_procs,
                    alert_mode=state.alert_mode,
                    status_message=state.status_message,
                    status_until=state.status_until,
                )
                render_screen(
                    stdscr,
                    summary,
                    visible_rows,
                    rows_limit=config.rows_limit,
                    dns_fn=dns_resolver.get,
                    alert_mode=state.alert_mode,
                    alert_speed_mbps=config.alert_speed_mbps,
                    alert_session_mb=config.alert_session_mb,
                )

                key = stdscr.getch()
                if key == curses.KEY_RESIZE:
                    curses.resizeterm(*stdscr.getmaxyx())
                    stdscr.clear()
                _handle_key(key, state, config, config_path, aggregator, now=loop_now)
                time.sleep(max(config.refresh_interval, 0.1))
    finally:
        dns_resolver.stop()

    return 0


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    config = AppConfig.load(args.config)
    config.refresh_interval = float(args.interval)
    config.rows_limit = int(args.rows)
    config.theme = _normalize_theme(config.theme)
    config.language = _normalize_language(config.language)
    config.save(args.config)

    locale.setlocale(locale.LC_ALL, "")

    def _wrapped(stdscr: curses.window) -> int:
        return run_dashboard(stdscr, config, args.config)

    return curses.wrapper(_wrapped)


if __name__ == "__main__":
    raise SystemExit(main())
