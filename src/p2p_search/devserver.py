"""Reinicia o servidor visual quando o código Python ou os cenários mudam."""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def source_stamp() -> tuple[tuple[str, int, int], ...]:
    files = sorted((ROOT / "src").rglob("*.py"))
    files += sorted((ROOT / "cenarios").rglob("*.json"))
    stamp = []
    for path in files:
        try:
            metadata = path.stat()
        except FileNotFoundError:
            continue
        stamp.append((str(path.relative_to(ROOT)), metadata.st_mtime_ns, metadata.st_size))
    return tuple(stamp)


def _stop(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def serve_reloading(port: int) -> int:
    if not 1 <= port <= 65535:
        raise ValueError("A porta deve estar entre 1 e 65535.")
    command = [sys.executable, "-m", "p2p_search", "visualizar", "--porta", str(port), "--sem-reload"]
    observed = source_stamp()
    process = subprocess.Popen(command)
    pending_reload = False
    changed_at = 0.0
    print("Recarga automática ativa para Python e cenários. Ctrl+C para encerrar.", flush=True)
    try:
        while True:
            time.sleep(0.35)
            current = source_stamp()
            if current != observed:
                observed = current
                changed_at = time.monotonic()
                pending_reload = True
            if pending_reload and time.monotonic() - changed_at >= 0.7:
                print("\nCódigo alterado: reiniciando o servidor e os caches. Recarregue a página.", flush=True)
                _stop(process)
                process = subprocess.Popen(command)
                pending_reload = False
            if process.poll() is not None and not pending_reload:
                return process.returncode
    except KeyboardInterrupt:
        return 0
    finally:
        _stop(process)
