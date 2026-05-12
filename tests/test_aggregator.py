from nettop_dashboard.aggregator import Aggregator, Sample


def test_session_counters_accumulate():
    ag = Aggregator(ttl_seconds=10)
    ag.apply([Sample("Codex", 100, 1000, 2000)], now=1.0)
    ag.apply([Sample("Codex", 100, 2500, 1000)], now=2.0)
    rows = ag.rows()
    assert rows
    assert rows[0].session_total > 0


def test_ttl_cleanup_removes_stale_processes():
    ag = Aggregator(ttl_seconds=1)
    ag.apply([Sample("Codex", 100, 1000, 1000)], now=1.0)
    ag.apply([], now=3.5)
    assert ag.rows() == []


def test_rates_are_not_zeroed_on_single_missing_tick():
    ag = Aggregator(ttl_seconds=10)
    ag.apply([Sample("Codex", 100, 1000, 1000)], now=1.0)
    ag.apply([Sample("Codex", 100, 2500, 1000)], now=2.0)
    before = ag.rows()[0]
    assert before.now_bps > 0

    # Missing one snapshot should not instantly zero out the rate.
    ag.apply([], now=2.5)
    after = ag.rows()[0]
    assert after.now_bps > 0


def test_rows_show_only_processes_with_min_1kb_session():
    ag = Aggregator(ttl_seconds=10)
    ag.apply([Sample("Small", 101, 1000, 1000)], now=1.0)
    ag.apply([Sample("Small", 101, 1400, 1200)], now=2.0)  # +600 B total
    assert ag.rows() == []

    ag.apply([Sample("Small", 101, 2000, 2100)], now=3.0)  # +1500 B total overall
    rows = ag.rows()
    assert rows
    assert rows[0].session_total >= 1024


def test_above_1kb_process_stays_in_list_after_silence():
    ag = Aggregator(ttl_seconds=1)
    ag.apply([Sample("Codex", 100, 1000, 1000)], now=1.0)
    ag.apply([Sample("Codex", 100, 3000, 2000)], now=2.0)  # +3000 B total
    assert ag.rows()

    ag.apply([], now=10.0)
    rows = ag.rows()
    assert rows
    assert rows[0].session_total >= 1024


def test_tunnel_totals_detects_tunnel_like_processes():
    ag = Aggregator(ttl_seconds=10)
    ag.apply(
        [
            Sample("Tunnel", 100, 1000, 1000),
            Sample("Telegram", 101, 1000, 1000),
        ],
        now=1.0,
    )
    ag.apply(
        [
            Sample("Tunnel", 100, 6000, 4000),  # +8000 bytes total
            Sample("Telegram", 101, 3000, 2000),  # +3000 bytes total
        ],
        now=2.0,
    )
    _rx, _tx, total = ag.tunnel_totals()
    assert total == 8000
