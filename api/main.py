"""FastAPI backend for MediScan AI, served via Uvicorn."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from agents.chat_agent import answer_followup
from agents.orchestrator import run_scan_pipeline
from db.session import (
    add_chat_message,
    create_reminder,
    delete_all_data,
    delete_medicine,
    delete_reminder,
    get_chat_history,
    get_medicine_by_id,
    get_settings,
    init_db,
    list_medicines,
    list_reminders,
    save_medicine,
    toggle_reminder,
    update_settings,
)
from tools.drug_lookup import lookup_drug_info
from tools.expiry import check_expiry
from tools.image_quality import validate_uploaded_image
from tools.interactions import check_interactions
from tools.notifications import create_background_scheduler, send_alert
from tools.tts import text_to_speech
from utils.config import DATA_DIR, get_database_url


@asynccontextmanager
async def lifespan(app: FastAPI):
    db_url = getattr(app.state, "db_url", None) or get_database_url()
    app.state.db_url = db_url
    init_db(db_url)
    scheduler = create_background_scheduler()
    app.state.scheduler = scheduler
    try:
        yield
    finally:
        if scheduler is not None:
            try:
                scheduler.shutdown(wait=False)
            except Exception:
                pass


app = FastAPI(
    title="MediScan AI Backend API",
    version="1.0.0",
    description="Agentic medicine label reader, cabinet, interaction, and reminder API.",
    lifespan=lifespan,
)


def _db_url(request: Request) -> str:
    return getattr(request.app.state, "db_url", None) or get_database_url()


class SaveMedicineRequest(BaseModel):
    brand_name: Optional[str] = None
    generic_name: Optional[str] = None
    strength: Optional[str] = None
    dosage_form: Optional[str] = None
    manufacturer: Optional[str] = None
    batch_number: Optional[str] = None
    manufacturing_date: Optional[str] = None
    expiry_date: Optional[str] = None
    storage_instructions: Optional[str] = None
    printed_directions: Optional[str] = None
    printed_warnings: list[str] = Field(default_factory=list)
    explanation_text: Optional[str] = None
    lookup_source: Optional[str] = None
    notes: Optional[str] = None


class InteractionCheckRequest(BaseModel):
    medicine_ids: list[int] = Field(default_factory=list)
    use_lookup_fallback: bool = True


class CreateReminderRequest(BaseModel):
    medicine_id: int
    reminder_type: str = "dose"
    time_str: str
    repeat_rule: str = "daily"
    channel: str = "in-app"
    target: Optional[str] = None


class ToggleReminderRequest(BaseModel):
    active: bool


class ChatFollowupRequest(BaseModel):
    question: str
    language: str = "English"
    medicine_id: Optional[int] = None
    label_data: dict[str, Any] = Field(default_factory=dict)
    lookup_data: dict[str, Any] = Field(default_factory=dict)
    expiry_data: dict[str, Any] = Field(default_factory=dict)
    chat_history: list[dict[str, str]] = Field(default_factory=list)


class SettingsUpdateRequest(BaseModel):
    language: Optional[str] = None
    notification_channel: Optional[str] = None
    acknowledge_disclaimer: bool = False


class TTSRequest(BaseModel):
    text: str
    language: str = "English"


class FailureReportRequest(BaseModel):
    medicine: str = ""
    description: str


def _serialize_medicine(med: Any) -> dict[str, Any]:
    warnings_list: list[str] = []
    try:
        warnings_list = json.loads(med.printed_warnings_json or "[]")
    except Exception:
        pass
    exp = check_expiry(med.expiry_date)
    return {
        "id": med.id,
        "brand_name": med.brand_name,
        "generic_name": med.generic_name,
        "strength": med.strength,
        "dosage_form": med.dosage_form,
        "manufacturer": med.manufacturer,
        "batch_number": med.batch_number,
        "manufacturing_date": med.manufacturing_date,
        "expiry_date": med.expiry_date,
        "storage_instructions": med.storage_instructions,
        "printed_directions": med.printed_directions,
        "printed_warnings": warnings_list,
        "explanation_text": med.explanation_text,
        "lookup_source": med.lookup_source,
        "notes": med.notes,
        "created_at": med.created_at.isoformat() if med.created_at else None,
        "expiry_status": exp.model_dump(),
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "MediScan AI Backend"}


@app.post("/scan")
async def scan_medicine(
    request: Request,
    file: UploadFile = File(...),
    language: str = Form("English"),
    skip_quality_gate: bool = Form(False),
    prefer_online_lookup: bool = Form(True),
) -> dict[str, Any]:
    raw_bytes = await file.read()
    valid, msg, pil_img = validate_uploaded_image(file.filename or "upload.jpg", raw_bytes)
    if not valid or pil_img is None:
        raise HTTPException(status_code=400, detail=msg)

    result = run_scan_pipeline(
        image=pil_img,
        file_size_bytes=len(raw_bytes),
        language=language,
        skip_quality_gate=skip_quality_gate,
        prefer_online_lookup=prefer_online_lookup,
    )

    return {
        "needs_retake": bool(result.get("needs_retake", False)),
        "retake_message": result.get("retake_message", ""),
        "error": result.get("error"),
        "quality": result["quality"].model_dump() if result.get("quality") else None,
        "label": result["label"].model_dump() if result.get("label") else None,
        "verification": result["verification"].model_dump() if result.get("verification") else None,
        "expiry": result["expiry"].model_dump() if result.get("expiry") else None,
        "lookup": result["lookup"].model_dump() if result.get("lookup") else None,
        "safety": result["safety"].model_dump() if result.get("safety") else None,
        "traces": [t.model_dump() for t in result.get("traces", [])],
    }


@app.get("/cabinet")
def get_cabinet(request: Request, search: str = "") -> list[dict[str, Any]]:
    meds = list_medicines(search_query=search, db_url=_db_url(request))
    return [_serialize_medicine(m) for m in meds]


@app.post("/cabinet")
def add_to_cabinet(request: Request, body: SaveMedicineRequest) -> dict[str, Any]:
    db_url = _db_url(request)
    record = save_medicine(
        brand_name=body.brand_name,
        generic_name=body.generic_name,
        strength=body.strength,
        dosage_form=body.dosage_form,
        manufacturer=body.manufacturer,
        batch_number=body.batch_number,
        manufacturing_date=body.manufacturing_date,
        expiry_date=body.expiry_date,
        storage_instructions=body.storage_instructions,
        printed_directions=body.printed_directions,
        printed_warnings=body.printed_warnings,
        explanation_text=body.explanation_text,
        lookup_source=body.lookup_source,
        notes=body.notes,
        db_url=db_url,
    )
    cabinet = list_medicines(db_url=db_url)
    interactions = [w.model_dump() for w in check_interactions(cabinet)]
    return {
        "medicine": _serialize_medicine(record),
        "interactions": interactions,
    }


@app.delete("/cabinet/{medicine_id}")
def remove_from_cabinet(request: Request, medicine_id: int) -> dict[str, bool]:
    deleted = delete_medicine(medicine_id, db_url=_db_url(request))
    if not deleted:
        raise HTTPException(status_code=404, detail="Medicine not found.")
    return {"deleted": True}


@app.post("/interactions")
def run_interaction_check(request: Request, body: InteractionCheckRequest) -> list[dict[str, Any]]:
    meds = list_medicines(db_url=_db_url(request))
    if body.medicine_ids:
        id_set = set(body.medicine_ids)
        meds = [m for m in meds if m.id in id_set]
    warnings = check_interactions(meds, use_lookup_fallback=body.use_lookup_fallback)
    return [w.model_dump() for w in warnings]


@app.get("/reminders")
def get_reminders(request: Request) -> list[dict[str, Any]]:
    rows = list_reminders(db_url=_db_url(request))
    return [
        {
            "id": rem.id,
            "medicine_id": rem.medicine_id,
            "medicine_name": med.brand_name or med.generic_name or f"Medicine #{med.id}",
            "type": rem.type,
            "time": rem.time,
            "repeat_rule": rem.repeat_rule,
            "channel": rem.channel,
            "active": rem.active,
        }
        for rem, med in rows
    ]


@app.post("/reminders")
def add_reminder(request: Request, body: CreateReminderRequest) -> dict[str, Any]:
    db_url = _db_url(request)
    med = get_medicine_by_id(body.medicine_id, db_url=db_url)
    if med is None:
        raise HTTPException(status_code=404, detail="Medicine not found.")
    rem = create_reminder(
        medicine_id=body.medicine_id,
        reminder_type=body.reminder_type,
        time_str=body.time_str,
        repeat_rule=body.repeat_rule,
        channel=body.channel,
        db_url=db_url,
    )
    alert_ok, alert_msg = True, "In-app reminder recorded."
    if body.channel in {"telegram", "email"}:
        med_name = med.brand_name or med.generic_name or f"Medicine #{med.id}"
        alert_ok, alert_msg = send_alert(
            body.channel,
            f"MediScan AI {body.reminder_type.title()} Reminder Set",
            f"Reminder scheduled for {med_name} at {body.time_str} ({body.repeat_rule}).",
            target=body.target,
        )
    return {
        "id": rem.id,
        "medicine_id": rem.medicine_id,
        "type": rem.type,
        "time": rem.time,
        "repeat_rule": rem.repeat_rule,
        "channel": rem.channel,
        "active": rem.active,
        "alert_sent": alert_ok,
        "alert_message": alert_msg,
    }


@app.patch("/reminders/{reminder_id}")
def patch_reminder(request: Request, reminder_id: int, body: ToggleReminderRequest) -> dict[str, bool]:
    ok = toggle_reminder(reminder_id, body.active, db_url=_db_url(request))
    if not ok:
        raise HTTPException(status_code=404, detail="Reminder not found.")
    return {"updated": True, "active": body.active}


@app.delete("/reminders/{reminder_id}")
def remove_reminder(request: Request, reminder_id: int) -> dict[str, bool]:
    ok = delete_reminder(reminder_id, db_url=_db_url(request))
    if not ok:
        raise HTTPException(status_code=404, detail="Reminder not found.")
    return {"deleted": True}


@app.get("/chat/{medicine_id}")
def fetch_chat_history(request: Request, medicine_id: int) -> list[dict[str, Any]]:
    rows = get_chat_history(medicine_id, db_url=_db_url(request))
    return [{"id": r.id, "role": r.role, "message": r.message} for r in rows]


@app.post("/chat")
def chat_followup(request: Request, body: ChatFollowupRequest) -> dict[str, Any]:
    db_url = _db_url(request)
    label_data = body.label_data
    lookup_data = body.lookup_data
    expiry_data = body.expiry_data
    history = body.chat_history

    if body.medicine_id is not None:
        med = get_medicine_by_id(body.medicine_id, db_url=db_url)
        if med is None:
            raise HTTPException(status_code=404, detail="Medicine not found.")
        if not label_data:
            label_data = _serialize_medicine(med)
        if not lookup_data:
            lookup_data = lookup_drug_info(
                med.generic_name or med.brand_name, prefer_online=False
            ).model_dump()
        if not expiry_data:
            expiry_data = check_expiry(med.expiry_date).model_dump()
        if not history:
            history = [
                {"role": r.role, "content": r.message}
                for r in get_chat_history(body.medicine_id, db_url=db_url)
            ]

    guard_resp = answer_followup(
        question=body.question,
        label_data=label_data,
        lookup_data=lookup_data,
        expiry_data=expiry_data,
        chat_history=history,
        language=body.language,
    )

    if body.medicine_id is not None:
        add_chat_message(body.medicine_id, "user", body.question, db_url=db_url)
        add_chat_message(body.medicine_id, "assistant", guard_resp.final_text, db_url=db_url)

    return guard_resp.model_dump()


@app.get("/settings")
def read_settings(request: Request) -> dict[str, Any]:
    rec = get_settings(db_url=_db_url(request))
    return {
        "language": rec.language,
        "notification_channel": rec.notification_channel,
        "disclaimer_acknowledged_at": (
            rec.disclaimer_acknowledged_at.isoformat() if rec.disclaimer_acknowledged_at else None
        ),
    }


@app.put("/settings")
def write_settings(request: Request, body: SettingsUpdateRequest) -> dict[str, Any]:
    rec = update_settings(
        language=body.language,
        notification_channel=body.notification_channel,
        acknowledge_disclaimer=body.acknowledge_disclaimer,
        db_url=_db_url(request),
    )
    return {
        "language": rec.language,
        "notification_channel": rec.notification_channel,
        "disclaimer_acknowledged_at": (
            rec.disclaimer_acknowledged_at.isoformat() if rec.disclaimer_acknowledged_at else None
        ),
    }


@app.delete("/data")
def wipe_all_data(request: Request) -> dict[str, bool]:
    delete_all_data(db_url=_db_url(request))
    return {"deleted_all": True}


@app.post("/tts")
def synthesize_tts(body: TTSRequest) -> Response:
    audio = text_to_speech(body.text, language=body.language)
    if not audio:
        raise HTTPException(
            status_code=503,
            detail="Audio playback requires internet access for gTTS or could not be generated.",
        )
    return Response(content=audio, media_type="audio/mpeg")


@app.post("/reports")
def submit_failure_report(body: FailureReportRequest) -> dict[str, bool]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    log_path = DATA_DIR / "failure_reports.jsonl"
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "medicine": body.medicine.strip(),
        "description": body.description.strip(),
    }
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return {"logged": True}
