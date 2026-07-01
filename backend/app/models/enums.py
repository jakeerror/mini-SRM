import enum


class UserRole(enum.StrEnum):
    requester = "requester"
    approver = "approver"


class RequestStatus(enum.StrEnum):
    draft = "draft"
    pending_approval = "pending_approval"
    approved = "approved"
    ordered = "ordered"
    delivered = "delivered"
    closed = "closed"
    rejected = "rejected"


class DeliveryStatus(enum.StrEnum):
    pending = "pending"
    shipped = "shipped"
    delivered = "delivered"
