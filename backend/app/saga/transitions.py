from typing import List, Dict, Any, Optional
from datetime import datetime

from backend.app.saga.states import SagaState, SagaStepType, can_transition, validate_transition


class SagaTransition:
    def __init__(
        self,
        from_state: SagaState,
        to_state: SagaState,
        step_type: Optional[SagaStepType] = None,
        action_details: Optional[Dict[str, Any]] = None,
        reason: Optional[str] = None,
    ):
        self.from_state = from_state
        self.to_state = to_state
        self.step_type = step_type
        self.action_details = action_details or {}
        self.reason = reason
        self.timestamp = datetime.utcnow()

    def is_valid(self) -> bool:
        return can_transition(self.from_state, self.to_state)

    def validate(self) -> None:
        validate_transition(self.from_state, self.to_state)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "from_state": self.from_state.value,
            "to_state": self.to_state.value,
            "step_type": self.step_type.value if self.step_type else None,
            "action_details": self.action_details,
            "reason": self.reason,
            "timestamp": self.timestamp.isoformat(),
        }


class SagaTransitionLog:
    def __init__(self):
        self.transitions: List[SagaTransition] = []

    def add(self, transition: SagaTransition) -> None:
        transition.validate()
        self.transitions.append(transition)

    def get_history(self) -> List[Dict[str, Any]]:
        return [t.to_dict() for t in self.transitions]

    def current_state(self) -> SagaState:
        if not self.transitions:
            return SagaState.CREATED
        return self.transitions[-1].to_state


class SagaStateMachine:
    def __init__(self, initial_state: SagaState = SagaState.CREATED):
        self._current_state = initial_state
        self._transition_log = SagaTransitionLog()

    @property
    def current_state(self) -> SagaState:
        return self._current_state

    @property
    def is_terminal(self) -> bool:
        return self._current_state in {
            SagaState.COMPLETED,
            SagaState.STOPPED,
            SagaState.ESCALATED,
            SagaState.FAILED,
            SagaState.NEEDS_REVIEW,
        }

    def transition(
        self,
        to_state: SagaState,
        step_type: Optional[SagaStepType] = None,
        action_details: Optional[Dict[str, Any]] = None,
        reason: Optional[str] = None,
    ) -> SagaTransition:
        transition = SagaTransition(
            from_state=self._current_state,
            to_state=to_state,
            step_type=step_type,
            action_details=action_details,
            reason=reason,
        )
        transition.validate()
        self._current_state = to_state
        self._transition_log.add(transition)
        return transition

    def get_transition_history(self) -> List[Dict[str, Any]]:
        return self._transition_log.get_history()

    def can_transition_to(self, to_state: SagaState) -> bool:
        return can_transition(self._current_state, to_state)