from nettop_dashboard.main import _parse_samples


def test_parse_samples_keeps_latest_process_snapshot_per_tick():
    raw = [
        "Codex.100,1000,2000",
        "Codex.100,1500,3000",
        "Telegram.200,300,600",
    ]
    samples = _parse_samples(raw)

    assert len(samples) == 2
    by_key = {(s.process, s.pid): s for s in samples}
    assert by_key[("Codex", 100)].rx_bytes == 1500
    assert by_key[("Codex", 100)].tx_bytes == 3000
