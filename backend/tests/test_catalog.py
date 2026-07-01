"""Tests for materials & suppliers CRUD, role enforcement, soft-delete."""

API = "/api/v1"


async def test_requester_cannot_create_material(client, requester_headers):
    r = await client.post(
        f"{API}/materials",
        headers=requester_headers,
        json={"name": "X", "unit": "шт", "category": "C", "base_price": "1.00"},
    )
    assert r.status_code == 403


async def test_approver_creates_and_soft_deletes_material(client, approver_headers):
    r = await client.post(
        f"{API}/materials",
        headers=approver_headers,
        json={"name": "Гвозди", "unit": "кг", "category": "Крепёж", "base_price": "120.00"},
    )
    assert r.status_code == 201, r.text
    mid = r.json()["id"]

    r = await client.delete(f"{API}/materials/{mid}", headers=approver_headers)
    assert r.status_code == 204

    # Soft delete: row still exists but is inactive.
    r = await client.get(f"{API}/materials/{mid}", headers=approver_headers)
    assert r.status_code == 200
    assert r.json()["is_active"] is False


async def test_material_negative_price_rejected(client, approver_headers):
    r = await client.post(
        f"{API}/materials",
        headers=approver_headers,
        json={"name": "X", "unit": "шт", "category": "C", "base_price": "-1.00"},
    )
    assert r.status_code == 422


async def test_supplier_invalid_inn_rejected(client, approver_headers):
    r = await client.post(
        f"{API}/suppliers", headers=approver_headers, json={"name": "S", "inn": "123"}
    )
    assert r.status_code == 422


async def test_supplier_duplicate_inn_conflict(client, approver_headers, seed):
    # seed already created INN 7701234567
    r = await client.post(
        f"{API}/suppliers", headers=approver_headers, json={"name": "Dup", "inn": "7701234567"}
    )
    assert r.status_code == 409


async def test_delete_supplier_referenced_by_order_conflicts(
    client, requester_headers, approver_headers, seed
):
    # Build a request and place an order against the seeded supplier.
    r = await client.post(
        f"{API}/requests",
        headers=requester_headers,
        json={"items": [{"material_id": seed["material_id"], "quantity": "1", "expected_price": "1.00"}]},
    )
    rid = r.json()["id"]
    await client.post(f"{API}/requests/{rid}/transition", headers=requester_headers, json={"action": "submit"})
    await client.post(f"{API}/requests/{rid}/transition", headers=approver_headers, json={"action": "approve"})
    await client.post(
        f"{API}/requests/{rid}/transition",
        headers=approver_headers,
        json={"action": "place_order", "supplier_id": seed["supplier_id"]},
    )
    r = await client.delete(f"{API}/suppliers/{seed['supplier_id']}", headers=approver_headers)
    assert r.status_code == 409
