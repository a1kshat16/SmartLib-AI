from uuid import UUID

from fastapi import APIRouter, Query, Response

from backend.app.core.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from backend.app.core.exceptions import ValidationError
from backend.app.schemas.inventory import BookCopyResponse
from backend.app.services.library.inventory_service import (
    InventoryService,
)
from backend.app.utils.barcode import (
    build_qr_payload,
    generate_barcode,
    generate_qr_code,
    parse_qr_payload,
)

router = APIRouter(
    prefix="/labels",
    tags=["Barcode and QR Management"],
)


@router.get(
    "/{copy_id}/barcode",
    response_class=Response,
    responses={
        200: {
            "content": {"image/png": {}},
            "description": "Code 128 barcode image",
        },
    },
)
def get_barcode_image(
    copy_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    copy = InventoryService(db).get_copy(actor, copy_id)

    try:
        image = generate_barcode(copy.barcode)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc

    return Response(
        content=image,
        media_type="image/png",
        headers={
            "Content-Disposition": (f"inline; filename=barcode-{copy.id}.png"),
            "Cache-Control": "private, no-store",
        },
    )


@router.get(
    "/{copy_id}/qr",
    response_class=Response,
    responses={
        200: {
            "content": {"image/png": {}},
            "description": "SmartLib QR code image",
        },
    },
)
def get_qr_image(
    copy_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    copy = InventoryService(db).get_copy(actor, copy_id)

    image = generate_qr_code(build_qr_payload(copy.id))

    return Response(
        content=image,
        media_type="image/png",
        headers={
            "Content-Disposition": (f"inline; filename=qr-{copy.id}.png"),
            "Cache-Control": "private, no-store",
        },
    )


@router.get(
    "/resolve",
    response_model=BookCopyResponse,
)
def resolve_qr(
    actor: CurrentUser,
    db: DatabaseSession,
    payload: str = Query(
        min_length=1,
        max_length=200,
    ),
):
    try:
        copy_id = parse_qr_payload(payload)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc

    return InventoryService(db).get_copy(
        actor,
        copy_id,
    )
