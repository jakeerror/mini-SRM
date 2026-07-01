from datetime import date

from pydantic import BaseModel, ConfigDict

from app.models import DeliveryStatus
from app.schemas.supplier import SupplierRead


class PurchaseOrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    request_id: int
    supplier_id: int
    approver_id: int
    order_date: date
    delivery_status: DeliveryStatus
    supplier: SupplierRead | None = None
