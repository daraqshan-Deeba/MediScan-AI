# MediScan AI

**MediScan AI** is a medicine-label reading and organization app built with Streamlit. Upload a clear photo of a medicine package to extract label details, review expiry information, and get a plain-language explanation. The app also includes a medicine cabinet, interaction checks, and reminders.

> **Medical safety notice:** MediScan AI is for informational purposes only. It can make mistakes and is not a substitute for professional medical advice, diagnosis, or treatment. Always ask a qualified doctor or pharmacist before taking, stopping, or changing a medicine. Do not rely on the app in an emergency.

## Table of Contents

- [Features](#features)
- [How a Scan Works](#how-a-scan-works)
- [Technology](#technology)
- [Requirements](#requirements)
- [Installation and Setup](#installation-and-setup)
- [Run the App](#run-the-app)
- [Optional Notification Setup](#optional-notification-setup)
- [Run the Tests](#run-the-tests)
- [Project Structure](#project-structure)
- [Privacy and Safety](#privacy-and-safety)
- [Troubleshooting](#troubleshooting)
- [Screenshots](#screenshots)
- [Author](#author)

## Features

- **Medicine label scanning:** Upload a JPG, JPEG, PNG, or WEBP photo (up to 10 MB) or take a photo with your camera.
- **Image quality checks:** Checks the image format, size, resolution, blur, and lighting before analysis.
- **AI-assisted label extraction:** Uses Google Gemini to read printed medicine details. Fields that cannot be read are presented as unavailable rather than guessed.
- **Review before saving:** Review and edit the extracted details before adding a medicine to your cabinet.
- **Expiry checks:** Classifies a known expiry date as expired, expiring within 30 days, valid, or unknown.
- **Drug information lookup:** Uses openFDA when available and includes a curated local reference dataset as a fallback.
- **Plain-language explanations:** Supports English, Telugu, and Hindi.
- **Medicine cabinet:** Save, search, review, and delete medicine records stored in a local SQLite database.
- **Interaction checks:** Checks saved medicines for duplicate active ingredients and known cautions.
- **Reminders:** Create in-app reminders; Telegram and email delivery can be configured optionally.
- **Text-to-speech:** Listen to generated explanations when the text-to-speech service is available.
- **Safety controls:** Includes emergency-intent checks, limits on diagnosis and personal dosing advice, and medical disclaimers.
- **Modern and Classic dashboards:** Choose the dashboard appearance from the sidebar.

## How a Scan Works

1. **Upload or take a photo.** The app accepts supported medicine-package image formats and checks the upload size.
2. **Check image quality.** The app looks for common issues such as blur, poor lighting, or insufficient resolution.
3. **Extract label details.** Gemini analyzes the image and returns structured fields such as medicine name, strength, manufacturer, and expiry date.
4. **Review the extraction.** The app checks completeness and date plausibility. If important information is unclear, it may ask for a clearer photo.
5. **Check expiry and references.** Expiry status is calculated locally; drug information may be retrieved from openFDA or the curated local data.
6. **Read the explanation.** The app presents a plain-language summary in the selected language.
7. **Choose whether to save.** Review and edit the extracted information before saving it to My Medicine Cabinet.

AI extraction and drug-reference results may be incomplete or incorrect. Always verify the package information and consult a healthcare professional.

## Technology

- **User interface:** Streamlit
- **API:** FastAPI and Uvicorn
- **AI model:** Google Gemini through the `google-genai` SDK
- **Agent workflow:** LangGraph
- **Data validation:** Pydantic
- **Image processing:** Pillow, OpenCV, and NumPy
- **Local persistence:** SQLite through SQLAlchemy
- **Tests:** pytest

## Requirements

- Python 3.10 or later
- A Google AI Studio API key for Gemini-powered scanning and AI explanations
- Internet access for Gemini and optional online services such as openFDA or text-to-speech

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/daraqshan-Deeba/MediScan-AI.git
cd MediScan-AI
```

### 2. Create a virtual environment

**Windows PowerShell:**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell reports that script execution is disabled, you can run the virtual environment's Python directly in the following steps instead of activating it.

**macOS or Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

With the virtual environment activated:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

On Windows, if you did not activate the environment, use:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 4. Configure environment variables

Create a local `.env` file from the example:

**Windows PowerShell:**

```powershell
Copy-Item .env.example .env
notepad .env
```

**macOS or Linux:**

```bash
cp .env.example .env
```

Open `.env` and replace the placeholder with your Google AI Studio API key:

```env
GOOGLE_API_KEY=replace_with_your_api_key
```

The example file also includes defaults for the Gemini model, SQLite database, and local backend. Telegram and email variables are optional; leave them blank unless you configure those notification services.

**Never commit or share your `.env` file.** It contains private credentials. The repository's `.gitignore` excludes `.env`; keep the example placeholders in `.env.example` free of real keys.

## Run the App

From the project directory, with the virtual environment activated:

```bash
streamlit run app.py
```

On Windows, if you did not activate the environment:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the local address printed in the terminal, usually:

```text
http://localhost:8501
```

The Streamlit app automatically starts the FastAPI backend locally. You normally do **not** need to start the backend separately.

To run the backend separately for development or troubleshooting, open a second terminal and run:

```bash
uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload
```

When starting the backend manually, make sure another backend is not already using port `8000`.

## Optional Notification Setup

In `.env`, configure only the service you plan to use:

- **Telegram:** Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
- **Email:** Set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, and `SMTP_FROM`.

Leave these variables blank to use in-app reminders without Telegram or email delivery. Keep all tokens and passwords private.

## Run the Tests

With the virtual environment activated:

```bash
pytest -v
```

Or on Windows without activation:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## Project Structure

```text
MediScan-AI/
├── agents/         # Extraction, verification, explanations, and safety workflow
├── api/            # FastAPI application and endpoints
├── data/           # Curated drug and interaction reference data
├── db/             # SQLite models and database operations
├── pages/          # Streamlit pages for scanning, cabinet, reminders, and settings
├── prompts/        # Prompts used by the AI components
├── schemas/        # Pydantic response and data models
├── tests/          # Automated tests
├── tools/          # Expiry, image, interaction, lookup, reminder, and audio utilities
├── utils/          # Configuration, API client, backend launcher, and UI helpers
├── .env.example    # Environment-variable template (no real credentials)
├── app.py          # Streamlit entry point
└── requirements.txt
```

## Privacy and Safety

- Medicine photos are processed for analysis and are not saved to the local cabinet by default.
- Medicine details and reminders you choose to save are stored in the local SQLite database under `data/`.
- Scans and AI explanations send image or text content to Google Gemini using the API key you configure.
- Do not upload another person's medical information without their permission.
- Do not use this app to identify loose pills, make treatment decisions, or handle emergencies.
- Check extracted details against the medicine package and consult a pharmacist or doctor when unsure.

## Troubleshooting

### The app says `GOOGLE_API_KEY` is missing

Check that `.env` is in the project root (next to `app.py`), that it contains a valid `GOOGLE_API_KEY=...` entry, and that you restarted Streamlit after editing it.

### The backend times out or port 8000 is already in use

Close any duplicate MediScan backend process. Then restart Streamlit. If you are intentionally running Uvicorn separately, verify that it is listening on `127.0.0.1:8000` before opening the app.

### PowerShell cannot activate `.venv`

Use the virtual environment's Python directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

### A medicine label is not read correctly

Retake the photo in good lighting, keep the label in focus, avoid glare, and make sure the medicine name and expiry date are visible. Always manually verify the results.

## Screenshots

Screenshots are optional. If you add them later, use sample or synthetic medicine information and make sure no API keys, personal details, or private medical information are visible.

## Author

**Name:** [Add your name here]
