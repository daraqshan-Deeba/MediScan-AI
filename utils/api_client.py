"""HTTP client used by Streamlit pages to talk to the auto-started FastAPI backend."""

from __future__ import annotations

from typing import Any, Optional

import httpx

from utils.backend_launcher import ensure_backend_running


class BackendAPIError(RuntimeError):
    """User-friendly error raised when the backend returns an HTTP or connection error."""


def _request(
    method: str,
    path: str,
    *,
    timeout: float = 30.0,
    **kwargs: Any,
) -> httpx.Response:
    base_url = ensure_backend_running()
    try:
        with httpx.Client(base_url=base_url, timeout=timeout) as client:
            resp = client.request(method, path, **kwargs)
    except Exception as exc:
        raise BackendAPIError(f"Could not reach MediScan backend ({type(exc).__name__}).") from exc

    if resp.status_code >= 400:
        detail = None
        try:
            detail = resp.json().get("detail")
        except Exception:
            pass
        raise BackendAPIError(detail or f"Backend returned status {resp.status_code}.")
    return resp


def health_check() -> dict[str, str]:
    return _request("GET", "/health", timeout=5.0).json()


def scan_medicine_api(
    *,
    filename: str,
    raw_bytes: bytes,
    language: str,
    skip_quality_gate: bool,
    prefer_online_lookup: bool,
) -> dict[str, Any]:
    return _request(
        "POST",
        "/scan",
        timeout=90.0,
        files={"file": (filename, raw_bytes, "application/octet-stream")},
        data={
            "language": language,
            "skip_quality_gate": str(skip_quality_gate).lower(),
            "prefer_online_lookup": str(prefer_online_lookup).lower(),
        },
    ).json()


def list_cabinet_api(search: str = "") -> list[dict[str, Any]]:
    params = {"search": search} if search else {}
    return _request("GET", "/cabinet", params=params).json()


def save_medicine_api(payload: dict[str, Any]) -> dict[str, Any]:
    return _request("POST", "/cabinet", json=payload).json()


def delete_medicine_api(medicine_id: int) -> dict[str, bool]:
    return _request("DELETE", f"/cabinet/{medicine_id}").json()


def check_interactions_api(
    medicine_ids: list[int],
    use_lookup_fallback: bool = True,
) -> list[dict[str, Any]]:
    return _request(
        "POST",
        "/interactions",
        json={"medicine_ids": medicine_ids, "use_lookup_fallback": use_lookup_fallback},
    ).json()


def list_reminders_api() -> list[dict[str, Any]]:
    return _request("GET", "/reminders").json()


def create_reminder_api(payload: dict[str, Any]) -> dict[str, Any]:
    return _request("POST", "/reminders", json=payload).json()


def toggle_reminder_api(reminder_id: int, active: bool) -> dict[str, bool]:
    return _request("PATCH", f"/reminders/{reminder_id}", json={"active": active}).json()


def delete_reminder_api(reminder_id: int) -> dict[str, bool]:
    return _request("DELETE", f"/reminders/{reminder_id}").json()


def get_chat_history_api(medicine_id: int) -> list[dict[str, Any]]:
    return _request("GET", f"/chat/{medicine_id}").json()


def chat_followup_api(payload: dict[str, Any]) -> dict[str, Any]:
    return _request("POST", "/chat", timeout=60.0, json=payload).json()


def get_settings_api() -> dict[str, Any]:
    return _request("GET", "/settings").json()


def update_settings_api(
    *,
    language: Optional[str] = None,
    notification_channel: Optional[str] = None,
    acknowledge_disclaimer: bool = False,
) -> dict[str, Any]:
    return _request(
        "PUT",
        "/settings",
        json={
            "language": language,
            "notification_channel": notification_channel,
            "acknowledge_disclaimer": acknowledge_disclaimer,
        },
    ).json()


def delete_all_data_api() -> dict[str, bool]:
    return _request("DELETE", "/data").json()


def tts_api(text: str, language: str = "English") -> bytes | None:
    try:
        resp = _request("POST", "/tts", timeout=30.0, json={"text": text, "language": language})
        return resp.content
    except BackendAPIError:
        return None


def submit_report_api(medicine: str, description: str) -> dict[str, bool]:
    return _request(
        "POST",
        "/reports",
        json={"medicine": medicine, "description": description},
    ).json()
