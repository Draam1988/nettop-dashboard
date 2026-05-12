# UI Refactor Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Переработать TUI: новые колонки, 3-строчный заголовок, DNS-резолвер, VPN-монитор, алерты, фильтр системных процессов, экспорт отчёта, адаптивная ширина.

**Architecture:** Добавляем два новых модуля (`dns_resolver.py`, `vpn_monitor.py`), расширяем `config.py` и `i18n.py`, полностью переписываем `tui.py`, минимально правим `main.py` и `aggregator.py`.

**Tech Stack:** Python 3.11+, curses, threading, subprocess (lsof), socket (reverse DNS)

**Worktree:** `/Users/pavel/Desktop/nettop-dashboard/.worktrees/mvp/`
**Tests:** `pytest` из корня worktree
**Run:** `sudo ./scripts/run.sh`

---

## Task 1: Расширить Config

**Files:**
- Modify: `src/nettop_dashboard/config.py`
- Modify: `tests/test_config.py`

**Step 1: Добавить тест на новые поля**

```python
def test_config_new_fields_defaults():
    cfg = AppConfig()
    assert cfg.alert_speed_mbps == 1.0
    assert cfg.alert_session_mb == 100
    assert cfg.show_system_procs is False
    assert cfg.vpn_process_name == ""

def test_config_load_new_fields(tmp_path):
    p = tmp_path / "cfg.json"
    p.write_text('{"alert_speed_mbps": 2.5, "alert_session_mb": 50, "show_system_procs": true, "vpn_process_name": "Happ"}')
    cfg = AppConfig.load(p)
    assert cfg.alert_speed_mbps == 2.5
    assert cfg.alert_session_mb == 50
    assert cfg.show_system_procs is True
    assert cfg.vpn_process_name == "Happ"
```

**Step 2: Убедиться что тест падает**

```bash
cd /Users/pavel/Desktop/nettop-dashboard/.worktrees/mvp
python -m pytest tests/test_config.py::test_config_new_fields_defaults -v
```
Ожидание: FAIL

**Step 3: Добавить поля в `AppConfig`**

```python
@dataclass(slots=True)
class AppConfig:
    theme: str = "retro-green"
    language: str = "ru"
    refresh_interval: float = 1.0
    rows_limit: int = 0
    alert_speed_mbps: float = 1.0
    alert_session_mb: float = 100.0
    show_system_procs: bool = False
    vpn_process_name: str = ""
```

Обновить `load()` и `save()` — добавить четыре новых поля по аналогии с существующими.

**Step 4: Прогнать тесты**

```bash
python -m pytest tests/test_config.py -v
```
Ожидание: все PASS

**Step 5: Коммит**

```bash
git add src/nettop_dashboard/config.py tests/test_config.py
git commit -m "feat: extend AppConfig with alert and vpn fields"
```

---

## Task 2: DNS-резолвер (фоновый поток)

**Files:**
- Create: `src/nettop_dashboard/dns_resolver.py`
- Create: `tests/test_dns_resolver.py`

**Step 1: Написать тесты**

```python
import time
from unittest.mock import patch
from nettop_dashboard.dns_resolver import DnsResolver

def test_returns_ellipsis_before_resolved():
    r = DnsResolver(refresh_interval=60)
    r.start()
    try:
        assert r.get(1234) in ("…", "")
    finally:
        r.stop()

def test_caches_result():
    r = DnsResolver(refresh_interval=60)
    r._cache[1234] = "example.com"
    assert r.get(1234) == "example.com"
    r.stop()

def test_stop_is_idempotent():
    r = DnsResolver()
    r.stop()
    r.stop()  # не должно бросать
```

**Step 2: Убедиться что тесты падают**

```bash
python -m pytest tests/test_dns_resolver.py -v
```

**Step 3: Реализовать `dns_resolver.py`**

