from nettop_dashboard.aggregator import Aggregator, Sample


def test_session_counters_accumulate():
    ag = Aggregator(ttl_seconds=10)
    ag.apply([Sample("Codex", 100, 1000, 2000)], now=1.0)
    ag.apply([Sample("Codex", 100, 2000, 1000)], now=2.0)
    rows = ag.rows()
    assert rows
    assert rows[0].session_total > 0


def test_ttl_cleanup_removes_stale_processes():
    ag = Aggregator(ttl_seconds=1)
    ag.apply([Sample("Codex", 100, 1000, 1000)], now=1.0)
    ag.apply([], now=3.5)
    assert ag.rows() == []
