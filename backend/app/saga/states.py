from enum import Enum


class SagaState(str, Enum):
    CREATED = "created"
    INGESTED = "ingested"
    DIAGNOSING = "diagnosing"
    DIAGNOSED = "diagnosed"
    NEEDS_REVIEW = "needs_review"
    POLICY_APPROVED = "policy_approved"
    QUORUM_PENDING = "quorum_pending"
    QUORUM_APPROVED = "quorum_approved"
    QUORUM_REJECTED = "quorum_rejected"
    EXECUTING = "executing"
    WAITING_RETRY = "waiting_retry"
    CONTACTING_CUSTOMER = "contacting_customer"
    COMPLETED = "completed"
    STOPPED = "stopped"
    ESCALATED = "escalated"
    FAILED = "failed"


class SagaStepType(str, Enum):
    DIAGNOSIS = "diagnosis"
    POLICY_EVALUATION = "policy_evaluation"
    QUORUM_VERIFICATION = "quorum_verification"
    RETRY_PAYMENT = "retry_payment"
    ALTERNATIVE_METHOD = "alternative_method"
    SEND_REMINDER = "send_reminder"
    SEND_NUDGE = "send_nudge"
    CONTACT_CUSTOMER = "contact_customer"
    ESCALATE_TO_HUMAN = "escalate_to_human"
    STOP_RECOVERY = "stop_recovery"
    COMPENSATION = "compensation"


class SagaStepStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    COMPENSATED = "compensated"


TERMINAL_STATES = {
    SagaState.COMPLETED,
    SagaState.STOPPED,
    SagaState.ESCALATED,
    SagaState.FAILED,
    SagaState.NEEDS_REVIEW,
}


def is_terminal_state(state: SagaState) -> bool:
    return state in TERMINAL_STATES


VALID_TRANSITIONS = {
    SagaState.CREATED: {SagaState.INGESTED, SagaState.EXECUTING},
    SagaState.INGESTED: {SagaState.DIAGNOSING},
    SagaState.DIAGNOSING: {SagaState.DIAGNOSED, SagaState.NEEDS_REVIEW},
    SagaState.DIAGNOSED: {SagaState.POLICY_APPROVED, SagaState.NEEDS_REVIEW},
    SagaState.NEEDS_REVIEW: {SagaState.ESCALATED},
    SagaState.POLICY_APPROVED: {SagaState.QUORUM_PENDING, SagaState.EXECUTING},
    SagaState.QUORUM_PENDING: {SagaState.QUORUM_APPROVED, SagaState.QUORUM_REJECTED},
    SagaState.QUORUM_APPROVED: {SagaState.EXECUTING},
    SagaState.QUORUM_REJECTED: {SagaState.ESCALATED},
    SagaState.EXECUTING: {
        SagaState.COMPLETED,
        SagaState.STOPPED,
        SagaState.ESCALATED,
        SagaState.FAILED,
        SagaState.WAITING_RETRY,
        SagaState.CONTACTING_CUSTOMER,
    },
    SagaState.WAITING_RETRY: {SagaState.EXECUTING, SagaState.COMPLETED, SagaState.FAILED},
    SagaState.CONTACTING_CUSTOMER: {SagaState.EXECUTING, SagaState.COMPLETED, SagaState.ESCALATED},
    SagaState.COMPLETED: set(),
    SagaState.STOPPED: set(),
    SagaState.ESCALATED: set(),
    SagaState.FAILED: set(),
}


def can_transition(from_state: SagaState, to_state: SagaState) -> bool:
    if from_state == to_state:
        return True
    return to_state in VALID_TRANSITIONS.get(from_state, set())


def validate_transition(from_state: SagaState, to_state: SagaState) -> None:
    if not can_transition(from_state, to_state):
        raise ValueError(
            f"Invalid state transition: {from_state.value} -> {to_state.value}. "
            f"Valid transitions from {from_state.value}: "
            f"{[s.value for s in VALID_TRANSITIONS.get(from_state, set())]}"
        )