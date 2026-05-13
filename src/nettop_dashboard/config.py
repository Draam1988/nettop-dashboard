from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class AppConfig:
    theme: str = "retro-green"
    language: str = "ru"
    refresh_interval: float = 1.0
    rows_limit: int = 0
    alert_speed_mbps: float = 1.0
    alert_session_mb: float = 100.0
    show_system_procs: bool = False
    vpn_process_name: str = ""

    @classmethod
    def load(cls, path: Path) -> "AppConfig":
        if not path.exists():
            return cls()

        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return cls()

        return cls(
            theme=str(payload.get("theme", "retro-green")),
            language=str(payload.get("language", "ru")),
            refresh_interval=float(payload.get("refresh_interval", 1.0)),
            rows_limit=int(payload.get("rows_limit", 0)),
            alert_speed_mbps=float(payload.get("alert_speed_mbps", 1.0)),
            alert_session_mb=float(payload.get("alert_session_mb", 100.0)),
            show_system_procs=bool(payload.get("show_system_procs", False)),
            vpn_process_name=str(payload.get("vpn_process_name", "")),
        )

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "theme": self.theme,
            "language": self.language,
            "refresh_interval": self.refresh_interval,
            "rows_limit": self.rows_limit,
            "alert_speed_mbps": self.alert_speed_mbps,
            "alert_session_mb": self.alert_session_mb,
            "show_system_procs": self.show_system_procs,
            "vpn_process_name": self.vpn_process_name,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
