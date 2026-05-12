from nettop_dashboard.i18n import t


def test_ru_header_translation():
    assert t("ru", "col_process") == "Процесс"


def test_fallback_to_en_for_unknown_language():
    assert t("xx", "col_process") == "Process"
