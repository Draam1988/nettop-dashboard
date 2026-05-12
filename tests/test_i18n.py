from nettop_dashboard.i18n import t


def test_ru_header_translation():
    assert t("ru", "col_process") == "Процесс"


def test_fallback_to_en_for_unknown_language():
    assert t("xx", "col_process") == "Process"


def test_new_column_keys_exist_in_both_languages():
    new_col_keys = ["col_dns", "col_incoming", "col_outgoing", "col_total"]
    for key in new_col_keys:
        assert t("en", key) != key, f"Missing en key: {key}"
        assert t("ru", key) != key, f"Missing ru key: {key}"


def test_vpn_status_keys_exist_in_both_languages():
    vpn_keys = [
        "vpn_absent",
        "vpn_detected",
        "vpn_active",
        "vpn_disconnected",
        "vpn_coverage",
        "vpn_leak",
        "vpn_session",
    ]
    for key in vpn_keys:
        assert t("en", key) != key, f"Missing en key: {key}"
        assert t("ru", key) != key, f"Missing ru key: {key}"


def test_new_header_keys():
    assert t("en", "active_procs") == "Active"
    assert t("ru", "active_procs") == "Активных"
    assert t("en", "uptime") == "Uptime"
    assert t("ru", "uptime") == "Сессия"


def test_new_footer_status_keys():
    assert t("en", "sys_hidden") == "sys:hidden"
    assert t("en", "sys_shown") == "sys:shown"
    assert t("en", "exported") == "Exported"
    assert t("ru", "sys_hidden") == "сис:скрыты"
    assert t("ru", "sys_shown") == "сис:видны"
    assert t("ru", "exported") == "Экспорт"


def test_unknown_key_returns_key_itself():
    assert t("en", "nonexistent_key_xyz") == "nonexistent_key_xyz"
    assert t("ru", "nonexistent_key_xyz") == "nonexistent_key_xyz"