```python
from __future__ import annotations

import socket
import subprocess
import threading
from collections import defaultdict


class DnsResolver:
    """Background thread: pid -> hostname via lsof + reverse DNS."""

    def __init__(self, refresh_interval: float = 5.0) -> None:
        self._refresh_interval = refresh_interval
        self._cache: dict[int, str] = {}        # pid -> hostname
        self._ip_cache: dict[str, str] = {}     # ip -> hostname
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._loop, daemon=True, name="dns-resolver")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None

    def get(self, pid: int) -> str:
        return self._cache.get(pid, "…")

    def _loop(self) -> None:
        while not self._stop.wait(self._refresh_interval):
            self._refresh()

    def _refresh(self) -> None:
        try:
            out = subprocess.check_output(
                ["lsof", "-i", "-n", "-P", "-F", "pn"],
                timeout=4.0,
                stderr=subprocess.DEVNULL,
                text=True,
            )
        except Exception:
            return

        # lsof -F output: lines starting with p=pid, n=name
        pid_ips: dict[int, set[str]] = defaultdict(set)
        cur_pid = 0
        for line in out.splitlines():
            if line.startswith("p"):
                try:
                    cur_pid = int(line[1:])
                except ValueError:
                    cur_pid = 0
            elif line.startswith("n") and cur_pid:
                addr = line[1:]
                # addr looks like "1.2.3.4:443" or "[::1]:80->..."
                ip = self._extract_remote_ip(addr)
                if ip:
                    pid_ips[cur_pid].add(ip)

        for pid, ips in pid_ips.items():
            for ip in ips:
                if ip not in self._ip_cache:
                    try:
                        host = socket.gethostbyaddr(ip)[0]
                        self._ip_cache[ip] = host
                    except Exception:
                        self._ip_cache[ip] = ip
                self._cache[pid] = self._ip_cache[ip]
                break  # берём первый резолвнутый хост

    @staticmethod
    def _extract_remote_ip(addr: str) -> str | None:
        # Формат: "local->remote" или просто адрес
        if "->" in addr:
            addr = addr.split("->")[1]
        # Убрать порт: "1.2.3.4:443" -> "1.2.3.4"
        if addr.startswith("["):
            # IPv6 [::1]:80
            end = addr.find("]")
            if end > 0:
                ip = addr[1:end]
                return None if ip in ("::1", "*") else ip
            return None
        if ":" in addr:
            ip = addr.rsplit(":", 1)[0]
            return None if ip in ("127.0.0.1", "*", "localhost") else ip
        return None
```

**Step 4: Прогнать тесты**

```bash
python -m pytest tests/test_dns_resolver.py -v
```

**Step 5: Коммит**

```bash
git add src/nettop_dashboard/dns_resolver.py tests/test_dns_resolver.py
git commit -m "feat: add background DNS resolver with lsof + reverse DNS cache"
```

---

## Task 3: VPN-монитор

**Files:**
- Create: `src/nettop_dashboard/vpn_monitor.py`
- Create: `tests/test_vpn_monitor.py`

**Step 1: Написать тесты**

```python
from nettop_dashboard.vpn_monitor import VpnMonitor, VpnState

def test_initial_state_is_absent():
    m = VpnMonitor()
    assert m.state == VpnState.ABSENT

def test_detects_vpn_process():
    m = VpnMonitor()
    # Туннель = 90% трафика => детектируется
    m.update({"Tunnel": (900, 100), "Telegram": (50, 50), "Arc": (50, 0)}, now=1.0)
    assert m.vpn_process == "Tunnel"
    assert m.state in (VpnState.DETECTED, VpnState.ACTIVE)

def test_no_vpn_when_below_threshold():
    m = VpnMonitor()
    m.update({"Arc": (500, 100), "Telegram": (500, 100)}, now=1.0)
    assert m.vpn_process is None
    assert m.state == VpnState.ABSENT

def test_coverage_calculation():
    m = VpnMonitor()
    m.update({"Tunnel": (950, 50), "Arc": (500, 500)}, now=1.0)
    # coverage = tunnel_total / others_total
    assert 0.0 <= m.coverage <= 1.0

def test_leak_bytes():
    m = VpnMonitor()
    m._vpn_session_rx = 800.0
    m._vpn_session_tx = 100.0
    m._others_session_rx = 1000.0
    m._others_session_tx = 200.0
    leak = m.leak_bytes
    assert leak >= 0
```

**Step 2: Убедиться что тесты падают**

```bash
python -m pytest tests/test_vpn_monitor.py -v
```

**Step 3: Реализовать `vpn_monitor.py`**

