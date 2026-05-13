from pathlib import Path

from nettop_dashboard.parser import parse_nettop_line


def test_parse_simple_line():
    row = parse_nettop_line("Codex.1234,12.0K,8.0K")
    assert row is not None
    assert row.process == "Codex"
    assert row.pid == 1234
    assert row.rx_bytes == 12 * 1024
    assert row.tx_bytes == 8 * 1024


def test_parse_units_and_malformed_lines():
    fixture = Path("tests/fixtures/nettop_sample.txt")
    lines = fixture.read_text(encoding="utf-8").splitlines()
    parsed = [parse_nettop_line(line) for line in lines]

    assert parsed[1] is not None
    assert parsed[1].rx_bytes == int(1.5 * 1024 * 1024)
    assert parsed[1].tx_bytes == int(2.0 * 1024 * 1024)
    assert parsed[2] is not None
    assert parsed[2].rx_bytes == 512
    assert parsed[3] is None
