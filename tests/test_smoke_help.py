import os
import subprocess
import sys
from pathlib import Path


def test_help_command_works():
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    env["PYTHONPATH"] = str(root / "src")
    out = subprocess.check_output(
        [sys.executable, "-m", "nettop_dashboard.main", "--help"],
        text=True,
        env=env,
        cwd=root,
    )
    assert "interval" in out
