# MediScan AI: Medicine Label Reader Agent

MediScan AI is an agentic AI application built with **Streamlit**, **Google Gemini (`google-genai`)**, **LangGraph**, **Pydantic**, **OpenCV**, and **SQLite**. It turns a medicine strip, box, or bottle photo into a verified, plain-language summary with deterministic expiry checks, trusted drug reference lookup, cabinet memory, interaction warnings, and reminders.

> **Important:** MediScan AI is an information tool only. It is not a substitute for professional medical advice, diagnosis, or treatment. Always consult a qualified doctor or pharmacist before taking, stopping, or changing any medicine.

## Key Features

- **Multi-Step Agent Pipeline (`agents/orchestrator.py`):**
  1. **Image Quality Gate (`tools/image_quality.py`):** Validates upload format/size (<= 10 MB) and checks resolution, blur, and lighting with OpenCV.
  2. **Vision Extractor (`agents/extractor.py`):** Uses Gemini multimodal structured output (`MedicineLabel`) and returns `null` for unreadable fields.
  3. **Verifier / Critic (`agents/verifier.py`):** Checks field completeness and date plausibility (`expiry >= manufacturing`), triggering up to 2 automatic retries or requesting a retake.
  4. **Deterministic Expiry Check (`tools/expiry.py`):** Evaluates `Expired`, `Expiring within 30 days`, `Valid`, or `Unknown` using Python date logic.
  5. **Trusted Drug Lookup (`tools/drug_lookup.py`):** Queries openFDA with a curated local safety dataset fallback.
  6. **Explainer (`agents/explainer.py`):** Produces simple-language explanations in **English, Telugu, or Hindi**.
  7. **Safety Guard (`agents/safety_guard.py`):** Screens for emergencies/overdose, blocks personal dosing or diagnosis claims, and enforces disclaimers.
- **My Cabinet & Follow-Up Chat (`db/`, `agents/chat_agent.py`):** Human-in-the-loop review/edit before saving to SQLite, search & expiry filters, per-medicine chat memory, and one-click Delete All Data.
- **Interaction Check (`tools/interactions.py`):** Detects duplicate active ingredients and pairwise interaction cautions with source attribution.
- **Reminders & Audio (`tools/notifications.py`, `tools/tts.py`):** Dose and expiry reminders (in-app, Telegram, email) and text-to-speech playback (`gTTS`).

## Setup & Run Locally

```bash
cd mediscan-ai
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a `.env` file from `.env.example` and add your Google AI Studio key:

```bash
GOOGLE_API_KEY=your_real_key_here
GEMINI_MODEL=gemini-2.5-flash
```

Launch the app (this starts the Streamlit UI and automatically launches the FastAPI + Uvicorn backend on `127.0.0.1:8000`):

```bash
streamlit run app.py
```

Optional — run the FastAPI + Uvicorn backend standalone:

```bash
uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload
```

Run tests:

```bash
pytest -v
```