```python
from __future__ import annotations

from enum import Enum, auto


class VpnState(Enum):
    ABSENT = auto()      # VPN не обнаружен
    DETECTED = auto()    # только что появился (мигание)
    ACTIVE = auto()      # работает
    DISCONNECTED = auto()  # только что отключился (мигание)


# Порог: трафик VPN >= RATIO * сумма остальных
_DETECTION_RATIO = 0.8
# Порог отключения: покрытие < DROPOUT_RATIO в течение DROPOUT_SECS
_DROPOUT_RATIO = 0.5
_DROPOUT_SECS = 5.0
# Сколько секунд показываем мигание
_FLASH_SECS = 3.0


class VpnMonitor:
    def __init__(self, hint_name: str = "") -> None:
        self._hint = hint_name.lower()
        self.state = VpnState.ABSENT
        self.vpn_process: str | None = None
        self.coverage: float = 0.0
        self.leak_bytes: float = 0.0

        self._vpn_session_rx: float = 0.0
        self._vpn_session_tx: float = 0.0
        self._others_session_rx: float = 0.0
        self._others_session_tx: float = 0.0

        self._session_start: float | None = None
        self._flash_start: float | None = None
        self._dropout_start: float | None = None

    @property
    def session_seconds(self) -> float:
        if self._session_start is None:
            return 0.0
        return 0.0  # вычисляется в update через переданный now

    def update(self, process_totals: dict[str, tuple[float, float]], now: float) -> None:
        """
        process_totals: {name: (session_rx, session_tx)}
        Вызывается каждый тик из main loop.
        """
        vpn_name = self._find_vpn(process_totals)

        if vpn_name is None:
            self._handle_absence(now)
            return

        if self.vpn_process != vpn_name:
            # VPN только что появился или сменился
            self._start_vpn_session(vpn_name, now)

        rx, tx = process_totals[vpn_name]
        others_rx = sum(v[0] for k, v in process_totals.items() if k != vpn_name)
        others_tx = sum(v[1] for k, v in process_totals.items() if k != vpn_name)
        tunnel_total = rx + tx
        others_total = others_rx + others_tx

        self._vpn_session_rx = rx
        self._vpn_session_tx = tx
        self._others_session_rx = others_rx
        self._others_session_tx = others_tx

        if others_total > 0:
            self.coverage = min(1.0, tunnel_total / others_total)
        else:
            self.coverage = 1.0

        self.leak_bytes = max(0.0, others_total - tunnel_total)

        self._dropout_start = None

        if self.state == VpnState.DETECTED:
            if self._flash_start and (now - self._flash_start) >= _FLASH_SECS:
                self.state = VpnState.ACTIVE
        elif self.state == VpnState.ABSENT or self.state == VpnState.DISCONNECTED:
            self.state = VpnState.DETECTED
            self._flash_start = now

        self._session_secs = now - (self._session_start or now)

    def session_uptime(self, now: float) -> float:
        if self._session_start is None:
            return 0.0
        return now - self._session_start

    def _find_vpn(self, totals: dict[str, tuple[float, float]]) -> str | None:
        if not totals:
            return None

        candidates = list(totals.keys())

        # Подсказка из конфига — первый приоритет
        if self._hint:
            for name in candidates:
                if self._hint in name.lower():
                    return name

        # Автодетекция: ищем процесс с трафиком >= 0.8 * Σ остальных
        for name in candidates:
            rx, tx = totals[name]
            mine = rx + tx
            others = sum(v[0] + v[1] for k, v in totals.items() if k != name)
            if others > 0 and mine >= _DETECTION_RATIO * others:
                return name

        return None

    def _start_vpn_session(self, name: str, now: float) -> None:
        self.vpn_process = name
        self._session_start = now
        self._flash_start = now
        self.state = VpnState.DETECTED

    def _handle_absence(self, now: float) -> None:
        if self.state == VpnState.ACTIVE or self.state == VpnState.DETECTED:
            if self._dropout_start is None:
                self._dropout_start = now
            elif now - self._dropout_start >= _DROPOUT_SECS:
                self.state = VpnState.DISCONNECTED
                self._flash_start = now
                self.vpn_process = None
                self._session_start = None
        elif self.state == VpnState.DISCONNECTED:
            if self._flash_start and (now - self._flash_start) >= _FLASH_SECS:
                self.state = VpnState.ABSENT
                self._flash_start = None
```

