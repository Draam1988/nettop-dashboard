from nettop_dashboard.tui import build_header_text


def test_header_contains_language_tag():
    text = build_header_text(total_rx=0, total_tx=0, uptime=5, theme="retro-green", language="ru")
    assert "Язык" in text
