"""Tests for report generation logic and endpoint guards.

The RQ enqueue → worker → download round-trip needs a live Redis + worker and is
exercised via docker compose (step 7). Here we test the CSV aggregation directly
and the endpoint's validation / authorization guards.
"""

from datetime import date

from app.workers.reports import build_report_csv

API = "/api/v1"

_HEADER = (
    "request_id,status,supplier,material,quantity,"
    "expected_price,line_total,order_date,delivery_status"
)


async def _order_a_request(client, requester_headers, approver_headers, seed):
    r = await client.post(
        f"{API}/requests",
        headers=requester_headers,
        json={"items": [{"material_id": seed["material_id"], "quantity": "2", "expected_price": "450.00"}]},
    )
    rid = r.json()["id"]
    for headers, body in [
        (requester_headers, {"action": "submit"}),
        (approver_headers, {"action": "approve"}),
        (approver_headers, {"action": "place_order", "supplier_id": seed["supplier_id"]}),
    ]:
        r = await client.post(f"{API}/requests/{rid}/transition", headers=headers, json=body)
        assert r.status_code == 200, r.text
    return rid


async def test_build_report_csv_contains_ordered_rows(
    client, requester_headers, approver_headers, seed, sessionmaker_
):
    await _order_a_request(client, requester_headers, approver_headers, seed)
    async with sessionmaker_() as db:
        csv_text = await build_report_csv(db, date.today(), date.today())
    lines = csv_text.strip().splitlines()
    assert lines[0] == _HEADER
    assert len(lines) == 2
    row = lines[1]
    assert "СтройБаза" in row
    assert "Цемент" in row
    assert "900.00" in row  # line_total = 2 * 450.00


async def test_build_report_csv_empty_range_has_header_only(sessionmaker_):
    async with sessionmaker_() as db:
        csv_text = await build_report_csv(db, date(2000, 1, 1), date(2000, 1, 2))
    assert csv_text.strip() == _HEADER


async def test_report_rejects_inverted_date_range(client, approver_headers):
    r = await client.post(
        f"{API}/reports/purchases",
        headers=approver_headers,
        json={"date_from": "2026-02-01", "date_to": "2026-01-01"},
    )
    assert r.status_code == 422


async def test_report_requires_approver(client, requester_headers):
    r = await client.post(
        f"{API}/reports/purchases",
        headers=requester_headers,
        json={"date_from": "2026-01-01", "date_to": "2026-02-01"},
    )
    assert r.status_code == 403
