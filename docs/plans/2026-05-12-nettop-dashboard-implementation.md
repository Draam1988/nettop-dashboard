# Nettop Dashboard Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a terminal-based macOS network dashboard that shows per-process real-time network usage, session counters, themes, and RU/EN language switching with persisted settings.

**Architecture:** A Python app with four modules: `collector` (reads `nettop` stream), `parser/aggregator` (normalizes rates and tracks session totals), `tui` (curses UI with hotkeys), and `config/i18n` (persistent settings and labels). Tests focus on parser, aggregation, formatting, and config loading/saving.

**Tech Stack:** Python 3.11+, stdlib (`subprocess`, `json`, `curses`, `dataclasses`, `pathlib`, `time`), `pytest` for tests.

---

### Task 1: Project skeleton and CLI entry

**Files:**
- Create: `pyproject.toml`
- Create: `README.md`
- Create: `src/nettop_dashboard/__init__.py`
- Create: `src/nettop_dashboard/main.py`
- Create: `tests/test_cli_smoke.py`

**Step 1: Write the failing test**

```python
from nettop_dashboard.main import build_parser


def test_parser_defaults():
    parser = build_parser()
    args = parser.parse_args([])
    assert args.interval == 1.0
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_cli_smoke.py -v`
Expected: FAIL with module/function not found.

**Step 3: Write minimal implementation**

```python
import argparse


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser()
    p.add_argument("--interval", type=float, default=1.0)
    return p
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_cli_smoke.py -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add pyproject.toml README.md src/nettop_dashboard tests/test_cli_smoke.py
git commit -m "chore: bootstrap project and cli parser"
```

### Task 2: Config persistence (theme/language)

**Files:**
- Create: `src/nettop_dashboard/config.py`
- Create: `tests/test_config.py`
- Modify: `src/nettop_dashboard/main.py`

**Step 1: Write the failing test**

```python
from nettop_dashboard.config import AppConfig


def test_default_language_is_ru(tmp_path):
    cfg = AppConfig.load(tmp_path / "missing.json")
    assert cfg.language == "ru"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_config.py::test_default_language_is_ru -v`
Expected: FAIL with import error.

**Step 3: Write minimal implementation**

```python
from dataclasses import dataclass

@dataclass
class AppConfig:
    theme: str = "retro-green"
    language: str = "ru"
```

Include `load(path)` and `save(path)` with fallback defaults.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_config.py -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add src/nettop_dashboard/config.py src/nettop_dashboard/main.py tests/test_config.py
git commit -m "feat: add persistent config with default ru language"
```

### Task 3: Units and formatting helpers

**Files:**
- Create: `src/nettop_dashboard/formatting.py`
- Create: `tests/test_formatting.py`

**Step 1: Write the failing test**

```python
from nettop_dashboard.formatting import format_bytes_per_sec


def test_format_megabytes_per_sec():
    assert format_bytes_per_sec(1_572_864) == "1.5 MB/s"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_formatting.py -v`
Expected: FAIL with function not defined.

**Step 3: Write minimal implementation**

```python
def format_bytes_per_sec(value: float) -> str:
    ...
```

Also add `format_bytes_total(value: float) -> str` and tiny sparkline helper.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_formatting.py -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add src/nettop_dashboard/formatting.py tests/test_formatting.py
git commit -m "feat: add byte and rate formatting helpers"
```

### Task 4: Nettop parser

**Files:**
- Create: `src/nettop_dashboard/parser.py`
- Create: `tests/fixtures/nettop_sample.txt`
- Create: `tests/test_parser.py`

**Step 1: Write the failing test**

```python
from nettop_dashboard.parser import parse_nettop_line


def test_parse_simple_line():
    row = parse_nettop_line("Codex.1234,12.0K,8.0K")
    assert row.process == "Codex"
    assert row.pid == 1234
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_parser.py -v`
Expected: FAIL.

**Step 3: Write minimal implementation**

Implement robust parsing for expected CSV-like rows and unit conversion (`B`, `K`, `M`, `G`). Ignore malformed lines safely.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_parser.py -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add src/nettop_dashboard/parser.py tests/fixtures/nettop_sample.txt tests/test_parser.py
git commit -m "feat: parse nettop stream rows into process metrics"
```

### Task 5: Aggregator and session counters

**Files:**
- Create: `src/nettop_dashboard/aggregator.py`
- Create: `tests/test_aggregator.py`

**Step 1: Write the failing test**

```python
from nettop_dashboard.aggregator import Aggregator, Sample


