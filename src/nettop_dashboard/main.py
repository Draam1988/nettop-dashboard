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
from nettop_dashboard.parser import parse_nettop_line
from nettop_dashboard.tui import SORT_KEYS, THEMES, SummaryView, render_screen

DEFAULT_CONFIG_PATH = Path.home() / ".nettop-dashboard" / "config.json"


@dataclass(slots=True)
class AppState:
    language: str
    theme: str = "retro-green"
    sort_by: str = "now"
    paused: bool = False
    running: bool = True

    def toggle_language(self) -> None:
        self.language = "en" if self.language == "ru" else "ru"

    def set_theme_from_key(self, key: str) -> None:
        mapping = {"1": "retro-green", "2": "amber", "3": "mono"}
        next_theme = mapping.get(key)
        if next_theme:
            self.theme = next_theme

    def cycle_sort(self) -> None:
        index = SORT_KEYS.index(self.sort_by) if self.sort_by in SORT_KEYS else 0
        self.sort_by = SORT_KEYS[(index + 1) % len(SORT_KEYS)]

    def toggle_pause(self) -> None:
        self.paused = not self.paused

    def request_quit(self) -> None:
        self.running = False


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Terminal network dashboard for macOS")
    parser.add_argument("--interval", type=float, default=1.0, help="Refresh interval in seconds")
    parser.add_argument("--rows", type=int, default=20, help="Max displayed process rows")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH, help="Config file path")
    return parser


def _persist_ui_preferences(config: AppConfig, state: AppState, path: Path) -> None:
    config.theme = state.theme
    config.language = state.language
    config.save(path)


def _handle_key(key: int, state: AppState, config: AppConfig, config_path: Path, aggregator: Aggregator) -> None:
    if key == -1:
        return

    char = chr(key) if 0 <= key <= 255 else ""
    if char in {"1", "2", "3"}:
        state.set_theme_from_key(char)
        _persist_ui_preferences(config, state, config_path)
    elif char.lower() == "l":
        state.toggle_language()
        _persist_ui_preferences(config, state, config_path)
    elif char.lower() == "s":
        state.cycle_sort()
    elif char.lower() == "r":
        aggregator.reset_session()
    elif char.lower() == "p":
        state.toggle_pause()
    elif char.lower() == "q":
        state.request_quit()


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


def run_dashboard(stdscr: curses.window, config: AppConfig, config_path: Path) -> int:
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    stdscr.nodelay(True)

    state = AppState(
        language=_normalize_language(config.language),
        theme=_normalize_theme(config.theme),
    )
    aggregator = Aggregator(ttl_seconds=max(60.0, config.refresh_interval * 120.0))
    start_ts = time.monotonic()

    with NettopCollector(interval=config.refresh_interval) as collector:
        while state.running:
            loop_now = time.monotonic()
            if not state.paused:
                raw_lines = collector.drain(max_items=512)
                samples = _parse_samples(raw_lines)
                aggregator.apply(samples, now=loop_now)

            rows = aggregator.rows(sort_by=state.sort_by)
            total_rx, total_tx, total = aggregator.totals()
            summary = SummaryView(
                total_rx=total_rx,
                total_tx=total_tx,
                total=total,
                uptime=time.monotonic() - start_ts,
                theme=state.theme,
                language=state.language,
                paused=state.paused,
                sort_by=state.sort_by,
            )
            render_screen(stdscr, summary, rows, rows_limit=config.rows_limit)

            key = stdscr.getch()
            _handle_key(key, state, config, config_path, aggregator)
            time.sleep(max(config.refresh_interval, 0.1))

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