**Step 4: Прогнать тесты**

```bash
python -m pytest tests/test_vpn_monitor.py -v
```

**Step 5: Коммит**

```bash
git add src/nettop_dashboard/vpn_monitor.py tests/test_vpn_monitor.py
git commit -m "feat: add VPN monitor with auto-detection and state machine"
```

---

## Task 4: Обновить i18n

**Files:**
- Modify: `src/nettop_dashboard/i18n.py`
- Modify: `tests/test_i18n.py`

**Step 1: Написать тесты на новые ключи**

```python
def test_new_column_keys_exist():
    from nettop_dashboard.i18n import t
    for lang in ("ru", "en"):
        assert t(lang, "col_dns") != "col_dns"
        assert t(lang, "col_incoming") != "col_incoming"
        assert t(lang, "col_outgoing") != "col_outgoing"
        assert t(lang, "col_total") != "col_total"

def test_vpn_status_keys():
    from nettop_dashboard.i18n import t
    for lang in ("ru", "en"):
        assert t(lang, "vpn_absent") != "vpn_absent"
        assert t(lang, "vpn_detected") != "vpn_detected"
        assert t(lang, "vpn_active") != "vpn_active"
        assert t(lang, "vpn_disconnected") != "vpn_disconnected"

def test_new_help_keys():
    from nettop_dashboard.i18n import t
    for lang in ("ru", "en"):
        assert t(lang, "help") != "help"
        assert t(lang, "active_procs") != "active_procs"
```

**Step 2: Убедиться что тесты падают**

```bash
python -m pytest tests/test_i18n.py -v
```

**Step 3: Обновить `i18n.py`**

Заменить полностью `TRANSLATIONS`:

```python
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
        "help": "1/2/3 Theme  l Lang  s Sort  r Reset  p Pause  h Sys  e Export  q Quit",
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
        "help": "1/2/3 Тема  l Язык  s Сорт  r Сброс  p Пауза  h Сис  e Экспорт  q Выход",
        "paused": "ПАУЗА",
        "sys_hidden": "сис:скрыты",
        "sys_shown": "сис:видны",
        "exported": "Экспорт",
    },
}
```

**Step 4: Прогнать тесты**

```bash
python -m pytest tests/test_i18n.py -v
```

**Step 5: Коммит**

```bash
git add src/nettop_dashboard/i18n.py tests/test_i18n.py
git commit -m "feat: update i18n with new column keys and VPN status strings"
```

---

## Task 5: Новая таблица в tui.py

**Files:**
- Modify: `src/nettop_dashboard/tui.py`
- Modify: `tests/test_tui_viewmodel.py`

**Step 1: Написать тесты**

```python
from nettop_dashboard.tui import build_row_text, build_table_header, table_total_width
from nettop_dashboard.aggregator import ProcessRow

def _make_row(**kwargs) -> ProcessRow:
    defaults = dict(
        process="TestApp", pid=123,
        down_bps=1024.0, up_bps=512.0, now_bps=1536.0,
        session_rx=1024*1024, session_tx=512*1024,
        session_total=1536*1024, trend=[]
    )
    defaults.update(kwargs)
    return ProcessRow(**defaults)

def test_build_row_contains_process_name():
    row = _make_row()
    text = build_row_text(1, row, dns="example.com")
    assert "TestApp" in text
    assert "example.com" in text

def test_build_row_combines_session_and_speed():
    row = _make_row(session_rx=1024*1024, down_bps=1024.0)
    text = build_row_text(1, row, dns="…")
    # Должна быть и сессия (MB) и скорость (KB/s) в одной ячейке
    assert "MB" in text
    assert "KB/s" in text or "B/s" in text

def test_table_total_width_positive():
    assert table_total_width() > 50

def test_adaptive_layout_without_dns():
    from nettop_dashboard.tui import get_active_columns
    cols = get_active_columns(terminal_width=80)
    keys = [c[0] for c in cols]
    assert "col_dns" not in keys
    assert "col_process" in keys

def test_adaptive_layout_full():
    from nettop_dashboard.tui import get_active_columns
    cols = get_active_columns(terminal_width=200)
    keys = [c[0] for c in cols]
    assert "col_dns" in keys
    assert "col_pid" in keys
```

**Step 2: Убедиться что тесты падают**

