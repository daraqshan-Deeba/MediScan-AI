import io
import numpy as np
from PIL import Image

from tools.image_quality import check_image_quality, validate_uploaded_image


def _image_to_bytes(img: Image.Image, fmt: str = "PNG") -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def test_validate_uploaded_image_rejects_bad_type_and_oversize():
    ok, msg, img = validate_uploaded_image("script.exe", b"hello")
    assert not ok
    assert img is None
    assert "Unsupported file type" in msg

    ok_big, msg_big, _ = validate_uploaded_image("photo.jpg", b"x" * (10 * 1024 * 1024 + 1))
    assert not ok_big
    assert "too large" in msg_big


def test_check_image_quality_detects_dark_and_sharp_images():
    # Dark blurry flat image
    dark = Image.fromarray(np.full((400, 400, 3), 15, dtype=np.uint8))
    res_dark = check_image_quality(dark)
    assert not res_dark.passed
    assert len(res_dark.issues) >= 1

    # Sharp high-contrast patterned image
    arr = np.full((480, 640, 3), 200, dtype=np.uint8)
    arr[50:430:4, 50:590:4] = 20
    sharp = Image.fromarray(arr)
    res_sharp = check_image_quality(sharp)
    assert res_sharp.passed
