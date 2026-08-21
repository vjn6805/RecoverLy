from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy.orm import Session

from backend.app.saga.states import SagaState, SagaStepType, SagaStepStatus, TERMINAL_STATES
from backend.app.saga.transitions import SagaStateMachine
from backend.app.saga.compensation import CompensationExecutor, create_default_compensation_registry
from backend.app.models import Case, SagaExecution, SagaStep
from backend.app.utils.ids import generate_saga_execution_id, generate_saga_step_id
from backend.app.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class SagaStepResult:
    success: bool
    result: Dict[str, Any]
    error: Optional[str] = None
    compensation_results: List[Dict[str, Any]] = field(default_factory=list)


class SagaExecutor:
    def __init__(
        self,
        db: Session,
        case: Case,
        correlation_id: str,
        action_executor: Callable[[str, Dict[str, Any]], Dict[str, Any]],
        compensation_registry: Optional[CompensationExecutor] = None,
    ):
        self.db = db
        self.case = case
        self.correlation_id = correlation_id
        self.action_executor = action_executor
        self.compensation_executor = compensation_registry or CompensationExecutor(
            create_default_compensation_registry()
        )
        self.state_machine = SagaStateMachine(SagaState.CREATED)
        self.saga_execution: Optional[SagaExecution] = None
        self._steps: List[SagaStep] = []

    def initialize(self, initial_state: SagaState = SagaState.EXECUTING) -> SagaExecution:
        self.saga_execution = SagaExecution(
            case_id=self.case.id,
            current_state=initial_state,
            total_steps=0,
            completed_steps=0,
            failed_steps=0,
            compensation_steps=0,
            is_terminal=False,
        )
        self.db.add(self.saga_execution)
        self.db.commit()
        self.db.refresh(self.saga_execution)
        return self.saga_execution

    def execute_action(
        self,
        action: str,
        step_type: SagaStepType,
        action_details: Optional[Dict[str, Any]] = None,
    ) -> SagaStepResult:
        if not self.saga_execution:
            raise RuntimeError("Saga not initialized. Call initialize() first.")

        step_number = len(self._steps) + 1
        step = SagaStep(
            saga_execution_id=self.saga_execution.id,
            step_number=step_number,
            step_type=step_type,
            status=SagaStepStatus.IN_PROGRESS,
            action_details=action_details or {"action": action},
            started_at=datetime.utcnow(),
        )
        self.db.add(step)
        self.db.commit()
        self.db.refresh(step)
        self._steps.append(step)

        self._emit_saga_step_event(SagaStepStatus.IN_PROGRESS, step, action_details)

        context = {
            "case_id": self.case.id,
            "action": action,
            "step_type": step_type.value,
            "correlation_id": self.correlation_id,
        }

        result = self.action_executor(action, context)
        success = result.get("success", False)

        step.status = SagaStepStatus.COMPLETED if success else SagaStepStatus.FAILED
        step.result_details = result
        step.completed_at = datetime.utcnow()
        if not success:
            step.error = result.get("error", "Step failed")
        self.db.commit()

        self._emit_saga_step_event(step.status, step, result)

        compensation_results = []
        if not success:
            compensation_results = self.compensation_executor.execute_compensation(
                step_type, context
            )
            self.saga_execution.compensation_steps += len(compensation_results)
            self.db.commit()

        if success:
            self.saga_execution.completed_steps += 1
        else:
            self.saga_execution.failed_steps += 1
        self.db.commit()

        return SagaStepResult(
            success=success,
            result=result,
            error=step.error,
            compensation_results=compensation_results,
        )

    def _emit_saga_step_event(
        self,
        status: SagaStepStatus,
        step: SagaStep,
        payload: Dict[str, Any],
    ) -> None:
        from backend.app.models import Event, EventType, EventActor
        from backend.app.utils.ids import generate_event_id

        event_type_map = {
            SagaStepStatus.IN_PROGRESS: EventType.SAGA_STEP_STARTED,
            SagaStepStatus.COMPLETED: EventType.SAGA_STEP_COMPLETED,
            SagaStepStatus.FAILED: EventType.SAGA_STEP_FAILED,
        }
        event_type = event_type_map.get(status, EventType.SAGA_STEP_STARTED)

        event = Event(
            case_id=self.case.id,
            event_type=event_type,
            actor=EventActor.SAGA_EXECUTOR,
            payload=payload,
            correlation_id=self.correlation_id,
        )
        self.db.add(event)
        self.db.commit()

    def transition_state(
        self,
        new_state: SagaState,
        reason: Optional[str] = None,
        step_type: Optional[SagaStepType] = None,
        action_details: Optional[Dict[str, Any]] = None,
    ) -> None:
        if not self.saga_execution:
            raise RuntimeError("Saga not initialized. Call initialize() first.")

        old_state = self.saga_execution.current_state
        if old_state == new_state:
            return

        self.state_machine.transition(
            new_state,
            step_type=step_type,
            action_details=action_details,
            reason=reason,
        )

        self.saga_execution.previous_state = old_state
        self.saga_execution.current_state = new_state
        self.saga_execution.updated_at = datetime.utcnow()

        if new_state in TERMINAL_STATES:
            self.saga_execution.is_terminal = True
            self.saga_execution.terminal_reason = reason
            self.saga_execution.completed_at = datetime.utcnow()

        self.db.commit()

        self._emit_state_change_event(old_state, new_state, reason)

    def _emit_state_change_event(
        self,
        old_state: SagaState,
        new_state: SagaState,
        reason: Optional[str],
    ) -> None:
        from backend.app.models import Event, EventType, EventActor
        from backend.app.utils.ids import generate_event_id

        event = Event(
            case_id=self.case.id,
            event_type=EventType.SAGA_STATE_CHANGED,
            actor=EventActor.SAGA_EXECUTOR,
            payload={
                "from_state": old_state.value,
                "to_state": new_state.value,
                "reason": reason,
            },
            correlation_id=self.correlation_id,
        )
        self.db.add(event)
        self.db.commit()

    def complete(self, final_state: SagaState, reason: Optional[str] = None) -> SagaExecution:
        self.transition_state(final_state, reason=reason)
        return self.saga_execution

    def get_saga_execution(self) -> Optional[SagaExecution]:
        return self.saga_execution

    def get_steps(self) -> List[SagaStep]:
        return self._steps

    def get_transition_history(self) -> List[Dict[str, Any]]:
        return self.state_machine.get_transition_history()

    def get_compensation_history(self) -> List[Dict[str, Any]]:
        return self.compensation_executor.get_executed_compensations()