```bash
python -m pytest tests/test_tui_viewmodel.py -v
```

**Step 3: Переписать `tui.py`**

Заменить `COLUMN_LAYOUT` и все функции работы с таблицей:

```python
from __future__ import annotations

import curses
import signal
import time
from dataclasses import dataclass

from nettop_dashboard.aggregator import ProcessRow
from nettop_dashboard.formatting import format_bytes_per_sec, format_bytes_total
from nettop_dashboard.i18n import t
from nettop_dashboard.vpn_monitor import VpnMonitor, VpnState

THEMES = ("retro-green", "amber", "mono")

# (key, min_width, align, priority)
# priority: 1=всегда, 2=при >=120 колонках, 3=при >=160
_ALL_COLUMNS: tuple[tuple[str, int, str, int], ...] = (
    ("col_idx",      3,  ">", 1),
    ("col_process", 18,  "<", 1),
    ("col_dns",     24,  "<", 3),
    ("col_pid",      7,  ">", 2),
    ("col_incoming",22,  ">", 1),
    ("col_outgoing",22,  ">", 1),
    ("col_total",   11,  ">", 1),
)


def get_active_columns(terminal_width: int) -> tuple[tuple[str, int, str], ...]:
    if terminal_width >= 160:
        max_priority = 3
    elif terminal_width >= 120:
        max_priority = 2
    else:
        max_priority = 1
    return tuple(
        (key, width, align)
        for key, width, align, priority in _ALL_COLUMNS
        if priority <= max_priority
    )


def table_total_width(terminal_width: int = 200) -> int:
    cols = get_active_columns(terminal_width)
    return sum(w for _, w, _ in cols) + len(cols) + 1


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
    status_message: str = ""
    status_until: float = 0.0


def _format_incoming_cell(session_rx: float, down_bps: float) -> str:
    return f"{format_bytes_total(session_rx)}  {format_bytes_per_sec(down_bps)}"


def _format_outgoing_cell(session_tx: float, up_bps: float) -> str:
    return f"{format_bytes_total(session_tx)}  {format_bytes_per_sec(up_bps)}"


def build_row_text(index: int, row: ProcessRow, dns: str = "…", terminal_width: int = 200) -> str:
    cols = get_active_columns(terminal_width)
    cell_map = {
        "col_idx":     str(index),
        "col_process": row.process,
        "col_dns":     dns,
        "col_pid":     str(row.pid),
        "col_incoming": _format_incoming_cell(row.session_rx, row.down_bps),
        "col_outgoing": _format_outgoing_cell(row.session_tx, row.up_bps),
        "col_total":   format_bytes_total(row.session_total),
    }
    cells = [cell_map[key] for key, _, _ in cols]
    return _build_table_row(cells, cols)


def build_table_header(language: str, terminal_width: int = 200) -> str:
    cols = get_active_columns(terminal_width)
    cells = [t(language, key) for key, _, _ in cols]
    return _build_table_row(cells, cols, align_override="^")


def build_table_border(terminal_width: int = 200) -> str:
    cols = get_active_columns(terminal_width)
    return "+" + "+".join("-" * width for _, width, _ in cols) + "+"


def build_header_line1(summary: SummaryView) -> str:
    lang = summary.language
    return (
        f"{t(lang, 'title')}  |  "
        f"{t(lang, 'total_rx')}: {format_bytes_total(summary.total_rx)}  |  "
        f"{t(lang, 'total_tx')}: {format_bytes_total(summary.total_tx)}"
    )


def build_header_line2(summary: SummaryView) -> str:
    lang = summary.language
    sys_flag = t(lang, "sys_shown") if summary.show_system_procs else t(lang, "sys_hidden")
    return (
        f"{t(lang, 'active_procs')}: {summary.active_count}  |  "
        f"{t(lang, 'uptime')}: {int(summary.uptime)}s  |  "
        f"{sys_flag}"
    )


def build_header_line3(summary: SummaryView) -> str:
    lang = summary.language
    vpn = summary.vpn
    now = summary.now

    if vpn.state == VpnState.ABSENT:
        return t(lang, "vpn_absent")

    if vpn.state == VpnState.DETECTED:
        # Мигаем: показываем текст через раз
        flash = int(now * 2) % 2 == 0
        return t(lang, "vpn_detected") if flash else ""

    if vpn.state == VpnState.DISCONNECTED:
        flash = int(now * 2) % 2 == 0
        return t(lang, "vpn_disconnected") if flash else ""

    # ACTIVE
    pct = vpn.coverage * 100
    leak = format_bytes_total(vpn.leak_bytes)
    sess = int(vpn.session_uptime(now))
    indicator = "●"
    return (
        f"{t(lang, 'vpn_active')} {indicator}  |  "
        f"{t(lang, 'vpn_coverage')}: {pct:.1f}%  |  "
        f"{t(lang, 'vpn_leak')}: {leak}  |  "
        f"{t(lang, 'vpn_session')}: {sess}s"
    )


def build_footer_text(summary: SummaryView) -> str:
    lang = summary.language
    pause_mark = f" [{t(lang, 'paused')}]" if summary.paused else ""
    status = ""
    if summary.status_message and summary.now < summary.status_until:
        status = f"  >>  {summary.status_message}"
    return f"{t(lang, 'help')}{pause_mark}{status}"


def init_colors(theme: str) -> tuple[int, int]:
    """Returns (normal_color, alert_color)."""
    if not curses.has_colors():
        return 0, 0

    curses.start_color()
    if theme == "retro-green":
        curses.init_pair(1, curses.COLOR_GREEN, curses.COLOR_BLACK)
        curses.init_pair(2, curses.COLOR_BLACK, curses.COLOR_GREEN)
    elif theme == "amber":
        curses.init_pair(1, curses.COLOR_YELLOW, curses.COLOR_BLACK)
        curses.init_pair(2, curses.COLOR_BLACK, curses.COLOR_YELLOW)
    else:
        curses.init_pair(1, curses.COLOR_WHITE, curses.COLOR_BLACK)
        curses.init_pair(2, curses.COLOR_BLACK, curses.COLOR_WHITE)
    return curses.color_pair(1), curses.color_pair(2)


def _safe_addnstr(
    stdscr: curses.window, y: int, x: int, text: str, width: int, color: int
) -> None:
    try:
        stdscr.addnstr(y, x, text, max(1, width), color)
    except curses.error:
        return


def _fit_cell(text: str, width: int, align: str) -> str:
    raw = text if len(text) <= width else (text[: width - 1] + "…") if width > 1 else text[:1]
    if align == ">":
        return f"{raw:>{width}}"
    if align == "^":
        return f"{raw:^{width}}"
    return f"{raw:<{width}}"


def _build_table_row(
    cells: list[str],
    cols: tuple[tuple[str, int, str], ...],
    align_override: str | None = None,
) -> str:
    rendered: list[str] = []
    for idx, (_key, width, align) in enumerate(cols):
        cell = cells[idx] if idx < len(cells) else ""
        use_align = align_override if align_override is not None else align
        rendered.append(_fit_cell(cell, width, use_align))
    return "|" + "|".join(rendered) + "|"


def _is_alert(row: ProcessRow, alert_speed_mbps: float, alert_session_mb: float) -> bool:
    speed_threshold = alert_speed_mbps * 1024 * 1024
    session_threshold = alert_session_mb * 1024 * 1024
    return row.now_bps >= speed_threshold or row.session_total >= session_threshold


def render_screen(
    stdscr: curses.window,
    summary: SummaryView,
    rows: list[ProcessRow],
    rows_limit: int,
    dns_fn: "Callable[[int], str]",
    alert_speed_mbps: float = 1.0,
    alert_session_mb: float = 100.0,
) -> None:
    stdscr.erase()
    color, alert_color = init_colors(summary.theme)
    height, width = stdscr.getmaxyx()
    if height <= 0 or width <= 0:
        return

    max_width = max(1, width - 1)
    tw = width

    # Заголовок: 3 строки
    _safe_addnstr(stdscr, 0, 0, build_header_line1(summary), max_width, color)
    _safe_addnstr(stdscr, 1, 0, build_header_line2(summary), max_width, color)
    if height > 2:
        _safe_addnstr(stdscr, 2, 0, build_header_line3(summary), max_width, color)

    table_top = 4
    if height > table_top:
        _safe_addnstr(stdscr, table_top, 0, build_table_border(tw), max_width, color)
    if height > table_top + 1:
        _safe_addnstr(stdscr, table_top + 1, 0, build_table_header(summary.language, tw), max_width, color)
    if height > table_top + 2:
        _safe_addnstr(stdscr, table_top + 2, 0, build_table_border(tw), max_width, color)

    limit = len(rows) if rows_limit <= 0 else rows_limit
    last_row_y = table_top + 2
    for idx, row in enumerate(rows[:limit], start=1):
        y = table_top + 2 + idx
        if y >= height - 1:
            break
        row_color = alert_color if _is_alert(row, alert_speed_mbps, alert_session_mb) else color
        dns = dns_fn(row.pid)
        _safe_addnstr(stdscr, y, 0, build_row_text(idx, row, dns=dns, terminal_width=tw), max_width, row_color)
        last_row_y = y

    border_y = last_row_y + 1
    if border_y < height - 1:
        _safe_addnstr(stdscr, border_y, 0, build_table_border(tw), max_width, color)

    footer = build_footer_text(summary)
    _safe_addnstr(stdscr, height - 1, 0, footer, max_width, color)
    stdscr.refresh()
```

