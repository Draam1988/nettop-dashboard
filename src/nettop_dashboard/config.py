from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class AppConfig:
    theme: str = "retro-green"
    language: str = "ru"
    refresh_interval: float = 1.0
    rows_limit: int = 20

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
            rows_limit=int(payload.get("rows_limit", 20)),
        )

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "theme": self.theme,
            "language": self.language,
            "refresh_interval": self.refresh_interval,
            "rows_limit": self.rows_limit,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
