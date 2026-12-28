from io import BytesIO
from uuid import uuid4

import pytest
from PIL import Image

from backend.app.utils.barcode import (
    build_qr_payload,
    generate_barcode,
    generate_qr_code,
    parse_qr_payload,
    validate_barcode,
)


def test_valid_barcode():
    assert validate_barcode("DEMO-001") == "DEMO-001"


def test_barcode_whitespace():
    assert validate_barcode(" DEMO-001 ") == "DEMO-001"


@pytest.mark.parametrize(
    "value",
    ["", "   ", "A" * 101, "ABC\nDEF", "ABC\u00e9"],
)
def test_invalid_barcode(value):
    with pytest.raises(ValueError):
        validate_barcode(value)


def test_generate_barcode():
    data = generate_barcode("DEMO-001-01")
    assert data.startswith(bytes.fromhex("89504e470d0a1a0a"))


def test_barcode_png_image():
    with Image.open(BytesIO(generate_barcode("DEMO-001"))) as image:
        assert image.format == "PNG"
        assert image.width > 0
        assert image.height > 0
        image.verify()


def test_generate_qr():
    data = generate_qr_code("smartlib:test")
    assert data.startswith(bytes.fromhex("89504e470d0a1a0a"))


def test_qr_png_image():
    with Image.open(BytesIO(generate_qr_code("smartlib:test"))) as image:
        assert image.format == "PNG"
        assert image.width == image.height
        image.verify()


def test_qr_payload():
    copy_id = uuid4()
    assert build_qr_payload(copy_id) == f"smartlib:copy:{copy_id}"


def test_qr_round_trip():
    copy_id = uuid4()
    assert parse_qr_payload(build_qr_payload(copy_id)) == copy_id


@pytest.mark.parametrize(
    "value",
    ["", "invalid", "smartlib:copy:invalid", "other:123"],
)
def test_invalid_qr_payload(value):
    with pytest.raises(ValueError):
        parse_qr_payload(value)


def test_empty_qr_content():
    with pytest.raises(ValueError):
        generate_qr_code("")


def test_large_qr_content():
    with pytest.raises(ValueError):
        generate_qr_code("A" * 1001)
