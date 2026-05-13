from nettop_dashboard.main import AppState


def test_language_toggle_ru_to_en():
    state = AppState(language="ru")
    state.toggle_language()
    assert state.language == "en"


def test_theme_switch_and_sort_cycle():
    state = AppState(language="ru")
    state.set_theme_from_key("2")
    assert state.theme == "amber"


def test_pause_and_quit_flags():
    state = AppState(language="ru")
    state.toggle_pause()
    assert state.paused is True
    state.request_quit()
    assert state.running is False


def test_toggle_system_procs():
    state = AppState(language="ru", show_system_procs=False)
    state.toggle_system_procs()
    assert state.show_system_procs is True
    state.toggle_system_procs()
    assert state.show_system_procs is False


def test_request_and_clear_export():
    state = AppState(language="ru")
    assert not state.export_requested
    state.request_export()
    assert state.export_requested
    state.clear_export()
    assert not state.export_requested


def test_set_status():
    state = AppState(language="ru")
    state.set_status("test msg", 3.0, 100.0)
    assert state.status_message == "test msg"
    assert state.status_until == 103.0
