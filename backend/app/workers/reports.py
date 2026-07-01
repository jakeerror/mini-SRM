"""Background purchase report (SPEC §7.2).

RQ workers run sync functions, so the entrypoint wraps an async aggregation in
asyncio.run. The CSV is returned as the job result; RQ stores it in Redis with
result_ttl, and the API serves it from there.
"""

import asyncio
import csv
import io
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import AsyncSessionLocal
from app.models import PurchaseOrder, PurchaseRequest, RequestItem

_COLUMNS = [
    "request_id",
    "status",
    "supplier",
    "material",
    "quantity",
    "expected_price",
    "line_total",
    "order_date",
    "delivery_status",
]


async def build_report_csv(
    db: AsyncSession, date_from: date, date_to: date
) -> str:
    """One row per request item of orders placed within [date_from, date_to]."""
    stmt = (
        select(PurchaseOrder)
        .where(PurchaseOrder.order_date >= date_from)
        .where(PurchaseOrder.order_date <= date_to)
        .options(
            selectinload(PurchaseOrder.supplier),
            selectinload(PurchaseOrder.request)
            .selectinload(PurchaseRequest.items)
            .selectinload(RequestItem.material),
        )
        .order_by(PurchaseOrder.id)
    )
    orders = (await db.execute(stmt)).scalars().all()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(_COLUMNS)
    for order in orders:
        request = order.request
        for item in request.items:
            line_total = (item.quantity * item.expected_price).quantize(Decimal("0.01"))
            writer.writerow(
                [
                    request.id,
                    request.status.value,
                    order.supplier.name,
                    item.material.name,
                    item.quantity,
                    item.expected_price,
                    line_total,
                    order.order_date.isoformat(),
                    order.delivery_status.value,
                ]
            )
    return buffer.getvalue()


async def _agenerate(date_from: date, date_to: date) -> str:
    async with AsyncSessionLocal() as db:
        return await build_report_csv(db, date_from, date_to)


def generate_purchase_report(date_from_iso: str, date_to_iso: str) -> str:
    """RQ entrypoint. Args are ISO date strings (JSON-serializable)."""
    return asyncio.run(
        _agenerate(date.fromisoformat(date_from_iso), date.fromisoformat(date_to_iso))
    )
