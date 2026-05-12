from nettop_dashboard.main import AppState


def test_language_toggle_ru_to_en():
    state = AppState(language="ru")
    state.toggle_language()
    assert state.language == "en"


def test_theme_switch_and_sort_cycle():
    state = AppState(language="ru")
    state.set_theme_from_key("2")
    assert state.theme == "amber"

    before = state.sort_by
    state.cycle_sort()
    assert state.sort_by != before


def test_pause_and_quit_flags():
    state = AppState(language="ru")
    state.toggle_pause()
    assert state.paused is True
    state.request_quit()
    assert state.running is False
