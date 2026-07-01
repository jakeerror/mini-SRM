from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_approver
from app.db.session import get_db
from app.schemas.supplier import SupplierCreate, SupplierRead, SupplierUpdate
from app.services import suppliers as svc

router = APIRouter(prefix="/suppliers", tags=["suppliers"])


@router.get("", response_model=list[SupplierRead], dependencies=[Depends(get_current_user)])
async def list_suppliers(
    q: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> list[SupplierRead]:
    return await svc.list_(db, q=q, limit=limit, offset=offset)


@router.get("/{supplier_id}", response_model=SupplierRead, dependencies=[Depends(get_current_user)])
async def get_supplier(supplier_id: int, db: AsyncSession = Depends(get_db)) -> SupplierRead:
    return await svc.get(db, supplier_id)


@router.post(
    "",
    response_model=SupplierRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_approver)],
)
async def create_supplier(
    payload: SupplierCreate, db: AsyncSession = Depends(get_db)
) -> SupplierRead:
    return await svc.create(db, payload)


@router.put("/{supplier_id}", response_model=SupplierRead, dependencies=[Depends(require_approver)])
async def update_supplier(
    supplier_id: int, payload: SupplierUpdate, db: AsyncSession = Depends(get_db)
) -> SupplierRead:
    return await svc.update(db, supplier_id, payload)


@router.delete(
    "/{supplier_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_approver)],
)
async def delete_supplier(supplier_id: int, db: AsyncSession = Depends(get_db)) -> None:
    await svc.delete(db, supplier_id)
