#!/usr/bin/env python3
"""Start the Cerebro backend and frontend together, with one command.

    python dev.py

Runs the backend (`uv run cerebro-api`, http://127.0.0.1:8000) and the frontend
(`npm run dev`, http://localhost:3000) side by side, prefixes each service's logs,
and shuts both down cleanly on Ctrl+C. Cross-platform (Windows / macOS / Linux),
no extra dependencies — just Python 3, plus the tools each side already needs
(`uv` for the backend, Node/`npm` for the frontend).
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IS_WIN = os.name == "nt"


def _c(code: str) -> str:
    """ANSI color, disabled when output isn't a terminal."""
    return code if sys.stdout.isatty() else ""


RESET, DIM = _c("\033[0m"), _c("\033[2m")
BLUE, AMBER, RED, GREEN = _c("\033[38;5;69m"), _c("\033[38;5;178m"), _c("\033[38;5;167m"), _c("\033[38;5;36m")

SERVICES = [
    {"name": "backend", "color": BLUE, "cwd": ROOT / "backend", "cmd": ["uv", "run", "cerebro-api"]},
    {"name": "web", "color": AMBER, "cwd": ROOT / "frontend", "cmd": ["npm", "run", "dev"]},
]

_procs: list[subprocess.Popen[str]] = []
_stopping = False


def _spawn(cmd: list[str], cwd: Path) -> subprocess.Popen[str]:
    kwargs: dict[str, object] = {
        "cwd": str(cwd),
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "bufsize": 1,
        "universal_newlines": True,
    }
    if IS_WIN:
        # cmd /c resolves .cmd shims (npm.cmd); a new process group lets us kill the tree.
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
        return subprocess.Popen(["cmd", "/c", *cmd], **kwargs)  # type: ignore[arg-type]
    kwargs["start_new_session"] = True  # own process group, so we can signal the whole tree
    return subprocess.Popen(cmd, **kwargs)  # type: ignore[arg-type]


def _pump(proc: subprocess.Popen[str], name: str, color: str) -> None:
    prefix = f"{color}{name:>7} │{RESET} "
    if proc.stdout is None:
        return
    for line in proc.stdout:
        sys.stdout.write(prefix + line.rstrip("\n") + "\n")
        sys.stdout.flush()


def _shutdown(*_: object) -> None:
    global _stopping
    if _stopping:
        return
    _stopping = True
    print(f"\n{DIM}Stopping backend + frontend…{RESET}")
    for proc in _procs:
        if proc.poll() is not None:
            continue
        try:
            if IS_WIN:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
            else:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except Exception:
            pass
    sys.exit(0)


def main() -> None:
    for service in SERVICES:
        cwd = service["cwd"]
        if not isinstance(cwd, Path) or not cwd.exists():
            print(f"{RED}Cannot find {cwd}. Run this from the project root.{RESET}", file=sys.stderr)
            sys.exit(1)

    print(f"{GREEN}Cerebro{RESET} {DIM}· backend http://127.0.0.1:8000 · web http://localhost:3000 · Ctrl+C stops both{RESET}\n")

    for service in SERVICES:
        proc = _spawn(service["cmd"], service["cwd"])  # type: ignore[arg-type]
        _procs.append(proc)
        threading.Thread(target=_pump, args=(proc, service["name"], service["color"]), daemon=True).start()

    signal.signal(signal.SIGINT, _shutdown)
    if not IS_WIN:
        signal.signal(signal.SIGTERM, _shutdown)

    # If either service exits on its own, take the other down too so nothing is left half-running.
    while True:
        for service, proc in zip(SERVICES, _procs, strict=True):
            code = proc.poll()
            if code is not None:
                print(f"{RED}{service['name']} exited (code {code}) — stopping the other service.{RESET}")
                _shutdown()
        time.sleep(0.5)


if __name__ == "__main__":
    main()
