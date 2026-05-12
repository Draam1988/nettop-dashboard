from nettop_dashboard.collector import NettopCollector, build_nettop_command


def test_collector_uses_sudo():
    cmd = build_nettop_command(interval=1.0)
    assert cmd[0] == "sudo"
    assert "nettop" in cmd


def test_drain_returns_empty_without_data():
    collector = NettopCollector(interval=1.0)
    assert collector.drain(max_items=10) == []
