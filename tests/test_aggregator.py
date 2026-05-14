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




def test_vpn_reconnect_inherits_session_counters():
    """When a VPN process restarts with a new PID, session counters should be
    inherited from the silent predecessor instead of starting from zero."""
    ag = Aggregator(ttl_seconds=60)

    # VPN connects with pid=100, accumulates traffic
    ag.apply([Sample("Tunnel", 100, 0, 0)], now=1.0)
    ag.apply([Sample("Tunnel", 100, 5000, 2000)], now=2.0)
    rows = ag.rows()
    assert len(rows) == 1
    assert rows[0].pid == 100
    assert rows[0].session_rx == 5000
    assert rows[0].session_tx == 2000

    # Internet drops — Tunnel disappears from nettop output (rates go to 0 after stale timeout)
    ag.apply([], now=5.0)  # 3s after last_seen=2.0, past rate_stale_seconds=2.5
    assert ag.rows()[0].down_bps == 0.0

    # VPN reconnects with a new PID=200
    ag.apply([Sample("Tunnel", 200, 0, 0)], now=10.0)
    ag.apply([Sample("Tunnel", 200, 1000, 500)], now=11.0)

    rows = ag.rows()
    # Must be exactly one row (old pid=100 entry absorbed)
    assert len(rows) == 1
    row = rows[0]
    assert row.pid == 200
    # Inherited 5000+2000 from old session plus new 1000+500
    assert row.session_rx == 6000
    assert row.session_tx == 2500
