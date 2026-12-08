"""Automatic Uvicorn backend process manager for the Streamlit frontend."""

from __future__ import annotations

import atexit
import os
import subprocess
import sys
import threading
import time
from typing import Optional

import httpx

from utils.config import BASE_DIR, get_backend_host, get_backend_port, get_backend_url

_LOCK = threading.Lock()
_BACKEND_PROC: Optional[subprocess.Popen[bytes]] = None
_ATEXIT_REGISTERED = False


def is_backend_healthy(base_url: str, timeout: float = 0.8) -> bool:
    """Return True if the FastAPI backend responds 200 OK on /health."""
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.get(f"{base_url}/health")
            return resp.status_code == 200 and resp.json().get("status") == "ok"
    except Exception:
        return False


def _stop_backend_process() -> None:
    global _BACKEND_PROC
    proc = _BACKEND_PROC
    if proc is not None and proc.poll() is None:
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
    _BACKEND_PROC = None


def ensure_backend_running(timeout_seconds: float = 12.0) -> str:
    """Ensure the Uvicorn FastAPI backend is running, starting it automatically if needed."""
    global _BACKEND_PROC, _ATEXIT_REGISTERED

    base_url = get_backend_url()
    if is_backend_healthy(base_url):
        return base_url

    with _LOCK:
        if is_backend_healthy(base_url):
            return base_url

        # Only auto-spawn if targeting localhost / 127.0.0.1 and no external URL override was set
        if _BACKEND_PROC is None or _BACKEND_PROC.poll() is not None:
            host = get_backend_host()
            port = get_backend_port()
            cmd = [
                sys.executable,
                "-m",
                "uvicorn",
                "api.main:app",
                "--host",
                host,
                "--port",
                str(port),
                "--log-level",
                "warning",
            ]
            env = os.environ.copy()
            env.setdefault("PYTHONUNBUFFERED", "1")
            _BACKEND_PROC = subprocess.Popen(
                cmd,
                cwd=str(BASE_DIR),
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if not _ATEXIT_REGISTERED:
                atexit.register(_stop_backend_process)
                _ATEXIT_REGISTERED = True

    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if is_backend_healthy(base_url):
            return base_url
        if _BACKEND_PROC is not None and _BACKEND_PROC.poll() is not None:
            raise RuntimeError(
                f"Uvicorn backend exited unexpectedly with code {_BACKEND_PROC.returncode}."
            )
        time.sleep(0.25)

    raise RuntimeError(f"Timed out waiting for Uvicorn backend at {base_url}.")
