"""Declarative state machine for PurchaseRequest (SPEC §5).

The single source of truth is TRANSITIONS: a table keyed by (source status,
action). There are intentionally NO `if status == ...` chains deciding whether a
transition is legal — legality is a table lookup. Action-specific business
checks and side effects live in per-action handlers, invoked only after the
transition itself has been proven legal.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.models import RequestStatus, UserRole

S = RequestStatus
R = UserRole


@dataclass(frozen=True)
class Transition:
    action: str
    source: RequestStatus
    target: RequestStatus
    allowed_roles: frozenset[UserRole]
    # requester-driven transitions additionally require the actor to be the
    # request's author (enforced by the service layer).
    requires_authorship: bool = False


# --- The transition table (SPEC §5.1) ---------------------------------------
_ALL_TRANSITIONS: tuple[Transition, ...] = (
    Transition("submit", S.draft, S.pending_approval, frozenset({R.requester}), True),
    Transition("withdraw", S.pending_approval, S.draft, frozenset({R.requester}), True),
    Transition("approve", S.pending_approval, S.approved, frozenset({R.approver})),
    Transition("reject", S.pending_approval, S.rejected, frozenset({R.approver})),
    Transition("place_order", S.approved, S.ordered, frozenset({R.approver})),
    Transition("mark_delivered", S.ordered, S.delivered, frozenset({R.approver})),
    Transition("close", S.delivered, S.closed, frozenset({R.approver})),
)

# (source, action) -> Transition
TRANSITIONS: dict[tuple[RequestStatus, str], Transition] = {
    (t.source, t.action): t for t in _ALL_TRANSITIONS
}

# Terminal states have no outgoing transitions (derived, not hard-coded).
TERMINAL_STATES: frozenset[RequestStatus] = frozenset(S) - {
    t.source for t in _ALL_TRANSITIONS
}

# Known action names (for distinguishing "unknown action" from "not allowed here").
KNOWN_ACTIONS: frozenset[str] = frozenset(t.action for t in _ALL_TRANSITIONS)


def get_transition(source: RequestStatus, action: str) -> Transition | None:
    return TRANSITIONS.get((source, action))


def allowed_actions(source: RequestStatus) -> list[str]:
    return [t.action for t in _ALL_TRANSITIONS if t.source == source]
