from nettop_dashboard.collector import build_nettop_command


def test_collector_uses_sudo():
    cmd = build_nettop_command(interval=1.0)
    assert cmd[0] == "sudo"
    assert "nettop" in cmd
