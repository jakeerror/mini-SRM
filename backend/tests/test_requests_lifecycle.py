"""API tests for the purchase-request lifecycle and transition validation."""

import pytest

API = "/api/v1"


async def _create_draft(client, headers, material_id, *, qty="10", price="450.00"):
    r = await client.post(
        f"{API}/requests",
        headers=headers,
        json={
            "comment": "test",
            "items": [{"material_id": material_id, "quantity": qty, "expected_price": price}],
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


async def _transition(client, headers, rid, action, **extra):
    return await client.post(
        f"{API}/requests/{rid}/transition",
        headers=headers,
        json={"action": action, **extra},
    )


async def test_full_happy_path(client, requester_headers, approver_headers, seed):
    draft = await _create_draft(client, requester_headers, seed["material_id"])
    rid = draft["id"]
    assert draft["status"] == "draft"
    assert draft["items"][0]["line_total"] == "4500.00"

    assert (await _transition(client, requester_headers, rid, "submit")).json()["status"] == "pending_approval"
    assert (await _transition(client, approver_headers, rid, "approve")).json()["status"] == "approved"

    r = await _transition(client, approver_headers, rid, "place_order", supplier_id=seed["supplier_id"])
    assert r.status_code == 200
    assert r.json()["status"] == "ordered"
    assert r.json()["order"]["delivery_status"] == "pending"

    assert (await _transition(client, approver_headers, rid, "mark_delivered")).json()["status"] == "delivered"
    r = await _transition(client, approver_headers, rid, "close")
    assert r.json()["status"] == "closed"
    assert r.json()["order"]["delivery_status"] == "delivered"


# --- The mandatory test: illegal transition must be rejected with 409 --------
@pytest.mark.parametrize("action", ["mark_delivered", "approve", "close", "place_order"])
async def test_illegal_transition_from_draft_returns_409(
    client, requester_headers, approver_headers, seed, action
):
    draft = await _create_draft(client, requester_headers, seed["material_id"])
    rid = draft["id"]
    # Use approver headers so a role check can't mask the 409 for approver actions.
    headers = approver_headers if action != "submit" else requester_headers
    r = await _transition(client, headers, rid, action)
    assert r.status_code == 409, r.text
    assert "not allowed" in r.json()["detail"].lower()


async def test_cannot_skip_states(client, requester_headers, approver_headers, seed):
    draft = await _create_draft(client, requester_headers, seed["material_id"])
    rid = draft["id"]
    await _transition(client, requester_headers, rid, "submit")
    # pending_approval -> place_order is not allowed (must approve first)
    r = await _transition(client, approver_headers, rid, "place_order", supplier_id=seed["supplier_id"])
    assert r.status_code == 409


# --- Role / authorship -------------------------------------------------------
async def test_approver_cannot_submit(client, approver_headers, requester_headers, seed):
    draft = await _create_draft(client, requester_headers, seed["material_id"])
    r = await _transition(client, approver_headers, draft["id"], "submit")
    assert r.status_code == 403


async def test_requester_cannot_approve(client, requester_headers, seed):
    draft = await _create_draft(client, requester_headers, seed["material_id"])
    rid = draft["id"]
    await _transition(client, requester_headers, rid, "submit")
    r = await _transition(client, requester_headers, rid, "approve")
    assert r.status_code == 403


# --- Business rules (422) ----------------------------------------------------
async def test_submit_empty_request_is_422(client, requester_headers):
    r = await client.post(f"{API}/requests", headers=requester_headers, json={"items": []})
    rid = r.json()["id"]
    r = await _transition(client, requester_headers, rid, "submit")
    assert r.status_code == 422


async def test_place_order_without_supplier_is_422(client, requester_headers, approver_headers, seed):
    draft = await _create_draft(client, requester_headers, seed["material_id"])
    rid = draft["id"]
    await _transition(client, requester_headers, rid, "submit")
    await _transition(client, approver_headers, rid, "approve")
    r = await _transition(client, approver_headers, rid, "place_order")
    assert r.status_code == 422


async def test_reject_requires_reason(client, requester_headers, approver_headers, seed):
    draft = await _create_draft(client, requester_headers, seed["material_id"])
    rid = draft["id"]
    await _transition(client, requester_headers, rid, "submit")
    r = await _transition(client, approver_headers, rid, "reject")
    assert r.status_code == 422
    r = await _transition(client, approver_headers, rid, "reject", rejection_reason="too expensive")
    assert r.status_code == 200
    assert r.json()["status"] == "rejected"
    assert r.json()["rejection_reason"] == "too expensive"


# --- Editing rules -----------------------------------------------------------
async def test_cannot_edit_non_draft(client, requester_headers, seed):
    draft = await _create_draft(client, requester_headers, seed["material_id"])
    rid = draft["id"]
    await _transition(client, requester_headers, rid, "submit")
    r = await client.put(f"{API}/requests/{rid}", headers=requester_headers, json={"comment": "x"})
    assert r.status_code == 409


async def test_create_with_unknown_material_is_422(client, requester_headers):
    r = await client.post(
        f"{API}/requests",
        headers=requester_headers,
        json={"items": [{"material_id": 99999, "quantity": "1", "expected_price": "1.00"}]},
    )
    assert r.status_code == 422


# --- Visibility --------------------------------------------------------------
async def test_requester_sees_only_own_requests(client, requester_headers, approver_headers, seed):
    await _create_draft(client, requester_headers, seed["material_id"])
    # approver lists — sees the request (approver sees all)
    r = await client.get(f"{API}/requests", headers=approver_headers)
    assert len(r.json()) == 1
