from __future__ import annotations


_UNITS = [(1024**3, "GB"), (1024**2, "MB"), (1024, "KB")]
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
