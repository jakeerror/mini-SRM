from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_requester
from app.db.session import get_db
from app.models import RequestStatus, User
from app.schemas.request import (
    PurchaseRequestCreate,
    PurchaseRequestRead,
    PurchaseRequestUpdate,
    TransitionRequest,
)
from app.services import requests as svc

router = APIRouter(prefix="/requests", tags=["requests"])


@router.get("", response_model=list[PurchaseRequestRead])
async def list_requests(
    status: RequestStatus | None = None,
    q: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[PurchaseRequestRead]:
    return await svc.list_requests(
        db, user, status=status, q=q, limit=limit, offset=offset
    )


@router.post(
    "",
    response_model=PurchaseRequestRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_request(
    payload: PurchaseRequestCreate,
    user: User = Depends(require_requester),
    db: AsyncSession = Depends(get_db),
) -> PurchaseRequestRead:
    return await svc.create_request(db, payload, user)


@router.get("/{request_id}", response_model=PurchaseRequestRead)
async def get_request(
    request_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PurchaseRequestRead:
    return await svc.get_request(db, request_id, user)


@router.put("/{request_id}", response_model=PurchaseRequestRead)
async def update_request(
    request_id: int,
    payload: PurchaseRequestUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PurchaseRequestRead:
    return await svc.update_request(db, request_id, payload, user)


@router.delete("/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_request(
    request_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await svc.delete_request(db, request_id, user)


@router.post("/{request_id}/transition", response_model=PurchaseRequestRead)
async def transition_request(
    request_id: int,
    payload: TransitionRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PurchaseRequestRead:
    """Universal state transition. Legality is validated against the transition
    table (SPEC §5); a disallowed transition returns 409."""
    return await svc.perform_transition(db, request_id, payload, user)
