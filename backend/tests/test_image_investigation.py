"""
Pytest tests for POST /api/investigate/image validation and image_reader.
"""

import io
import sys
from pathlib import Path
from unittest.mock import patch

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from PIL import Image

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.api.routes import router  # noqa: E402
from app.main import app  # noqa: E402
from app.services.image_reader import MAX_IMAGE_BYTES  # noqa: E402

client = TestClient(app)


def _make_valid_png_bytes() -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (64, 64), color=(255, 255, 255))
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_valid_png_upload_accepted() -> None:
    png_bytes = _make_valid_png_bytes()

    with patch("app.api.routes.extract_text_from_image", return_value="Nepal Standard Time is UTC+05:45."), patch(
        "app.api.routes.run_investigation"
    ) as mock_run, patch("app.api.routes.create_investigation") as mock_create:
        resp = client.post(
            "/api/investigate/image",
            files={"file": ("screenshot.png", png_bytes, "image/png")},
            data={"language": "en"},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert "investigation_id" in body
    mock_create.assert_called_once()
    kwargs = mock_create.call_args.kwargs
    assert kwargs["original_input"] == "[Image upload]"
    assert kwargs["input_type"] == "image"
    assert kwargs["language"] == "en"
    mock_run.assert_called_once()


def test_exe_renamed_to_png_rejected() -> None:
    fake_exe = b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff\x00\x00"
    resp = client.post(
        "/api/investigate/image",
        files={"file": ("innocent.png", fake_exe, "image/png")},
        data={"language": "en"},
    )
    assert resp.status_code == 400
    assert "error" in resp.json()


def test_oversized_file_over_5mb_rejected() -> None:
    oversized = b"\x89PNG\r\n\x1a\n" + (b"\x00" * MAX_IMAGE_BYTES)
    resp = client.post(
        "/api/investigate/image",
        files={"file": ("huge.png", oversized, "image/png")},
        data={"language": "en"},
    )
    assert resp.status_code == 400
    assert "5 MB" in resp.json()["error"]


def test_empty_file_rejected() -> None:
    resp = client.post(
        "/api/investigate/image",
        files={"file": ("empty.png", b"", "image/png")},
        data={"language": "en"},
    )
    assert resp.status_code == 400
    assert "empty" in resp.json()["error"].lower()


def test_investigate_image_route_registered_once() -> None:
    matching_routes = [
        route
        for route in router.routes
        if isinstance(route, APIRoute)
        and route.path in {"/investigate/image", "/api/investigate/image"}
        and "POST" in (route.methods or set())
    ]
    assert len(matching_routes) == 1
