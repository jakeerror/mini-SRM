"""Pure unit tests for the transition table (no DB, no HTTP)."""

import pytest

from app.models import RequestStatus as S
from app.models import UserRole as R
from app.services import transitions as tr

# The full expected happy path, plus the reject branch.
EXPECTED = {
    (S.draft, "submit"): S.pending_approval,
    (S.pending_approval, "withdraw"): S.draft,
    (S.pending_approval, "approve"): S.approved,
    (S.pending_approval, "reject"): S.rejected,
    (S.approved, "place_order"): S.ordered,
    (S.ordered, "mark_delivered"): S.delivered,
    (S.delivered, "close"): S.closed,
}


@pytest.mark.parametrize(("key", "target"), EXPECTED.items())
def test_defined_transitions_have_expected_target(key, target):
    transition = tr.get_transition(*key)
    assert transition is not None
    assert transition.target == target


def test_table_contains_exactly_expected_transitions():
    assert set(tr.TRANSITIONS) == set(EXPECTED)


def test_terminal_states_are_derived_correctly():
    expected = frozenset({S.rejected, S.closed})
    assert expected == tr.TERMINAL_STATES


@pytest.mark.parametrize("state", [S.rejected, S.closed])
def test_terminal_states_have_no_outgoing_transitions(state):
    assert tr.allowed_actions(state) == []


@pytest.mark.parametrize(
    ("source", "action"),
    [
        (S.draft, "approve"),        # skipping pending_approval
        (S.draft, "mark_delivered"),  # jumping to the far end
        (S.approved, "submit"),       # going backwards
        (S.closed, "submit"),         # out of a terminal state
        (S.pending_approval, "close"),
        (S.draft, "nonexistent_action"),
    ],
)
def test_illegal_transitions_return_none(source, action):
    assert tr.get_transition(source, action) is None


def test_requester_only_transitions_require_authorship():
    submit = tr.get_transition(S.draft, "submit")
    withdraw = tr.get_transition(S.pending_approval, "withdraw")
    assert submit.requires_authorship is True
    assert withdraw.requires_authorship is True
    assert submit.allowed_roles == frozenset({R.requester})


def test_approver_transitions_do_not_require_authorship():
    for action_key in [
        (S.pending_approval, "approve"),
        (S.approved, "place_order"),
        (S.ordered, "mark_delivered"),
        (S.delivered, "close"),
    ]:
        transition = tr.get_transition(*action_key)
        assert transition.requires_authorship is False
        assert transition.allowed_roles == frozenset({R.approver})
