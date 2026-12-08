"""Text-to-speech playback helper using gTTS (FR-16)."""

from __future__ import annotations

import io
from typing import Optional

LANGUAGE_CODES = {
    "English": "en",
    "Telugu": "te",
    "Hindi": "hi",
}


def text_to_speech(text: str, language: str = "English") -> Optional[bytes]:
    """Convert explanation text to MP3 bytes for st.audio playback."""
    cleaned = (text or "").strip()
    if not cleaned:
        return None
    # Strip markdown symbols so speech sounds natural
    for token in ("**", "__", "##", "# ", "* ", "- ", "🚨", "⚠️", "✅"):
        cleaned = cleaned.replace(token, " ")

    lang_code = LANGUAGE_CODES.get(language, "en")
    try:
        from gtts import gTTS

        buf = io.BytesIO()
        tts = gTTS(text=cleaned, lang=lang_code, slow=False)
        tts.write_to_fp(buf)
        buf.seek(0)
        return buf.read()
    except Exception:
        return None
