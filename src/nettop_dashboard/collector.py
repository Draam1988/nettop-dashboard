from __future__ import annotations

from collections.abc import Iterator
from queue import Empty, Queue
import subprocess
import threading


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
    def __init__(self, interval: float = 1.0, max_queue_size: int = 4096) -> None:
        self.interval = interval
        self._proc: subprocess.Popen[str] | None = None
        self._queue: Queue[str] = Queue(maxsize=max_queue_size)
        self._reader_thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    def start(self) -> None:
        if self._proc is not None:
            return

        self._stop_event.clear()
        self._proc = subprocess.Popen(
            build_nettop_command(self.interval),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        self._reader_thread = threading.Thread(target=self._read_stdout, name="nettop-reader", daemon=True)
        self._reader_thread.start()

    def _read_stdout(self) -> None:
        if self._proc is None or self._proc.stdout is None:
            return

        for raw_line in self._proc.stdout:
            if self._stop_event.is_set():
                break
            line = raw_line.strip()
            if not line:
                continue
            try:
                self._queue.put_nowait(line)
            except Exception:
                # Drop oldest signal by skipping new entry when queue is full.
                continue

    def lines(self) -> Iterator[str]:
        self.start()
        while not self._stop_event.is_set():
            try:
                yield self._queue.get(timeout=0.2)
            except Empty:
                if self._proc is not None and self._proc.poll() is not None:
                    break

    def drain(self, max_items: int = 256) -> list[str]:
        items: list[str] = []
        count = max(0, int(max_items))
        for _ in range(count):
            try:
                items.append(self._queue.get_nowait())
            except Empty:
                break
        return items

    def stop(self) -> None:
        self._stop_event.set()
        if self._proc is not None:
            self._proc.terminate()
            self._proc = None
        if self._reader_thread is not None:
            self._reader_thread.join(timeout=0.5)
            self._reader_thread = None

    def __enter__(self) -> "NettopCollector":
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.stop()
