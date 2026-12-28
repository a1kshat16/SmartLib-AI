from io import BytesIO
from uuid import UUID

import qrcode
from barcode import Code128
from barcode.writer import ImageWriter
from qrcode.constants import ERROR_CORRECT_M


def validate_barcode(value: str) -> str:
    value = value.strip()

    if not value:
        raise ValueError("Barcode cannot be empty")

    if len(value) > 100:
        raise ValueError("Barcode exceeds 100 characters")

    if any(ord(char) < 32 or ord(char) > 126 for char in value):
        raise ValueError("Barcode must contain printable ASCII characters")

    return value


def generate_barcode(value: str) -> bytes:
    value = validate_barcode(value)

    buffer = BytesIO()

    barcode = Code128(
        value,
        writer=ImageWriter(),
    )

    barcode.write(
        buffer,
        options={
            "module_width": 0.25,
            "module_height": 15.0,
            "quiet_zone": 6.5,
            "font_size": 10,
            "text_distance": 3.0,
            "write_text": True,
            "dpi": 300,
        },
    )

    return buffer.getvalue()


def build_qr_payload(copy_id: UUID) -> str:
    return f"smartlib:copy:{copy_id}"


def generate_qr_code(value: str) -> bytes:
    if not value.strip():
        raise ValueError("QR payload cannot be empty")

    if len(value.encode("utf-8")) > 1000:
        raise ValueError("QR payload exceeds maximum length")

    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )

    qr.add_data(value)
    qr.make(fit=True)

    image = qr.make_image(
        fill_color="black",
        back_color="white",
    )

    buffer = BytesIO()
    image.save(buffer, format="PNG")

    return buffer.getvalue()


def parse_qr_payload(value: str) -> UUID:
    prefix = "smartlib:copy:"

    if not value.startswith(prefix):
        raise ValueError("Invalid SmartLib QR payload")

    try:
        return UUID(value[len(prefix) :])
    except ValueError as exc:
        raise ValueError("Invalid book copy identifier") from exc
