from io import BytesIO
from uuid import uuid4

import pytest
from PIL import Image

from backend.tests.integration import test_inventory_api as inventory_api

context = inventory_api.context
inventory = inventory_api.inventory
request = inventory_api.request
assert_status = inventory_api.assert_status
create_copy = inventory_api.create_copy


@pytest.mark.parametrize("label_type", ["barcode", "qr"])
def test_label_generation(inventory, label_type):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "GET",
        f"/labels/{copy['id']}/{label_type}",
        role="librarian",
    )

    assert_status(response, 200)
    assert response.headers["content-type"] == "image/png"

    with Image.open(BytesIO(response.content)) as image:
        assert image.format == "PNG"
        image.verify()


@pytest.mark.parametrize("label_type", ["barcode", "qr"])
def test_student_label_access(inventory, label_type):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "GET",
        f"/labels/{copy['id']}/{label_type}",
        role="student",
    )

    assert_status(response, 200)


@pytest.mark.parametrize("label_type", ["barcode", "qr"])
def test_cross_university_label_access(inventory, label_type):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "GET",
        f"/labels/{copy['id']}/{label_type}",
        role="foreign_student",
    )

    assert_status(response, 403)


@pytest.mark.parametrize("label_type", ["barcode", "qr"])
def test_label_not_found(inventory, label_type):
    response = request(
        inventory,
        "GET",
        f"/labels/{uuid4()}/{label_type}",
    )

    assert_status(response, 404)


def test_resolve_qr(inventory):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "GET",
        "/labels/resolve",
        params={"payload": f"smartlib:copy:{copy['id']}"},
    )

    assert_status(response, 200)
    assert response.json()["id"] == copy["id"]


def test_resolve_invalid_qr(inventory):
    response = request(
        inventory,
        "GET",
        "/labels/resolve",
        params={"payload": "invalid-qr-code"},
    )

    assert_status(response, 400)


def test_resolve_foreign_qr(inventory):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "GET",
        "/labels/resolve",
        role="foreign_student",
        params={"payload": f"smartlib:copy:{copy['id']}"},
    )

    assert_status(response, 403)


def test_unauthenticated_label_request(inventory):
    response = inventory["client"].get(f"/api/v1/labels/{uuid4()}/qr")

    assert_status(response, 401)


def test_label_cache_policy(inventory):
    copy = create_copy(inventory)

    response = request(
        inventory,
        "GET",
        f"/labels/{copy['id']}/barcode",
    )

    assert_status(response, 200)
    assert response.headers["cache-control"] == "private, no-store"