**Step 4: Прогнать тесты**

```bash
python -m pytest tests/test_tui_viewmodel.py -v
```

**Step 5: Коммит**

```bash
git add src/nettop_dashboard/tui.py tests/test_tui_viewmodel.py
git commit -m "feat: rewrite tui with new columns, 3-line header, adaptive layout, alerts"
```

---

## Task 6: Обновить main.py

**Files:**
- Modify: `src/nettop_dashboard/main.py`
- Modify: `tests/test_app_state.py`

**Step 1: Тесты на новые хоткеи**

```python
def test_toggle_system_procs():
    from nettop_dashboard.main import AppState
    state = AppState(language="ru", show_system_procs=False)
    state.toggle_system_procs()
    assert state.show_system_procs is True

def test_request_export():
    from nettop_dashboard.main import AppState
    state = AppState(language="ru")
    assert not state.export_requested
    state.request_export()
    assert state.export_requested
    state.clear_export()
    assert not state.export_requested
```

**Step 2: Убедиться что тесты падают**

```bash
python -m pytest tests/test_app_state.py -v
```

**Step 3: Обновить `main.py`**

Изменения:
1. В `AppState` добавить поля `show_system_procs`, `export_requested`, методы `toggle_system_procs`, `request_export`, `clear_export`
2. В `_handle_key` добавить `h` и `e`
3. В `run_dashboard` инициализировать `DnsResolver`, `VpnMonitor`, передавать новые параметры в `render_screen`
4. Реализовать `_export_report()` — сохранение txt на рабочий стол
5. Фильтрацию системных процессов применять к `rows` перед рендером
6. Подсчёт активных процессов (now_bps > 0)

