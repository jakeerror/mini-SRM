from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Date, Enum, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, BigIntPK, TimestampMixin
from app.models.enums import DeliveryStatus

if TYPE_CHECKING:
    from app.models.request import PurchaseRequest
    from app.models.supplier import Supplier
    from app.models.user import User


class PurchaseOrder(Base, TimestampMixin):
    __tablename__ = "purchase_orders"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True)
    # 1↔1 with a request (SPEC ADR-003): unique enforces one order per request.
    request_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("purchase_requests.id"),
        unique=True,
        nullable=False,
    )
    supplier_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("suppliers.id"), nullable=False
    )
    approver_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id"), nullable=False
    )
    order_date: Mapped[date] = mapped_column(
        Date, nullable=False, server_default=func.current_date()
    )
    delivery_status: Mapped[DeliveryStatus] = mapped_column(
        Enum(DeliveryStatus, name="delivery_status"),
        nullable=False,
        default=DeliveryStatus.pending,
    )

    request: Mapped[PurchaseRequest] = relationship(back_populates="order")
    supplier: Mapped[Supplier] = relationship()
    approver: Mapped[User] = relationship()
