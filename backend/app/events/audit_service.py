from typing import List, Dict, Any, Optional
from datetime import datetime

from sqlalchemy.orm import Session

from backend.app.events.event_store import EventStore, create_event_store
from backend.app.events.event_types import EventType, EventActor, get_event_description
from backend.app.models import Case, Event
from backend.app.utils.logging import get_logger

logger = get_logger(__name__)


class AuditService:
    def __init__(self, db: Session):
        self.db = db
        self.event_store = create_event_store(db)

    def log_case_created(
        self,
        case: Case,
        correlation_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.CASE_CREATED,
            actor=EventActor.SYSTEM,
            payload=payload or {"transaction_id": case.transaction_id, "amount": case.amount},
            correlation_id=correlation_id,
        )

    def log_case_ingested(
        self,
        case: Case,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.CASE_INGESTED,
            actor=EventActor.SYSTEM,
            payload={"status": case.status.value},
            correlation_id=correlation_id,
        )

    def log_diagnosis_started(
        self,
        case: Case,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.DIAGNOSIS_STARTED,
            actor=EventActor.SYSTEM,
            correlation_id=correlation_id,
        )

    def log_agent_analysis(
        self,
        case: Case,
        agent_type: str,
        hypothesis: str,
        confidence: float,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.AGENT_ANALYSIS_COMPLETED,
            actor=getattr(EventActor, f"{agent_type.upper()}_AGENT", EventActor.SYSTEM),
            payload={"hypothesis": hypothesis, "confidence": confidence},
            correlation_id=correlation_id,
        )

    def log_agent_analysis_failed(
        self,
        case: Case,
        agent_type: str,
        error: str,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.AGENT_ANALYSIS_FAILED,
            actor=getattr(EventActor, f"{agent_type.upper()}_AGENT", EventActor.SYSTEM),
            payload={"error": error},
            correlation_id=correlation_id,
        )

    def log_diagnosis_committed(
        self,
        case: Case,
        category: str,
        confidence: float,
        convergence_status: str,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.DIAGNOSIS_COMMITTED,
            actor=EventActor.CONTROLLER,
            payload={
                "category": category,
                "confidence": confidence,
                "convergence_status": convergence_status,
            },
            correlation_id=correlation_id,
        )

    def log_diagnosis_needs_review(
        self,
        case: Case,
        reason: str,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.DIAGNOSIS_NEEDS_REVIEW,
            actor=EventActor.CONTROLLER,
            payload={"reason": reason},
            correlation_id=correlation_id,
        )

    def log_policy_evaluated(
        self,
        case: Case,
        diagnosis_category: str,
        allowed_actions: List[str],
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.POLICY_EVALUATED,
            actor=EventActor.POLICY_ENGINE,
            payload={"diagnosis_category": diagnosis_category, "allowed_actions": allowed_actions},
            correlation_id=correlation_id,
        )

    def log_policy_approved(
        self,
        case: Case,
        actions: List[str],
        requires_quorum: bool,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.POLICY_APPROVED,
            actor=EventActor.POLICY_ENGINE,
            payload={"actions": actions, "requires_quorum": requires_quorum},
            correlation_id=correlation_id,
        )

    def log_policy_stopped(
        self,
        case: Case,
        rules: List[str],
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.POLICY_STOPPED,
            actor=EventActor.POLICY_ENGINE,
            payload={"rules": rules},
            correlation_id=correlation_id,
        )

    def log_policy_escalated(
        self,
        case: Case,
        reason: str,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.POLICY_ESCALATED,
            actor=EventActor.POLICY_ENGINE,
            payload={"reason": reason},
            correlation_id=correlation_id,
        )

    def log_quorum_started(
        self,
        case: Case,
        action: str,
        required_votes: int,
        total_verifiers: int,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.QUORUM_STARTED,
            actor=EventActor.QUORUM_VERIFIER,
            payload={
                "action": action,
                "required_votes": required_votes,
                "total_verifiers": total_verifiers,
            },
            correlation_id=correlation_id,
        )

    def log_quorum_vote(
        self,
        case: Case,
        verifier_id: int,
        decision: str,
        confidence: float,
        reasoning: str,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.QUORUM_VOTE_CAST,
            actor=EventActor.QUORUM_VERIFIER,
            payload={
                "verifier_id": verifier_id,
                "decision": decision,
                "confidence": confidence,
                "reasoning": reasoning,
            },
            correlation_id=correlation_id,
        )

    def log_quorum_result(
        self,
        case: Case,
        result: str,
        safe_votes: int,
        total_verifiers: int,
        reasoning: str,
        correlation_id: Optional[str] = None,
    ) -> Event:
        event_type = (
            EventType.QUORUM_APPROVED
            if result == "approved"
            else EventType.QUORUM_REJECTED
        )
        return self.event_store.append(
            case_id=case.id,
            event_type=event_type,
            actor=EventActor.QUORUM_VERIFIER,
            payload={
                "result": result,
                "safe_votes": safe_votes,
                "total_verifiers": total_verifiers,
                "reasoning": reasoning,
            },
            correlation_id=correlation_id,
        )

    def log_saga_started(
        self,
        case: Case,
        actions: List[str],
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.SAGA_STARTED,
            actor=EventActor.SAGA_EXECUTOR,
            payload={"actions": actions},
            correlation_id=correlation_id,
        )

    def log_saga_state_changed(
        self,
        case: Case,
        from_state: str,
        to_state: str,
        reason: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.SAGA_STATE_CHANGED,
            actor=EventActor.SAGA_EXECUTOR,
            payload={"from_state": from_state, "to_state": to_state, "reason": reason},
            correlation_id=correlation_id,
        )

    def log_saga_step_started(
        self,
        case: Case,
        step_number: int,
        action: str,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.SAGA_STEP_STARTED,
            actor=EventActor.SAGA_EXECUTOR,
            payload={"step_number": step_number, "action": action},
            correlation_id=correlation_id,
        )

    def log_saga_step_completed(
        self,
        case: Case,
        step_number: int,
        action: str,
        result: Dict[str, Any],
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.SAGA_STEP_COMPLETED,
            actor=EventActor.SAGA_EXECUTOR,
            payload={"step_number": step_number, "action": action, "result": result},
            correlation_id=correlation_id,
        )

    def log_saga_step_failed(
        self,
        case: Case,
        step_number: int,
        action: str,
        error: str,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.SAGA_STEP_FAILED,
            actor=EventActor.SAGA_EXECUTOR,
            payload={"step_number": step_number, "action": action, "error": error},
            correlation_id=correlation_id,
        )

    def log_saga_compensation(
        self,
        case: Case,
        compensated_action: str,
        compensations: List[Dict[str, Any]],
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.SAGA_COMPENSATION,
            actor=EventActor.SAGA_EXECUTOR,
            payload={"compensated_action": compensated_action, "compensations": compensations},
            correlation_id=correlation_id,
        )

    def log_saga_completed(
        self,
        case: Case,
        final_state: str,
        reason: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.SAGA_COMPLETED,
            actor=EventActor.SAGA_EXECUTOR,
            payload={"final_state": final_state, "reason": reason},
            correlation_id=correlation_id,
        )

    def log_saga_stopped(
        self,
        case: Case,
        reason: str,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.SAGA_STOPPED,
            actor=EventActor.SAGA_EXECUTOR,
            payload={"reason": reason},
            correlation_id=correlation_id,
        )

    def log_saga_escalated(
        self,
        case: Case,
        reason: str,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.SAGA_ESCALATED,
            actor=EventActor.SAGA_EXECUTOR,
            payload={"reason": reason},
            correlation_id=correlation_id,
        )

    def log_outcome_simulated(
        self,
        case: Case,
        status: str,
        recovered_amount: float,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.OUTCOME_SIMULATED,
            actor=EventActor.SIMULATION_ENGINE,
            payload={"status": status, "recovered_amount": recovered_amount},
            correlation_id=correlation_id,
        )

    def log_recovery_succeeded(
        self,
        case: Case,
        amount: float,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.RECOVERY_SUCCEEDED,
            actor=EventActor.SIMULATION_ENGINE,
            payload={"amount": amount},
            correlation_id=correlation_id,
        )

    def log_recovery_failed(
        self,
        case: Case,
        reason: str,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.RECOVERY_FAILED,
            actor=EventActor.SIMULATION_ENGINE,
            payload={"reason": reason},
            correlation_id=correlation_id,
        )

    def log_human_review_requested(
        self,
        case: Case,
        reason: str,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.HUMAN_REVIEW_REQUESTED,
            actor=EventActor.SYSTEM,
            payload={"reason": reason},
            correlation_id=correlation_id,
        )

    def log_error(
        self,
        case: Case,
        error: str,
        context: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=case.id,
            event_type=EventType.ERROR_OCCURRED,
            actor=EventActor.SYSTEM,
            payload={"error": error, "context": context or {}},
            correlation_id=correlation_id,
        )

    def log_batch_started(
        self,
        run_id: str,
        case_count: int,
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=run_id,
            event_type=EventType.BATCH_STARTED,
            actor=EventActor.BATCH_RUNNER,
            payload={"run_id": run_id, "case_count": case_count},
            correlation_id=correlation_id,
        )

    def _serialize_stats(self, stats: Dict[str, Any]) -> Dict[str, Any]:
        result = {}
        for k, v in stats.items():
            if isinstance(v, datetime):
                result[k] = v.isoformat()
            elif isinstance(v, dict):
                result[k] = self._serialize_stats(v)
            elif isinstance(v, list):
                result[k] = [
                    self._serialize_stats(item) if isinstance(item, dict) else item
                    for item in v
                ]
            else:
                result[k] = v
        return result

    def log_batch_completed(
        self,
        run_id: str,
        stats: Dict[str, Any],
        correlation_id: Optional[str] = None,
    ) -> Event:
        return self.event_store.append(
            case_id=run_id,
            event_type=EventType.BATCH_COMPLETED,
            actor=EventActor.BATCH_RUNNER,
            payload=self._serialize_stats(stats),
            correlation_id=correlation_id,
        )

    def get_full_audit_trail(self, case_id: str) -> List[Dict[str, Any]]:
        events = self.event_store.get_events_for_case(case_id)
        return [
            {
                "event_id": e.id,
                "event_type": e.event_type.value,
                "event_description": get_event_description(e.event_type),
                "actor": e.actor.value,
                "payload": e.payload,
                "correlation_id": e.correlation_id,
                "timestamp": e.timestamp.isoformat(),
            }
            for e in events
        ]

    def reconstruct_case_state(self, case_id: str) -> Dict[str, Any]:
        events = self.event_store.get_events_for_case(case_id)
        state = {"case_id": case_id, "events": [], "current_state": None}

        for e in events:
            state["events"].append(
                {
                    "event_type": e.event_type.value,
                    "actor": e.actor.value,
                    "payload": e.payload,
                    "timestamp": e.timestamp.isoformat(),
                }
            )

            if e.event_type in [
                EventType.DIAGNOSIS_COMMITTED,
                EventType.DIAGNOSIS_NEEDS_REVIEW,
            ]:
                state["current_state"] = "diagnosed"
            elif e.event_type in [
                EventType.POLICY_APPROVED,
                EventType.POLICY_STOPPED,
                EventType.POLICY_ESCALATED,
            ]:
                state["current_state"] = "policy_evaluated"
            elif e.event_type in [
                EventType.QUORUM_APPROVED,
                EventType.QUORUM_REJECTED,
            ]:
                state["current_state"] = "quorum_completed"
            elif e.event_type in [
                EventType.SAGA_COMPLETED,
                EventType.SAGA_STOPPED,
                EventType.SAGA_ESCALATED,
            ]:
                state["current_state"] = e.event_type.value.replace("saga_", "")

        return state


def create_audit_service(db: Session) -> AuditService:
    return AuditService(db)