from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime

from backend.app.saga.states import SagaStepType, SagaStepStatus


@dataclass
class CompensationAction:
    original_step_type: SagaStepType
    compensation_type: str
    action: Callable
    description: str
    executed: bool = False
    executed_at: Optional[datetime] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class CompensationRegistry:
    def __init__(self):
        self._compensations: Dict[SagaStepType, List[CompensationAction]] = {}

    def register(
        self,
        step_type: SagaStepType,
        compensation_type: str,
        action: Callable,
        description: str,
    ) -> None:
        if step_type not in self._compensations:
            self._compensations[step_type] = []
        self._compensations[step_type].append(
            CompensationAction(
                original_step_type=step_type,
                compensation_type=compensation_type,
                action=action,
                description=description,
            )
        )

    def get_compensations(self, step_type: SagaStepType) -> List[CompensationAction]:
        return self._compensations.get(step_type, [])


class CompensationExecutor:
    def __init__(self, registry: Optional[CompensationRegistry] = None):
        self.registry = registry or CompensationRegistry()
        self._executed_compensations: List[CompensationAction] = []

    def execute_compensation(
        self,
        original_step_type: SagaStepType,
        context: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        compensations = self.registry.get_compensations(original_step_type)
        results = []

        for comp in compensations:
            try:
                result = comp.action(context)
                comp.executed = True
                comp.executed_at = datetime.utcnow()
                comp.result = result
                results.append(
                    {
                        "compensation_type": comp.compensation_type,
                        "description": comp.description,
                        "success": True,
                        "result": result,
                    }
                )
            except Exception as e:
                comp.executed = True
                comp.executed_at = datetime.utcnow()
                comp.error = str(e)
                results.append(
                    {
                        "compensation_type": comp.compensation_type,
                        "description": comp.description,
                        "success": False,
                        "error": str(e),
                    }
                )
            self._executed_compensations.append(comp)

        return results

    def get_executed_compensations(self) -> List[Dict[str, Any]]:
        return [
            {
                "original_step_type": c.original_step_type.value,
                "compensation_type": c.compensation_type,
                "description": c.description,
                "executed": c.executed,
                "executed_at": c.executed_at.isoformat() if c.executed_at else None,
                "result": c.result,
                "error": c.error,
            }
            for c in self._executed_compensations
        ]


def create_default_compensation_registry() -> CompensationRegistry:
    registry = CompensationRegistry()

    def compensate_retry_payment(context: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "action": "retry_compensation",
            "description": "Reverted retry attempt, no actual charge made",
            "case_id": context.get("case_id"),
        }

    def compensate_alternative_method(context: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "action": "alternative_method_compensation",
            "description": "Alternative method offer withdrawn",
            "case_id": context.get("case_id"),
        }

    def compensate_contact_customer(context: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "action": "contact_compensation",
            "description": "Customer communication logged as attempted but failed",
            "case_id": context.get("case_id"),
        }

    def compensate_send_reminder(context: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "action": "reminder_compensation",
            "description": "Reminder marked as undelivered",
            "case_id": context.get("case_id"),
        }

    registry.register(
        SagaStepType.RETRY_PAYMENT,
        "revert_retry",
        compensate_retry_payment,
        "Revert payment retry - no charge was made",
    )
    registry.register(
        SagaStepType.ALTERNATIVE_METHOD,
        "withdraw_offer",
        compensate_alternative_method,
        "Withdraw alternative payment method offer",
    )
    registry.register(
        SagaStepType.CONTACT_CUSTOMER,
        "log_failed_contact",
        compensate_contact_customer,
        "Log failed customer contact attempt",
    )
    registry.register(
        SagaStepType.SEND_REMINDER,
        "mark_undelivered",
        compensate_send_reminder,
        "Mark reminder as undelivered",
    )
    registry.register(
        SagaStepType.SEND_NUDGE,
        "mark_undelivered",
        compensate_send_reminder,
        "Mark nudge as undelivered",
    )

    return registry