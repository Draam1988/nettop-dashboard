from __future__ import annotations

from collections.abc import Iterator
import subprocess


def build_nettop_command(interval: float = 1.0) -> list[str]:
    interval_arg = f"{max(interval, 0.1):.1f}"
    return [
        "sudo",
        "nettop",
        "-P",
        "-L",
        "0",
        "-n",
        "-s",
        interval_arg,
        "-J",
        "bytes_in,bytes_out",
    ]


class NettopCollector:
    def __init__(self, interval: float = 1.0) -> None:
        self.interval = interval
        self._proc: subprocess.Popen[str] | None = None

    def start(self) -> None:
        if self._proc is not None:
            return

        self._proc = subprocess.Popen(
            build_nettop_command(self.interval),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )

    def lines(self) -> Iterator[str]:
        self.start()
        assert self._proc is not None
        assert self._proc.stdout is not None

        for line in self._proc.stdout:
            line = line.strip()
            if line:
                yield line

    def stop(self) -> None:
        if self._proc is None:
            return
        self._proc.terminate()
        self._proc = None

    def __enter__(self) -> "NettopCollector":
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.stop()
