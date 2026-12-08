"""Application configuration, mandatory safety constants, and prompt loading."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
PROMPTS_DIR = BASE_DIR / "prompts"

# Load local .env if present (never hard-code keys)
load_dotenv(BASE_DIR / ".env")

SUPPORTED_LANGUAGES = ["English", "Telugu", "Hindi"]
DEFAULT_LANGUAGE = "English"

MAX_UPLOAD_MB = 10
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}

# Section 13.1 Mandatory Disclaimer Text
MANDATORY_DISCLAIMER = (
    "**Important:** MediScan AI is an information tool only. It is not a substitute for "
    "professional medical advice, diagnosis or treatment. Information may be incomplete or wrong, "
    "especially if the photo is unclear. Always consult a qualified doctor or pharmacist before "
    "taking, stopping or changing any medicine. Do not rely on this app in an emergency. "
    "In an emergency, contact your local emergency number or go to the nearest hospital."
)

SHORT_CONSULT_LINE = "Please consult a doctor or pharmacist for advice about your situation."

SHORT_CONSULT_BY_LANGUAGE = {
    "English": "Please consult a doctor or pharmacist for advice about your situation.",
    "Telugu": "మీ ఆరోగ్య పరిస్థితిపై సలహా కోసం దయచేసి వైద్యుడిని లేదా ఫార్మసిస్ట్‌ను సంప్రదించండి.",
    "Hindi": "अपनी स्थिति के बारे में सलाह के लिए कृपया डॉक्टर या फार्मासिस्ट से परामर्श लें।",
}

EMERGENCY_MESSAGE = (
    "🚨 **Urgent Safety Notice:** It sounds like there may be an urgent symptom, overdose, "
    "poisoning, or allergic reaction. **Stop using this app immediately and contact your local "
    "emergency number (such as 112 / 108 / 911) or go to the nearest hospital right away.**"
)

EXPIRED_WARNING = (
    "⚠️ **Do not use expired medicines; ask a pharmacist how to dispose of them safely.**"
)


def get_google_api_key() -> str | None:
    """Fetch GOOGLE_API_KEY from environment or Streamlit secrets if available."""
    key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if key:
        return key.strip()
    try:
        import streamlit as st

        if "GOOGLE_API_KEY" in st.secrets:
            return str(st.secrets["GOOGLE_API_KEY"]).strip()
    except Exception:
        pass
    return None


def get_gemini_model() -> str:
    """Return configured Gemini model name (defaults to gemini-2.5-flash)."""
    return os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"


def get_database_url() -> str:
    """Return SQLAlchemy database URL, defaulting to local SQLite in data/."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    default_db = f"sqlite:///{(DATA_DIR / 'mediscan.db').as_posix()}"
    return os.getenv("DATABASE_URL", default_db).strip() or default_db


def get_backend_host() -> str:
    """Return host for the local FastAPI/Uvicorn backend."""
    return os.getenv("BACKEND_HOST", "127.0.0.1").strip() or "127.0.0.1"


def get_backend_port() -> int:
    """Return port for the local FastAPI/Uvicorn backend."""
    raw = os.getenv("BACKEND_PORT", "8000").strip()
    try:
        return int(raw)
    except ValueError:
        return 8000


def get_backend_url() -> str:
    """Return base URL for the FastAPI backend."""
    explicit = os.getenv("BACKEND_URL", "").strip()
    if explicit:
        return explicit.rstrip("/")
    return f"http://{get_backend_host()}:{get_backend_port()}"


def load_prompt(name: str) -> str:
    """Load a system prompt text file from prompts/<name>.txt."""
    path = PROMPTS_DIR / f"{name}.txt"
    if not path.exists():
        raise FileNotFoundError(f"Prompt template not found: {path}")
    return path.read_text(encoding="utf-8")
