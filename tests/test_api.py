import io
import socket
import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from api.main import app
from schemas.label import ExpiryStatusResult, MedicineLabel, DrugLookupResult, SafetyCheckResult
from utils import backend_launcher


def test_fastapi_endpoints_crud_interactions_and_safety(tmp_path):
    app.state.db_url = f"sqlite:///{(tmp_path / 'api_test.db').as_posix()}"

    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"

        # Settings
        s0 = client.get("/settings").json()
        assert s0["language"] == "English"
        s1 = client.put("/settings", json={"language": "Hindi", "acknowledge_disclaimer": True}).json()
        assert s1["language"] == "Hindi"
        assert s1["disclaimer_acknowledged_at"] is not None

        # Cabinet create & duplicate paracetamol interaction detection
        r1 = client.post(
            "/cabinet",
            json={"brand_name": "Dolo 650", "generic_name": "Paracetamol", "expiry_date": "2027-08"},
        )
        assert r1.status_code == 200
        med1_id = r1.json()["medicine"]["id"]

        r2 = client.post(
            "/cabinet",
            json={"brand_name": "Crocin", "generic_name": "Acetaminophen", "expiry_date": "2027-09"},
        )
        assert r2.status_code == 200
        med2_id = r2.json()["medicine"]["id"]
        assert len(r2.json()["interactions"]) >= 1

        # Interactions endpoint
        ix = client.post("/interactions", json={"medicine_ids": [med1_id, med2_id]}).json()
        assert len(ix) >= 1

        # Reminders CRUD
        rem = client.post(
            "/reminders",
            json={"medicine_id": med1_id, "reminder_type": "dose", "time_str": "08:00 AM"},
        ).json()
        assert len(client.get("/reminders").json()) == 1
        assert client.patch(f"/reminders/{rem['id']}", json={"active": False}).json()["active"] is False
        assert client.delete(f"/reminders/{rem['id']}").json()["deleted"] is True

        # Chat emergency guard
        chat_resp = client.post(
            "/chat",
            json={"question": "I took an overdose and have trouble breathing", "medicine_id": med1_id},
        ).json()
        assert chat_resp["emergency_detected"] is True

        # Scan invalid upload rejected cleanly
        bad_scan = client.post(
            "/scan",
            files={"file": ("malware.exe", b"bad", "application/octet-stream")},
        )
        assert bad_scan.status_code == 400

        # Delete all data
        assert client.delete("/data").json()["deleted_all"] is True
        assert client.get("/cabinet").json() == []


def test_scan_endpoint_with_mocked_pipeline(tmp_path, monkeypatch):
    app.state.db_url = f"sqlite:///{(tmp_path / 'api_scan.db').as_posix()}"

    def fake_pipeline(**kwargs):
        return {
            "needs_retake": False,
            "retake_message": "",
            "label": MedicineLabel(brand_name="Dolo 650", generic_name="Paracetamol", expiry_date="2027-08"),
            "expiry": ExpiryStatusResult(
                status="Valid", parsed_expiry="2027-08-31", days_remaining=250,
                message="Valid", badge_color="green"
            ),
            "lookup": DrugLookupResult(found=True, query_name="Paracetamol", source="Curated Reference"),
            "safety": SafetyCheckResult(is_safe=True, emergency_detected=False, final_text="Safe summary. Please consult a doctor."),
            "traces": [],
        }

    monkeypatch.setattr("api.main.run_scan_pipeline", fake_pipeline)
    arr = np.full((400, 500, 3), 200, dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")

    with TestClient(app) as client:
        resp = client.post(
            "/scan",
            files={"file": ("strip.png", buf.getvalue(), "image/png")},
            data={"language": "English", "skip_quality_gate": "false", "prefer_online_lookup": "false"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["label"]["brand_name"] == "Dolo 650"
        assert body["expiry"]["status"] == "Valid"


def test_uvicorn_auto_launcher_starts_and_stops(monkeypatch, tmp_path):
    # Pick an ephemeral free port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    monkeypatch.setenv("BACKEND_HOST", "127.0.0.1")
    monkeypatch.setenv("BACKEND_PORT", str(port))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(tmp_path / 'launcher.db').as_posix()}")
    monkeypatch.delenv("BACKEND_URL", raising=False)

    backend_launcher._stop_backend_process()
    try:
        url = backend_launcher.ensure_backend_running(timeout_seconds=12.0)
        assert url == f"http://127.0.0.1:{port}"
        assert backend_launcher.is_backend_healthy(url) is True
    finally:
        backend_launcher._stop_backend_process()