def test_session_counters_accumulate():
    ag = Aggregator(ttl_seconds=10)
    ag.apply([Sample("Codex", 100, 1000, 2000)], now=1.0)
    ag.apply([Sample("Codex", 100, 2000, 1000)], now=2.0)
    rows = ag.rows()
    assert rows[0].session_total > 0
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_aggregator.py -v`
Expected: FAIL.

**Step 3: Write minimal implementation**

Track per `(process,pid)` state, rolling trend history, totals RX/TX, sort keys, TTL cleanup.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_aggregator.py -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add src/nettop_dashboard/aggregator.py tests/test_aggregator.py
git commit -m "feat: add process aggregator with session totals and trend"
```

### Task 6: Collector process runner

**Files:**
- Create: `src/nettop_dashboard/collector.py`
- Create: `tests/test_collector.py`

**Step 1: Write the failing test**

```python
from nettop_dashboard.collector import build_nettop_command


def test_collector_uses_sudo():
    cmd = build_nettop_command(interval=1.0)
    assert cmd[0] == "sudo"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_collector.py -v`
Expected: FAIL.

**Step 3: Write minimal implementation**

Provide command builder and iterator wrapper around subprocess stdout lines.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_collector.py -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add src/nettop_dashboard/collector.py tests/test_collector.py
git commit -m "feat: add nettop collector command and stream reader"
```

### Task 7: Localization dictionary (RU/EN)

**Files:**
- Create: `src/nettop_dashboard/i18n.py`
- Create: `tests/test_i18n.py`

**Step 1: Write the failing test**

```python
from nettop_dashboard.i18n import t


def test_ru_header_translation():
    assert t("ru", "col_process") == "Процесс"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_i18n.py -v`
Expected: FAIL.

**Step 3: Write minimal implementation**

Implement static dictionary for RU/EN keys with fallback to EN.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_i18n.py -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add src/nettop_dashboard/i18n.py tests/test_i18n.py
git commit -m "feat: add ru/en localization labels"
```

### Task 8: Curses dashboard rendering

**Files:**
- Create: `src/nettop_dashboard/tui.py`
- Create: `tests/test_tui_viewmodel.py`

**Step 1: Write the failing test**

```python
from nettop_dashboard.tui import build_header_text


def test_header_contains_language_tag():
    text = build_header_text(total_rx=0, total_tx=0, uptime=5, theme="retro-green", language="ru")
    assert "Язык" in text
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_tui_viewmodel.py -v`
Expected: FAIL.

**Step 3: Write minimal implementation**

Implement curses drawing and pure helper functions for header/table/footer text lines. Add theme palettes and keybindings.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_tui_viewmodel.py -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add src/nettop_dashboard/tui.py tests/test_tui_viewmodel.py
git commit -m "feat: render interactive curses dashboard with themes"
```

### Task 9: Wire app runtime and hotkeys

**Files:**
- Modify: `src/nettop_dashboard/main.py`
- Create: `tests/test_app_state.py`

**Step 1: Write the failing test**

```python
from nettop_dashboard.main import AppState


def test_language_toggle_ru_to_en():
    state = AppState(language="ru")
    state.toggle_language()
    assert state.language == "en"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_app_state.py -v`
Expected: FAIL.

**Step 3: Write minimal implementation**

Add runtime state transitions for `1/2/3`, `l`, `s`, `r`, `p`, `q`; persist changed config.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_app_state.py -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add src/nettop_dashboard/main.py tests/test_app_state.py
git commit -m "feat: wire app loop hotkeys and config persistence"
```

### Task 10: End-to-end smoke and run docs

**Files:**
- Modify: `README.md`
- Create: `scripts/run.sh`
- Create: `tests/test_smoke_help.py`

**Step 1: Write the failing test**

```python
import subprocess


def test_help_command_works():
    out = subprocess.check_output(["python", "-m", "nettop_dashboard.main", "--help"], text=True)
    assert "interval" in out
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_smoke_help.py -v`
Expected: FAIL.

**Step 3: Write minimal implementation**

Ensure module entrypoint works and README includes exact run commands:
- `python -m nettop_dashboard.main --help`
- `sudo python -m nettop_dashboard.main`

**Step 4: Run test to verify it passes**

Run: `pytest -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add README.md scripts/run.sh tests/test_smoke_help.py
git commit -m "docs: add run instructions and smoke coverage"
```
