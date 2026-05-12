import argparse
from pathlib import Path

from nettop_dashboard.config import AppConfig

DEFAULT_CONFIG_PATH = Path.home() / ".nettop-dashboard" / "config.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Terminal network dashboard for macOS")
    parser.add_argument("--interval", type=float, default=1.0, help="Refresh interval in seconds")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH, help="Config file path")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    config = AppConfig.load(args.config)
    if args.interval != 1.0:
        config.refresh_interval = args.interval
        config.save(args.config)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
