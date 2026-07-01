from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import NotFoundError
from app.models import DeliveryStatus, PurchaseOrder


async def get(db: AsyncSession, order_id: int) -> PurchaseOrder:
    stmt = (
        select(PurchaseOrder)
        .where(PurchaseOrder.id == order_id)
        .options(selectinload(PurchaseOrder.supplier))
    )
    order = (await db.execute(stmt)).scalar_one_or_none()
    if order is None:
        raise NotFoundError(f"Order {order_id} not found")
    return order


async def list_(
    db: AsyncSession,
    *,
    delivery_status: DeliveryStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> Sequence[PurchaseOrder]:
    stmt = select(PurchaseOrder).options(selectinload(PurchaseOrder.supplier))
    if delivery_status is not None:
        stmt = stmt.where(PurchaseOrder.delivery_status == delivery_status)
    stmt = stmt.order_by(PurchaseOrder.id.desc()).limit(limit).offset(offset)
    return (await db.execute(stmt)).scalars().all()
