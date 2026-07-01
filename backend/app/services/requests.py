"""Business logic for purchase requests, incl. the transition engine driver."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
)
from app.models import (
    DeliveryStatus,
    Material,
    PurchaseOrder,
    PurchaseRequest,
    RequestItem,
    RequestStatus,
    StatusTransitionLog,
    Supplier,
    User,
    UserRole,
)
from app.schemas.request import (
    PurchaseRequestCreate,
    PurchaseRequestUpdate,
    RequestItemCreate,
    TransitionRequest,
)
from app.services import transitions as tr

# Eager-load everything a PurchaseRequestRead needs, in one query.
_LOAD_OPTS = (
    selectinload(PurchaseRequest.items).selectinload(RequestItem.material),
    selectinload(PurchaseRequest.order).selectinload(PurchaseOrder.supplier),
)


async def _load(db: AsyncSession, request_id: int) -> PurchaseRequest:
    # populate_existing forces eager loads to overwrite any stale relationship
    # state already in the session's identity map (we keep expire_on_commit=False,
    # so a plain re-select would otherwise reuse the pre-mutation instance).
    stmt = (
        select(PurchaseRequest)
        .where(PurchaseRequest.id == request_id)
        .options(*_LOAD_OPTS)
        .execution_options(populate_existing=True)
    )
    request = (await db.execute(stmt)).scalar_one_or_none()
    if request is None:
        raise NotFoundError(f"PurchaseRequest {request_id} not found")
    return request


async def _validate_materials(
    db: AsyncSession, items: Sequence[RequestItemCreate]
) -> None:
    ids = {i.material_id for i in items}
    if not ids:
        return
    stmt = select(Material.id).where(
        Material.id.in_(ids), Material.is_active.is_(True)
    )
    found = (await db.execute(stmt)).scalars().all()
    missing = ids - set(found)
    if missing:
        raise BusinessRuleError(
            f"Unknown or inactive material id(s): {sorted(missing)}"
        )


# --- Read / list ------------------------------------------------------------
async def get_request(db: AsyncSession, request_id: int, actor: User) -> PurchaseRequest:
    request = await _load(db, request_id)
    _assert_can_view(request, actor)
    return request


async def list_requests(
    db: AsyncSession,
    actor: User,
    *,
    status: RequestStatus | None = None,
    q: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> Sequence[PurchaseRequest]:
    stmt = select(PurchaseRequest).options(*_LOAD_OPTS)
    if actor.role == UserRole.requester:
        stmt = stmt.where(PurchaseRequest.author_id == actor.id)
    if status is not None:
        stmt = stmt.where(PurchaseRequest.status == status)
    if q:
        stmt = stmt.where(PurchaseRequest.comment.ilike(f"%{q}%"))
    stmt = stmt.order_by(PurchaseRequest.id.desc()).limit(limit).offset(offset)
    return (await db.execute(stmt)).scalars().all()


def _assert_can_view(request: PurchaseRequest, actor: User) -> None:
    if actor.role == UserRole.requester and request.author_id != actor.id:
        raise NotFoundError(f"PurchaseRequest {request.id} not found")


# --- Create / update / delete ----------------------------------------------
async def create_request(
    db: AsyncSession, payload: PurchaseRequestCreate, author: User
) -> PurchaseRequest:
    await _validate_materials(db, payload.items)
    request = PurchaseRequest(
        author_id=author.id,
        status=RequestStatus.draft,
        comment=payload.comment,
        items=[
            RequestItem(
                material_id=i.material_id,
                quantity=i.quantity,
                expected_price=i.expected_price,
            )
            for i in payload.items
        ],
    )
    db.add(request)
    await db.commit()
    return await _load(db, request.id)


async def update_request(
    db: AsyncSession, request_id: int, payload: PurchaseRequestUpdate, actor: User
) -> PurchaseRequest:
    request = await _load(db, request_id)
    if request.author_id != actor.id:
        raise PermissionDeniedError("Only the author can edit this request")
    if request.status != RequestStatus.draft:
        raise ConflictError("Only requests in 'draft' can be edited")

    if payload.comment is not None:
        request.comment = payload.comment
    if payload.items is not None:
        await _validate_materials(db, payload.items)
        request.items = [
            RequestItem(
                material_id=i.material_id,
                quantity=i.quantity,
                expected_price=i.expected_price,
            )
            for i in payload.items
        ]
    await db.commit()
    return await _load(db, request.id)


async def delete_request(db: AsyncSession, request_id: int, actor: User) -> None:
    request = await _load(db, request_id)
    if request.author_id != actor.id:
        raise PermissionDeniedError("Only the author can delete this request")
    if request.status != RequestStatus.draft:
        raise ConflictError("Only requests in 'draft' can be deleted")
    await db.delete(request)
    await db.commit()


# --- Transition engine driver (SPEC §5.2) -----------------------------------
async def perform_transition(
    db: AsyncSession, request_id: int, payload: TransitionRequest, actor: User
) -> PurchaseRequest:
    request = await _load(db, request_id)

    # 1. Legality: pure table lookup, no if-chains on status.
    transition = tr.get_transition(request.status, payload.action)
    if transition is None:
        raise ConflictError(
            f"Transition '{payload.action}' is not allowed from status "
            f"'{request.status.value}'"
        )

    # 2. Role.
    if actor.role not in transition.allowed_roles:
        raise PermissionDeniedError(
            f"Role '{actor.role.value}' may not perform '{payload.action}'"
        )

    # 3. Authorship (requester-driven transitions).
    if transition.requires_authorship and request.author_id != actor.id:
        raise PermissionDeniedError("Only the author may perform this transition")

    # 4 + 5. Action-specific checks & side effects, then commit atomically.
    handler = _HANDLERS.get(payload.action)
    if handler is not None:
        await handler(db, request, actor, payload)

    from_status = request.status
    request.status = transition.target
    db.add(
        StatusTransitionLog(
            request_id=request.id,
            from_status=from_status,
            to_status=transition.target,
            action=payload.action,
            actor_id=actor.id,
        )
    )
    await db.commit()
    return await _load(db, request.id)


# --- Per-action handlers ----------------------------------------------------
async def _on_submit(
    db: AsyncSession, request: PurchaseRequest, actor: User, payload: TransitionRequest
) -> None:
    if not request.items:
        raise BusinessRuleError("Cannot submit a request with no items")


async def _on_reject(
    db: AsyncSession, request: PurchaseRequest, actor: User, payload: TransitionRequest
) -> None:
    if not payload.rejection_reason or not payload.rejection_reason.strip():
        raise BusinessRuleError("rejection_reason is required to reject a request")
    request.rejection_reason = payload.rejection_reason.strip()


async def _on_place_order(
    db: AsyncSession, request: PurchaseRequest, actor: User, payload: TransitionRequest
) -> None:
    if payload.supplier_id is None:
        raise BusinessRuleError("supplier_id is required to place an order")
    supplier = await db.get(Supplier, payload.supplier_id)
    if supplier is None:
        raise NotFoundError(f"Supplier {payload.supplier_id} not found")
    db.add(
        PurchaseOrder(
            request_id=request.id,
            supplier_id=supplier.id,
            approver_id=actor.id,
            delivery_status=DeliveryStatus.pending,
        )
    )


async def _on_mark_delivered(
    db: AsyncSession, request: PurchaseRequest, actor: User, payload: TransitionRequest
) -> None:
    if request.order is None:
        raise ConflictError("Request has no associated order")
    request.order.delivery_status = DeliveryStatus.delivered


_HANDLERS = {
    "submit": _on_submit,
    "reject": _on_reject,
    "place_order": _on_place_order,
    "mark_delivered": _on_mark_delivered,
}
