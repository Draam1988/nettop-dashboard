import json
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


# --- New field default values ---

def test_default_alert_speed_mbps():
    cfg = AppConfig()
    assert cfg.alert_speed_mbps == 1.0


def test_default_alert_session_mb():
    cfg = AppConfig()
    assert cfg.alert_session_mb == 100.0


def test_default_show_system_procs():
    cfg = AppConfig()
    assert cfg.show_system_procs is False


def test_default_vpn_process_name():
    cfg = AppConfig()
    assert cfg.vpn_process_name == ""


# --- load() reads new fields ---

def test_load_reads_alert_speed_mbps(tmp_path: Path):
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"alert_speed_mbps": 5.5}), encoding="utf-8")
    cfg = AppConfig.load(config_path)
    assert cfg.alert_speed_mbps == 5.5


def test_load_reads_alert_session_mb(tmp_path: Path):
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"alert_session_mb": 250.0}), encoding="utf-8")
    cfg = AppConfig.load(config_path)
    assert cfg.alert_session_mb == 250.0


def test_load_reads_show_system_procs(tmp_path: Path):
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"show_system_procs": True}), encoding="utf-8")
    cfg = AppConfig.load(config_path)
    assert cfg.show_system_procs is True


def test_load_reads_vpn_process_name(tmp_path: Path):
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"vpn_process_name": "vpnd"}), encoding="utf-8")
    cfg = AppConfig.load(config_path)
    assert cfg.vpn_process_name == "vpnd"


# --- save() writes new fields ---

def test_save_writes_new_fields(tmp_path: Path):
    config_path = tmp_path / "config.json"
    cfg = AppConfig(alert_speed_mbps=3.0, alert_session_mb=50.0, show_system_procs=True, vpn_process_name="myvpn")
    cfg.save(config_path)
    payload = json.loads(config_path.read_text(encoding="utf-8"))
    assert payload["alert_speed_mbps"] == 3.0
    assert payload["alert_session_mb"] == 50.0
    assert payload["show_system_procs"] is True
    assert payload["vpn_process_name"] == "myvpn"


# --- Unknown fields in JSON don't crash ---

def test_load_unknown_fields_ignored(tmp_path: Path):
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"unknown_key": "value", "another": 42}), encoding="utf-8")
    cfg = AppConfig.load(config_path)
    # Should return defaults without crashing
    assert cfg.theme == "retro-green"
    assert cfg.language == "ru"
