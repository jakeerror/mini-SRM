"""Material CRUD. Redis caching + invalidation is layered on in step 5
(see app/services/materials_cache.py); this module stays cache-agnostic."""

from collections.abc import Sequence

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models import Material
from app.schemas.material import MaterialCreate, MaterialUpdate


async def get(db: AsyncSession, material_id: int) -> Material:
    material = await db.get(Material, material_id)
    if material is None:
        raise NotFoundError(f"Material {material_id} not found")
    return material


async def list_(
    db: AsyncSession,
    *,
    category: str | None = None,
    q: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> Sequence[Material]:
    stmt = select(Material)
    if category:
        stmt = stmt.where(Material.category == category)
    if q:
        pattern = f"%{q}%"
        stmt = stmt.where(or_(Material.name.ilike(pattern), Material.category.ilike(pattern)))
    stmt = stmt.order_by(Material.name).limit(limit).offset(offset)
    return (await db.execute(stmt)).scalars().all()


async def create(db: AsyncSession, payload: MaterialCreate) -> Material:
    material = Material(**payload.model_dump())
    db.add(material)
    await db.commit()
    await db.refresh(material)
    return material


async def update(db: AsyncSession, material_id: int, payload: MaterialUpdate) -> Material:
    material = await get(db, material_id)
    for field, value in payload.model_dump().items():
        setattr(material, field, value)
    await db.commit()
    await db.refresh(material)
    return material


async def soft_delete(db: AsyncSession, material_id: int) -> None:
    """SPEC: materials are soft-deleted (is_active=false), never removed."""
    material = await get(db, material_id)
    material.is_active = False
    await db.commit()