Системные процессы — список имён для фильтра:
```python
_SYSTEM_PROCS = frozenset({
    "mDNSResponder", "configd", "trustd", "launchd", "logd",
    "symptomsd", "rapportd", "sharingd", "distnoted", "UserEventAgent",
    "nsurlsessiond", "cloudd", "birds", "akd", "swcd",
    "com.apple.WebKit.Networking", "com.apple.appstored",
})
```

Полный обновлённый `main.py`:

```python
from __future__ import annotations

import argparse
import curses
from dataclasses import dataclass, field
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

    def toggle_language(self) -> None:
        self.language = "en" if self.language == "ru" else "ru"

    def set_theme_from_key(self, key: str) -> None:
        mapping = {"1": "retro-green", "2": "amber", "3": "mono"}
        next_theme = mapping.get(key)
        if next_theme:
            self.theme = next_theme

    def toggle_pause(self) -> None:
        self.paused = not self.paused

    def toggle_system_procs(self) -> None:
        self.show_system_procs = not self.show_system_procs

    def request_export(self) -> None:
        self.export_requested = True

    def clear_export(self) -> None:
        self.export_requested = False

    def set_status(self, msg: str, duration: float, now: float) -> None:
        self.status_message = msg
        self.status_until = now + duration

    def request_quit(self) -> None:
        self.running = False


def _export_report(rows, dns_fn, now: float) -> Path:
    from nettop_dashboard.formatting import format_bytes_total, format_bytes_per_sec
    ts = time.strftime("%Y%m%d-%H%M%S", time.localtime(now))
    path = Path.home() / "Desktop" / f"nettop-report-{ts}.txt"
    lines = [
        f"Nettop Dashboard Report — {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now))}",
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Terminal network dashboard for macOS")
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--rows", type=int, default=0)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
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
    elif char.lower() == "l":
        state.toggle_language()
        _persist_ui_preferences(config, state, config_path)
    elif char.lower() == "r":
        aggregator.reset_session()
    elif char.lower() == "p":
        state.toggle_pause()
    elif char.lower() == "h":
        state.toggle_system_procs()
    elif char.lower() == "e":
        state.request_export()
    elif char.lower() == "q":
        state.request_quit()


def _normalize_theme(theme: str) -> str:
    return theme if theme in THEMES else THEMES[0]


def _normalize_language(language: str) -> str:
    return "en" if language == "en" else "ru"


def _parse_samples(raw_lines: list[str]) -> list[Sample]:
    latest: dict[tuple[str, int], Sample] = {}
    for line in raw_lines:
        parsed = parse_nettop_line(line)
        if parsed is None:
            continue
        key = (parsed.process, parsed.pid)
        latest[key] = Sample(parsed.process, parsed.pid, parsed.rx_bytes, parsed.tx_bytes)
    return list(latest.values())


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
    vpn_monitor = VpnMonitor(hint_name=config.vpn_process_name)
    dns_resolver = DnsResolver()
    dns_resolver.start()
    start_ts = time.monotonic()

    try:
        with NettopCollector(interval=config.refresh_interval) as collector:
            while state.running:
                loop_now = time.monotonic()

                if not state.paused:
                    raw_lines = collector.drain(max_items=512)
                    samples = _parse_samples(raw_lines)
                    aggregator.apply(samples, now=loop_now)

                all_rows = aggregator.rows()

                # Фильтр системных процессов
                if not state.show_system_procs:
                    visible_rows = [r for r in all_rows if r.process not in _SYSTEM_PROCS]
                else:
                    visible_rows = all_rows

                # VPN-монитор
                process_totals = {
                    r.process: (r.session_rx, r.session_tx) for r in all_rows
                }
                vpn_monitor.update(process_totals, now=loop_now)

                total_rx, total_tx, _ = aggregator.totals()
                active_count = sum(1 for r in visible_rows if r.now_bps > 0)

                # Экспорт отчёта
                if state.export_requested:
                    state.clear_export()
                    try:
                        path = _export_report(visible_rows, dns_resolver.get, loop_now)
                        state.set_status(f"{path.name}", 3.0, loop_now)
                    except Exception as e:
                        state.set_status(f"Export error: {e}", 3.0, loop_now)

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
                    status_message=state.status_message,
                    status_until=state.status_until,
                )

                render_screen(
                    stdscr,
                    summary,
                    visible_rows,
                    rows_limit=config.rows_limit,
                    dns_fn=dns_resolver.get,
                    alert_speed_mbps=config.alert_speed_mbps,
                    alert_session_mb=config.alert_session_mb,
                )

                key = stdscr.getch()
                _handle_key(key, state, config, config_path, aggregator, loop_now)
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

    return curses.wrapper(lambda stdscr: run_dashboard(stdscr, config, args.config))


if __name__ == "__main__":
    raise SystemExit(main())
```

**Step 4: Прогнать все тесты**

```bash
python -m pytest -v
```
Ожидание: все PASS (или минимум без регрессий в существующих)

**Step 5: Коммит**

```bash
git add src/nettop_dashboard/main.py tests/test_app_state.py
git commit -m "feat: wire dns resolver, vpn monitor, system filter, export, alerts in main loop"
```

---

## Task 7: Финальная проверка и smoke-тест

**Step 1: Прогнать весь тест-сьют**

```bash
cd /Users/pavel/Desktop/nettop-dashboard/.worktrees/mvp
python -m pytest -v --tb=short
```
Ожидание: все зелёные.

**Step 2: Проверить запуск без sudo (должна быть понятная ошибка)**

```bash
python -m nettop_dashboard.main --help
```

**Step 3: Финальный коммит с тегом**

```bash
git add -A
git commit -m "chore: finalize ui refactor - all tests passing"
```
