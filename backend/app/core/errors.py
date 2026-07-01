"""Domain exceptions mapped to HTTP responses (see app/main.py handlers)."""

from fastapi import status


class DomainError(Exception):
    """Base for domain errors carrying an HTTP status and message."""

    status_code: int = status.HTTP_400_BAD_REQUEST

    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


class NotFoundError(DomainError):
    status_code = status.HTTP_404_NOT_FOUND


class PermissionDeniedError(DomainError):
    status_code = status.HTTP_403_FORBIDDEN


class ConflictError(DomainError):
    """409 — e.g. disallowed status transition, or deleting a referenced row."""

    status_code = status.HTTP_409_CONFLICT


class BusinessRuleError(DomainError):
    """422 — a valid request that violates a business rule."""

    # Literal 422 avoids the Starlette constant rename churn
    # (UNPROCESSABLE_ENTITY -> UNPROCESSABLE_CONTENT).
    status_code = 422
