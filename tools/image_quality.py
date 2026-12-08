"""Deterministic image upload validation and OpenCV quality checks (FR-01 to FR-03)."""

from __future__ import annotations

import io
from typing import Tuple

import cv2
import numpy as np
from PIL import Image

from schemas.label import ImageQualityResult
from utils.config import ALLOWED_IMAGE_EXTENSIONS, MAX_UPLOAD_BYTES, MAX_UPLOAD_MB

MIN_WIDTH = 320
MIN_HEIGHT = 240
MIN_BLUR_VARIANCE = 55.0
MIN_BRIGHTNESS = 45.0
MAX_BRIGHTNESS = 235.0


def validate_uploaded_image(
    filename: str, raw_bytes: bytes
) -> Tuple[bool, str, Image.Image | None]:
    """Validate extension, file size (<= 10 MB), and decode as PIL Image."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        return (
            False,
            f"Unsupported file type '.{ext or 'unknown'}'. Please upload JPG, JPEG, PNG, or WEBP.",
            None,
        )

    size = len(raw_bytes)
    if size == 0:
        return False, "The uploaded file is empty. Please select a valid image.", None
    if size > MAX_UPLOAD_BYTES:
        return (
            False,
            f"File is too large ({size / (1024 * 1024):.1f} MB). Maximum allowed size is {MAX_UPLOAD_MB} MB.",
            None,
        )

    try:
        image = Image.open(io.BytesIO(raw_bytes))
        image.verify()
        image = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        return True, "Valid image", image
    except Exception:
        return False, "Could not read this image file. Please try another photo.", None


def check_image_quality(image: Image.Image, file_size_bytes: int = 0) -> ImageQualityResult:
    """Measure resolution, brightness, and sharpness (Laplacian variance) using OpenCV."""
    rgb = np.array(image.convert("RGB"))
    height, width = rgb.shape[:2]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(np.mean(gray))

    issues: list[str] = []
    tips: list[str] = []

    if width < MIN_WIDTH or height < MIN_HEIGHT:
        issues.append(f"Low resolution ({width}x{height}px)")
        tips.append("move closer to the medicine label so the text fills more of the frame")

    if blur_score < MIN_BLUR_VARIANCE:
        issues.append(f"Image appears blurry (sharpness {blur_score:.1f})")
        tips.append("hold the camera steady and tap to focus on the printed text")

    if brightness < MIN_BRIGHTNESS:
        issues.append(f"Image is too dark (brightness {brightness:.0f}/255)")
        tips.append("take the photo in brighter light or near a window")
    elif brightness > MAX_BRIGHTNESS:
        issues.append(f"Image is overexposed / has strong glare (brightness {brightness:.0f}/255)")
        tips.append("tilt the strip slightly to avoid flash or overhead light glare")

    passed = len(issues) == 0
    guidance = (
        "Image quality looks good."
        if passed
        else "Please retake the photo: " + "; ".join(tips) + "."
    )

    return ImageQualityResult(
        passed=passed,
        blur_score=round(blur_score, 2),
        brightness=round(brightness, 2),
        width=width,
        height=height,
        file_size_bytes=file_size_bytes,
        issues=issues,
        guidance=guidance,
    )
