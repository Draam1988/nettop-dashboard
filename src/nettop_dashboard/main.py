import argparse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Terminal network dashboard for macOS")
    parser.add_argument("--interval", type=float, default=1.0, help="Refresh interval in seconds")
    return parser


def main() -> int:
    parser = build_parser()
    parser.parse_args()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
