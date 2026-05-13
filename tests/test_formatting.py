from nettop_dashboard.formatting import (
    format_bytes_per_sec,
    format_bytes_total,
)


def test_format_megabytes_per_sec():
    assert format_bytes_per_sec(1_572_864) == "1.5 MB/s"


def test_format_total_bytes():
    assert format_bytes_total(2048) == "2.0 KB"
