from pathlib import Path

from nettop_dashboard.config import AppConfig


def test_default_language_is_ru(tmp_path: Path):
    cfg = AppConfig.load(tmp_path / "missing.json")
    assert cfg.language == "ru"


def test_save_and_load_roundtrip(tmp_path: Path):
    config_path = tmp_path / "config.json"
    cfg = AppConfig(theme="amber", language="en", refresh_interval=2.0, rows_limit=30)
    cfg.save(config_path)

    loaded = AppConfig.load(config_path)
    assert loaded == cfg
