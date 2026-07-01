from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.models import PurchaseOrder, Supplier
from app.schemas.supplier import SupplierCreate, SupplierUpdate


async def get(db: AsyncSession, supplier_id: int) -> Supplier:
    supplier = await db.get(Supplier, supplier_id)
    if supplier is None:
        raise NotFoundError(f"Supplier {supplier_id} not found")
    return supplier


async def list_(
    db: AsyncSession, *, q: str | None = None, limit: int = 50, offset: int = 0
) -> Sequence[Supplier]:
    stmt = select(Supplier)
    if q:
        pattern = f"%{q}%"
        stmt = stmt.where(or_(Supplier.name.ilike(pattern), Supplier.inn.ilike(pattern)))
    stmt = stmt.order_by(Supplier.name).limit(limit).offset(offset)
    return (await db.execute(stmt)).scalars().all()


async def create(db: AsyncSession, payload: SupplierCreate) -> Supplier:
    supplier = Supplier(**payload.model_dump())
    db.add(supplier)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError(f"Supplier with INN {payload.inn} already exists") from exc
    await db.refresh(supplier)
    return supplier


async def update(db: AsyncSession, supplier_id: int, payload: SupplierUpdate) -> Supplier:
    supplier = await get(db, supplier_id)
    for field, value in payload.model_dump().items():
        setattr(supplier, field, value)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError(f"Supplier with INN {payload.inn} already exists") from exc
    await db.refresh(supplier)
    return supplier


async def delete(db: AsyncSession, supplier_id: int) -> None:
    supplier = await get(db, supplier_id)
    referenced = await db.scalar(
        select(func.count()).select_from(PurchaseOrder).where(
            PurchaseOrder.supplier_id == supplier_id
        )
    )
    if referenced:
        raise ConflictError("Supplier is referenced by existing orders")
    await db.delete(supplier)
    await db.commit()
