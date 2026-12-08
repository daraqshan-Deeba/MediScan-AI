"""SQLite/SQLAlchemy session factory and parameterized CRUD operations."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from functools import lru_cache
from typing import Optional

from sqlalchemy import create_engine, or_, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from db.models import (
    Base,
    ChatMessageRecord,
    MedicineRecord,
    ReminderRecord,
    SettingsRecord,
)
from utils.config import get_database_url


@lru_cache(maxsize=4)
def get_engine(db_url: Optional[str] = None) -> Engine:
    url = db_url or get_database_url()
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, future=True)


def get_session_factory(db_url: Optional[str] = None) -> sessionmaker[Session]:
    engine = get_engine(db_url)
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db(db_url: Optional[str] = None) -> None:
    """Create tables if they do not exist."""
    engine = get_engine(db_url)
    Base.metadata.create_all(bind=engine)


def save_medicine(
    *,
    brand_name: str | None,
    generic_name: str | None,
    strength: str | None,
    dosage_form: str | None,
    manufacturer: str | None,
    batch_number: str | None,
    manufacturing_date: str | None,
    expiry_date: str | None,
    storage_instructions: str | None,
    printed_directions: str | None = None,
    printed_warnings: list[str] | None = None,
    explanation_text: str | None = None,
    lookup_source: str | None = None,
    notes: str | None = None,
    image_path: str | None = None,
    db_url: Optional[str] = None,
) -> MedicineRecord:
    """Insert a reviewed medicine into My Cabinet."""
    init_db(db_url)
    SessionLocal = get_session_factory(db_url)
    with SessionLocal() as session:
        record = MedicineRecord(
            brand_name=brand_name,
            generic_name=generic_name,
            strength=strength,
            dosage_form=dosage_form,
            manufacturer=manufacturer,
            batch_number=batch_number,
            manufacturing_date=manufacturing_date,
            expiry_date=expiry_date,
            storage_instructions=storage_instructions,
            printed_directions=printed_directions,
            printed_warnings_json=json.dumps(printed_warnings or []),
            explanation_text=explanation_text,
            lookup_source=lookup_source,
            notes=notes,
            image_path=image_path,
        )
        session.add(record)
        session.commit()
        session.refresh(record)
        return record


def list_medicines(
    search_query: str = "",
    db_url: Optional[str] = None,
) -> list[MedicineRecord]:
    """List saved medicines, optionally filtered by brand, generic, or manufacturer."""
    init_db(db_url)
    SessionLocal = get_session_factory(db_url)
    with SessionLocal() as session:
        stmt = select(MedicineRecord).order_by(MedicineRecord.created_at.desc())
        if search_query and search_query.strip():
            q = f"%{search_query.strip()}%"
            stmt = stmt.where(
                or_(
                    MedicineRecord.brand_name.ilike(q),
                    MedicineRecord.generic_name.ilike(q),
                    MedicineRecord.manufacturer.ilike(q),
                    MedicineRecord.notes.ilike(q),
                )
            )
        return list(session.scalars(stmt).all())


def get_medicine_by_id(medicine_id: int, db_url: Optional[str] = None) -> MedicineRecord | None:
    init_db(db_url)
    SessionLocal = get_session_factory(db_url)
    with SessionLocal() as session:
        return session.get(MedicineRecord, medicine_id)


def delete_medicine(medicine_id: int, db_url: Optional[str] = None) -> bool:
    init_db(db_url)
    SessionLocal = get_session_factory(db_url)
    with SessionLocal() as session:
        record = session.get(MedicineRecord, medicine_id)
        if not record:
            return False
        session.delete(record)
        session.commit()
        return True


def create_reminder(
    *,
    medicine_id: int,
    reminder_type: str,
    time_str: str,
    repeat_rule: str = "daily",
    channel: str = "in-app",
    db_url: Optional[str] = None,
) -> ReminderRecord:
    init_db(db_url)
    SessionLocal = get_session_factory(db_url)
    with SessionLocal() as session:
        reminder = ReminderRecord(
            medicine_id=medicine_id,
            type=reminder_type,
            time=time_str,
            repeat_rule=repeat_rule,
            channel=channel,
            active=True,
        )
        session.add(reminder)
        session.commit()
        session.refresh(reminder)
        return reminder


def list_reminders(db_url: Optional[str] = None) -> list[tuple[ReminderRecord, MedicineRecord]]:
    init_db(db_url)
    SessionLocal = get_session_factory(db_url)
    with SessionLocal() as session:
        stmt = (
            select(ReminderRecord, MedicineRecord)
            .join(MedicineRecord, ReminderRecord.medicine_id == MedicineRecord.id)
            .order_by(ReminderRecord.created_at.desc())
        )
        return list(session.execute(stmt).all())


def toggle_reminder(reminder_id: int, active: bool, db_url: Optional[str] = None) -> bool:
    init_db(db_url)
    SessionLocal = get_session_factory(db_url)
    with SessionLocal() as session:
        rec = session.get(ReminderRecord, reminder_id)
        if not rec:
            return False
        rec.active = active
        session.commit()
        return True


def delete_reminder(reminder_id: int, db_url: Optional[str] = None) -> bool:
    init_db(db_url)
    SessionLocal = get_session_factory(db_url)
    with SessionLocal() as session:
        rec = session.get(ReminderRecord, reminder_id)
        if not rec:
            return False
        session.delete(rec)
        session.commit()
        return True


def add_chat_message(
    medicine_id: int,
    role: str,
    message: str,
    db_url: Optional[str] = None,
) -> ChatMessageRecord:
    init_db(db_url)
    SessionLocal = get_session_factory(db_url)
    with SessionLocal() as session:
        rec = ChatMessageRecord(medicine_id=medicine_id, role=role, message=message)
        session.add(rec)
        session.commit()
        session.refresh(rec)
        return rec


def get_chat_history(medicine_id: int, db_url: Optional[str] = None) -> list[ChatMessageRecord]:
    init_db(db_url)
    SessionLocal = get_session_factory(db_url)
    with SessionLocal() as session:
        stmt = (
            select(ChatMessageRecord)
            .where(ChatMessageRecord.medicine_id == medicine_id)
            .order_by(ChatMessageRecord.created_at.asc())
        )
        return list(session.scalars(stmt).all())


def get_settings(db_url: Optional[str] = None) -> SettingsRecord:
    init_db(db_url)
    SessionLocal = get_session_factory(db_url)
    with SessionLocal() as session:
        rec = session.scalars(select(SettingsRecord).limit(1)).first()
        if rec is None:
            rec = SettingsRecord(language="English", notification_channel="in-app")
            session.add(rec)
            session.commit()
            session.refresh(rec)
        return rec


def update_settings(
    *,
    language: str | None = None,
    notification_channel: str | None = None,
    acknowledge_disclaimer: bool = False,
    db_url: Optional[str] = None,
) -> SettingsRecord:
    init_db(db_url)
    SessionLocal = get_session_factory(db_url)
    with SessionLocal() as session:
        rec = session.scalars(select(SettingsRecord).limit(1)).first()
        if rec is None:
            rec = SettingsRecord()
            session.add(rec)
        if language is not None:
            rec.language = language
        if notification_channel is not None:
            rec.notification_channel = notification_channel
        if acknowledge_disclaimer:
            rec.disclaimer_acknowledged_at = datetime.now(timezone.utc)
        session.commit()
        session.refresh(rec)
        return rec


def delete_all_data(db_url: Optional[str] = None) -> None:
    """Delete all saved medicines, reminders, chat history, and reset settings (FR-18)."""
    init_db(db_url)
    SessionLocal = get_session_factory(db_url)
    with SessionLocal() as session:
        session.query(ChatMessageRecord).delete()
        session.query(ReminderRecord).delete()
        session.query(MedicineRecord).delete()
        session.query(SettingsRecord).delete()
        session.commit()
