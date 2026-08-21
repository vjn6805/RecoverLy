from typing import Dict, Any, List, Optional, Callable
from datetime import datetime

from sqlalchemy.orm import Session

from backend.app.saga.states import SagaState, SagaStepType, TERMINAL_STATES
from backend.app.saga.transitions import SagaStateMachine
from backend.app.saga.executor import SagaExecutor, SagaStepResult
from backend.app.saga.compensation import CompensationExecutor, create_default_compensation_registry
from backend.app.models import Case, SagaExecution, SagaStep
from backend.app.utils.ids import generate_saga_execution_id, generate_saga_step_id
from backend.app.utils.logging import get_logger

logger = get_logger(__name__)


class SagaOrchestrator:
    def __init__(
        self,
        db: Session,
        case: Case,
        correlation_id: str,
        action_executor: Callable[[str, Dict[str, Any]], Dict[str, Any]],
    ):
        self.db = db
        self.case = case
        self.correlation_id = correlation_id
        self.action_executor = action_executor
        self.compensation_executor = CompensationExecutor(
            create_default_compensation_registry()
        )
        self.state_machine = SagaStateMachine()
        self.saga_execution: Optional[SagaExecution] = None
        self._steps: List[SagaStep] = []

    def start(self, initial_state: SagaState = SagaState.EXECUTING) -> SagaExecution:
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

        self.state_machine.transition(
            initial_state,
            step_type=SagaStepType.DIAGNOSIS,
            reason="Saga execution started",
        )

        self._emit_event("saga_started", {"initial_state": initial_state.value})
        logger.info(f"Saga started", extra={"case_id": self.case.id, "state": initial_state.value})
        return self.saga_execution

    def execute_step(
        self,
        action: str,
        step_type: SagaStepType,
        action_details: Optional[Dict[str, Any]] = None,
    ) -> SagaStepResult:
        if not self.saga_execution:
            raise RuntimeError("Saga not started. Call start() first.")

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

        self._emit_event("saga_step_started", {"step_number": step_number, "action": action})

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

        event_type = "saga_step_completed" if success else "saga_step_failed"
        self._emit_event(event_type, {"step_number": step_number, "action": action, "result": result})

        compensation_results = []
        if not success:
            compensation_results = self.compensation_executor.execute_compensation(
                step_type, context
            )
            self.saga_execution.compensation_steps += len(compensation_results)
            self.db.commit()

            self._emit_event("saga_compensation", {
                "compensated_action": action,
                "compensations": compensation_results,
            })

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

    def _emit_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        from backend.app.models import Event, EventType, EventActor
        from backend.app.utils.ids import generate_event_id

        event_type_enum = getattr(EventType, event_type.upper(), EventType.ERROR_OCCURRED)
        event = Event(
            case_id=self.case.id,
            event_type=event_type_enum,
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
            raise RuntimeError("Saga not started. Call start() first.")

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

        self._emit_event("saga_state_changed", {
            "from_state": old_state.value,
            "to_state": new_state.value,
            "reason": reason,
        })

        logger.info(
            f"Saga state transition",
            extra={"case_id": self.case.id, "from": old_state.value, "to": new_state.value},
        )

    def complete(self, final_state: SagaState, reason: Optional[str] = None) -> SagaExecution:
        self.transition_state(final_state, reason=reason)
        self._emit_event("saga_completed", {"final_state": final_state.value, "reason": reason})
        return self.saga_execution

    def get_saga_execution(self) -> Optional[SagaExecution]:
        return self.saga_execution

    def get_steps(self) -> List[SagaStep]:
        return self._steps

    def get_transition_history(self) -> List[Dict[str, Any]]:
        return self.state_machine.get_transition_history()

    def get_compensation_history(self) -> List[Dict[str, Any]]:
        return self.compensation_executor.get_executed_compensations()


