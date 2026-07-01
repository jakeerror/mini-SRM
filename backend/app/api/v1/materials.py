from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_approver
from app.db.session import get_db
from app.schemas.material import MaterialCreate, MaterialRead, MaterialUpdate
from app.services import materials as svc
from app.services import materials_cache as cache

router = APIRouter(prefix="/materials", tags=["materials"])


@router.get("", response_model=list[MaterialRead], dependencies=[Depends(get_current_user)])
async def list_materials(
    category: str | None = None,
    q: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> list[MaterialRead]:
    return await cache.list_materials(db, category=category, q=q, limit=limit, offset=offset)


@router.get("/{material_id}", response_model=MaterialRead, dependencies=[Depends(get_current_user)])
async def get_material(material_id: int, db: AsyncSession = Depends(get_db)) -> MaterialRead:
    return await cache.get_material(db, material_id)


@router.post(
    "",
    response_model=MaterialRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_approver)],
)
async def create_material(
    payload: MaterialCreate, db: AsyncSession = Depends(get_db)
) -> MaterialRead:
    material = await svc.create(db, payload)
    await cache.invalidate()
    return material


@router.put("/{material_id}", response_model=MaterialRead, dependencies=[Depends(require_approver)])
async def update_material(
    material_id: int, payload: MaterialUpdate, db: AsyncSession = Depends(get_db)
) -> MaterialRead:
    material = await svc.update(db, material_id, payload)
    await cache.invalidate()
    return material


@router.delete(
    "/{material_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_approver)],
)
async def delete_material(material_id: int, db: AsyncSession = Depends(get_db)) -> None:
    await svc.soft_delete(db, material_id)
    await cache.invalidate()
