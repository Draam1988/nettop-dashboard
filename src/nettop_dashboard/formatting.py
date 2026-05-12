from __future__ import annotations


_UNITS = [(1024**3, "GB"), (1024**2, "MB"), (1024, "KB")]
_BLOCKS = "▁▂▃▄▅▆▇█"


def _format_binary(value: float, suffix: str) -> str:
    value = max(0.0, float(value))
    for factor, unit in _UNITS:
        if value >= factor:
            return f"{value / factor:.1f} {unit}{suffix}"
    return f"{value:.0f} B{suffix}"


def format_bytes_per_sec(value: float) -> str:
    return _format_binary(value, "/s")


def format_bytes_total(value: float) -> str:
    return _format_binary(value, "")


def sparkline(values: list[float], width: int = 10) -> str:
    if width <= 0:
        return ""

    if not values:
        return _BLOCKS[0] * width

    data = values[-width:]
    if len(data) < width:
        data = [0.0] * (width - len(data)) + data

    highest = max(data)
    if highest <= 0:
        return _BLOCKS[0] * width

    steps = len(_BLOCKS) - 1
    chars: list[str] = []
    for value in data:
        idx = int(round((value / highest) * steps)) if highest > 0 else 0
        idx = min(max(idx, 0), steps)
        chars.append(_BLOCKS[idx])

    return "".join(chars)
