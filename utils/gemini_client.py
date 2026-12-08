"""Official google-genai SDK wrapper with retries, timeouts, and structured JSON output."""

from __future__ import annotations

import time
from typing import Any, Optional, Type, TypeVar

from PIL import Image
from pydantic import BaseModel

from utils.config import get_gemini_model, get_google_api_key

T = TypeVar("T", bound=BaseModel)


class GeminiClientError(RuntimeError):
    """User-friendly wrapper for Gemini API failures (never leaks raw traces)."""


def _build_client() -> Any:
    api_key = get_google_api_key()
    if not api_key:
        raise GeminiClientError(
            "Missing GOOGLE_API_KEY. Add it to your .env file or Streamlit secrets to run AI analysis."
        )
    try:
        from google import genai
    except ImportError as exc:
        raise GeminiClientError(
            "The google-genai package is not installed. Run: pip install -r requirements.txt"
        ) from exc
    return genai.Client(api_key=api_key)


def generate_structured(
    contents: list[Any],
    response_schema: Type[T],
    system_instruction: str,
    temperature: float = 0.1,
    max_retries: int = 2,
) -> T:
    """Call Gemini with Pydantic response_schema and safe retries."""
    from google.genai import types

    client = _build_client()
    model = get_gemini_model()
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        response_mime_type="application/json",
        response_schema=response_schema,
        temperature=temperature,
    )

    last_error: Optional[Exception] = None
    for attempt in range(max_retries + 1):
        try:
            response = client.models.generate_content(
                model=model,
                contents=contents,
                config=config,
            )
            if getattr(response, "parsed", None) is not None:
                parsed = response.parsed
                if isinstance(parsed, response_schema):
                    return parsed
                return response_schema.model_validate(parsed)
            if response.text:
                return response_schema.model_validate_json(response.text)
            raise GeminiClientError("Empty structured response received from Gemini.")
        except GeminiClientError:
            raise
        except Exception as exc:
            last_error = exc
            if attempt < max_retries:
                time.sleep(0.8 * (attempt + 1))

    raise GeminiClientError(
        f"Unable to complete AI analysis right now ({type(last_error).__name__}). Please try again."
    )


def generate_text(
    contents: list[Any],
    system_instruction: str,
    temperature: float = 0.2,
    max_retries: int = 2,
) -> str:
    """Call Gemini for plain text generation with safe retries."""
    from google.genai import types

    client = _build_client()
    model = get_gemini_model()
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
    )

    last_error: Optional[Exception] = None
    for attempt in range(max_retries + 1):
        try:
            response = client.models.generate_content(
                model=model,
                contents=contents,
                config=config,
            )
            text = (response.text or "").strip()
            if text:
                return text
            raise GeminiClientError("Empty response received from Gemini.")
        except GeminiClientError:
            raise
        except Exception as exc:
            last_error = exc
            if attempt < max_retries:
                time.sleep(0.8 * (attempt + 1))

    raise GeminiClientError(
        f"Unable to reach the AI service right now ({type(last_error).__name__}). Please try again."
    )


def pil_image_part(image: Image.Image) -> Image.Image:
    """Return an RGB PIL image suitable for google-genai multimodal contents."""
    if image.mode not in ("RGB", "RGBA"):
        return image.convert("RGB")
    return image
