from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(slots=True)
class ParsedRow:
    process: str
    pid: int
    rx_bytes: int
    tx_bytes: int


_UNIT_FACTORS = {
    "B": 1,
    "K": 1024,
    "M": 1024**2,
    "G": 1024**3,
}

_VALUE_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([BKMGbkmg]?)\s*(?:/s)?\s*$")


def _parse_rate_to_bytes(token: str) -> int:
    match = _VALUE_RE.match(token)
    if not match:
        raise ValueError(f"Invalid rate token: {token}")

    value = float(match.group(1))
    unit = match.group(2).upper() or "B"
    factor = _UNIT_FACTORS[unit]
    return int(value * factor)


def parse_nettop_line(line: str) -> ParsedRow | None:
    parts = [p.strip() for p in line.split(",")]
    if len(parts) < 3:
        return None

    proc_pid = parts[0]
    if "." not in proc_pid:
        return None

    process, pid_raw = proc_pid.rsplit(".", 1)
    if not process:
        return None

    try:
        pid = int(pid_raw)
        rx = _parse_rate_to_bytes(parts[1])
        tx = _parse_rate_to_bytes(parts[2])
    except (ValueError, KeyError):
        return None

    return ParsedRow(process=process, pid=pid, rx_bytes=rx, tx_bytes=tx)
