from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_approver
from app.db.session import get_db
from app.models import DeliveryStatus
from app.schemas.order import PurchaseOrderRead
from app.services import orders as svc

router = APIRouter(
    prefix="/orders", tags=["orders"], dependencies=[Depends(require_approver)]
)


@router.get("", response_model=list[PurchaseOrderRead])
async def list_orders(
    delivery_status: DeliveryStatus | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> list[PurchaseOrderRead]:
    return await svc.list_(db, delivery_status=delivery_status, limit=limit, offset=offset)


@router.get("/{order_id}", response_model=PurchaseOrderRead)
async def get_order(order_id: int, db: AsyncSession = Depends(get_db)) -> PurchaseOrderRead:
    return await svc.get(db, order_id)
