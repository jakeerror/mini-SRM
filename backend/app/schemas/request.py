from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.models import RequestStatus
from app.schemas.material import MaterialRead
from app.schemas.order import PurchaseOrderRead

Quantity = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=3)]
Price = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]


class RequestItemCreate(BaseModel):
    material_id: int
    quantity: Quantity
    expected_price: Price


class RequestItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    material_id: int
    quantity: Decimal
    expected_price: Decimal
    material: MaterialRead | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def line_total(self) -> Decimal:
        # Money: quantize to 2 decimal places (quantity carries 3).
        return (self.quantity * self.expected_price).quantize(Decimal("0.01"))


class PurchaseRequestCreate(BaseModel):
    comment: str | None = None
    items: list[RequestItemCreate] = Field(default_factory=list)


class PurchaseRequestUpdate(BaseModel):
    """Full update of a draft request. `items`, if provided, replaces the set."""

    comment: str | None = None
    items: list[RequestItemCreate] | None = None


class PurchaseRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    author_id: int
    status: RequestStatus
    comment: str | None
    rejection_reason: str | None
    items: list[RequestItemRead]
    order: PurchaseOrderRead | None = None
    created_at: datetime
    updated_at: datetime


class TransitionRequest(BaseModel):
    """Body of POST /requests/{id}/transition (SPEC §5)."""

    action: str
    # Optional payload carried by specific transitions.
    supplier_id: int | None = None
    rejection_reason: str | None = None
