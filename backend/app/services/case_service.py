from typing import Optional
from sqlalchemy.orm import Session
import uuid

from backend.app.models import (
    Case, CaseStatus, AgentAnalysis, AgentType, Diagnosis, DiagnosisCategory,
    ConvergenceStatus, PolicyDecision, PolicyDecisionStatus, PolicyActionType,
    QuorumVote, QuorumGate, QuorumVoteDecision, QuorumResult,
    SagaExecution, SagaStep, SagaState, SagaStepType, SagaStepStatus,
    Event, EventType, EventActor, Outcome, OutcomeStatus,
)
from backend.app.utils.ids import (
    generate_agent_analysis_id, generate_diagnosis_id, generate_policy_decision_id,
    generate_quorum_vote_id, generate_saga_execution_id, generate_saga_step_id,
    generate_event_id, generate_outcome_id,
)
from backend.app.utils.logging import get_logger, set_correlation_id, set_case_id, clear_context
from backend.app.config import settings
from backend.app.orchestration.blackboard import run_blackboard_diagnosis_sync
from backend.app.orchestration.controller import run_controller
from backend.app.policies.evaluator import evaluate_policy, create_policy_decision
from backend.app.simulation.outcome_engine import simulate_action, simulate_final_outcome
from backend.app.saga import (
    SagaOrchestrator,
    SagaState,
    SagaStepType,
    SagaStepStatus,
    TERMINAL_STATES,
)
from backend.app.events import AuditService, create_audit_service
from backend.app.quorum import QuorumGateService, create_quorum_gate_service

logger = get_logger(__name__)


def _action_to_step_type(action: str) -> SagaStepType:
    mapping = {
        "retry_payment": SagaStepType.RETRY_PAYMENT,
        "retry_with_delay": SagaStepType.RETRY_PAYMENT,
        "offer_alternative_method": SagaStepType.ALTERNATIVE_METHOD,
        "send_reminder": SagaStepType.SEND_REMINDER,
        "send_nudge": SagaStepType.SEND_NUDGE,
        "contact_customer": SagaStepType.CONTACT_CUSTOMER,
        "escalate_to_human": SagaStepType.ESCALATE_TO_HUMAN,
        "start_promise_to_pay": SagaStepType.CONTACT_CUSTOMER,
        "no_auto_action": SagaStepType.STOP_RECOVERY,
        "stop_recovery": SagaStepType.STOP_RECOVERY,
    }
    return mapping.get(action, SagaStepType.STOP_RECOVERY)


def _create_outcome(db: Session, case: Case, status: OutcomeStatus, recovered_amount: float, correlation_id: str, audit_service: AuditService):
    if recovered_amount > 0:
        outcome = Outcome(
            case_id=case.id,
            status=status,
            recovered_amount=recovered_amount,
            recovery_probability_used=case.ground_truth_recovery_probability,
            simulation_seed=correlation_id,
            simulation_details={"source": "case_recovery"},
        )
    else:
        outcome = simulate_final_outcome(case, status, correlation_id)

    db.add(outcome)
    db.commit()

    audit_service.log_outcome_simulated(case, status.value, recovered_amount, correlation_id)

    if status == OutcomeStatus.RECOVERED:
        audit_service.log_recovery_succeeded(case, recovered_amount, correlation_id)
    elif status in [OutcomeStatus.FAILED, OutcomeStatus.STOPPED]:
        audit_service.log_recovery_failed(case, status.value, correlation_id)


def diagnose_case(db: Session, case_id: str, correlation_id: Optional[str] = None) -> dict:
    """Run diagnosis for a single case."""
    if correlation_id is None:
        correlation_id = str(uuid.uuid4())

    set_correlation_id(correlation_id)
    set_case_id(case_id)

    try:
        audit_service = create_audit_service(db)

        case = db.query(Case).filter(Case.id == case_id).first()
        if not case:
            raise ValueError(f"Case {case_id} not found")

        logger.info(f"Starting diagnosis for case", extra={"case_id": case_id})

        audit_service.log_diagnosis_started(case, correlation_id)
        case.status = CaseStatus.DIAGNOSING
        db.commit()

        agent_analyses = run_blackboard_diagnosis_sync(case, db, correlation_id)
        diagnosis = run_controller(db, case, agent_analyses)

        if diagnosis.convergence_status in [ConvergenceStatus.DISAGREED, ConvergenceStatus.INSUFFICIENT_CONFIDENCE, ConvergenceStatus.AGENT_ERROR]:
            case.status = CaseStatus.NEEDS_REVIEW
            diagnosis.escalated_to_human = True
            db.commit()
            audit_service.log_diagnosis_needs_review(case, diagnosis.controller_reasoning, correlation_id)
            audit_service.log_human_review_requested(case, diagnosis.controller_reasoning, correlation_id)
            return {
                "success": True,
                "diagnosis": diagnosis,
                "status": "needs_review",
                "message": "Diagnosis completed but requires human review",
            }

        case.status = CaseStatus.DIAGNOSED
        audit_service.log_diagnosis_committed(case, diagnosis.category.value, diagnosis.confidence, diagnosis.convergence_status.value, correlation_id)
        db.commit()

        return {
            "success": True,
            "diagnosis": diagnosis,
            "status": "diagnosed",
            "message": "Diagnosis completed successfully",
        }

    except Exception as e:
        logger.error(f"Error diagnosing case {case_id}", extra={"error": str(e)})
        raise
    finally:
        clear_context()


def recover_case(db: Session, case_id: str, correlation_id: Optional[str] = None) -> dict:
    """Run full recovery pipeline for a single case."""
    if correlation_id is None:
        correlation_id = str(uuid.uuid4())

    set_correlation_id(correlation_id)
    set_case_id(case_id)

    try:
        audit_service = create_audit_service(db)

        case = db.query(Case).filter(Case.id == case_id).first()
        if not case:
            raise ValueError(f"Case {case_id} not found")

        logger.info(f"Starting recovery for case", extra={"case_id": case_id})

        if case.status not in [CaseStatus.INGESTED, CaseStatus.CREATED, CaseStatus.DIAGNOSED, CaseStatus.POLICY_APPROVED, CaseStatus.QUORUM_APPROVED]:
            return {
                "success": False,
                "message": f"Case cannot be recovered in current status: {case.status.value}",
                "current_status": case.status.value,
            }

        # If not diagnosed yet, run diagnosis first
        if case.status in [CaseStatus.INGESTED, CaseStatus.CREATED]:
            diagnosis_result = diagnose_case(db, case_id, correlation_id)
            if not diagnosis_result["success"]:
                return diagnosis_result
            if diagnosis_result["status"] == "needs_review":
                return {
                    "success": True,
                    "status": "needs_review",
                    "message": "Case requires human review after diagnosis",
                }

        # Refresh case after diagnosis
        db.refresh(case)

        # Run policy engine
        diagnosis = db.query(Diagnosis).filter(Diagnosis.case_id == case_id).first()
        if not diagnosis:
            raise ValueError("Diagnosis not found")

        policy_decision = _run_policy_engine(db, case, diagnosis, correlation_id, audit_service)

        if policy_decision.status in [PolicyDecisionStatus.REJECTED, PolicyDecisionStatus.STOPPED]:
            case.status = CaseStatus.STOPPED
            db.commit()
            audit_service.log_policy_stopped(case, policy_decision.stopping_rules_triggered or [], correlation_id)
            _create_outcome(db, case, OutcomeStatus.STOPPED, 0.0, correlation_id, audit_service)
            return {
                "success": True,
                "status": "stopped",
                "message": "Recovery stopped by policy",
                "stopping_rules": policy_decision.stopping_rules_triggered,
            }

        if policy_decision.status == PolicyDecisionStatus.ESCALATED:
            case.status = CaseStatus.ESCALATED
            db.commit()
            audit_service.log_policy_escalated(case, policy_decision.escalation_reason or "", correlation_id)
            audit_service.log_human_review_requested(case, policy_decision.escalation_reason or "", correlation_id)
            _create_outcome(db, case, OutcomeStatus.ESCALATED, 0.0, correlation_id, audit_service)
            return {
                "success": True,
                "status": "escalated",
                "message": "Recovery escalated to human",
                "escalation_reason": policy_decision.escalation_reason,
            }

        if policy_decision.requires_quorum:
            case.status = CaseStatus.QUORUM_PENDING
            db.commit()

            quorum_service = create_quorum_gate_service(db)
            quorum_gate = quorum_service.execute_quorum(
                case, policy_decision.allowed_actions, correlation_id
            )

            if quorum_gate.result == QuorumResult.REJECTED:
                case.status = CaseStatus.QUORUM_REJECTED
                db.commit()
                audit_service.log_quorum_result(case, "rejected", quorum_gate.safe_votes, quorum_gate.total_verifiers, quorum_gate.final_reasoning or "", correlation_id)
                audit_service.log_human_review_requested(case, "Quorum rejected", correlation_id)
                _create_outcome(db, case, OutcomeStatus.ESCALATED, 0.0, correlation_id, audit_service)
                return {
                    "success": True,
                    "status": "quorum_rejected",
                    "message": "Quorum rejected the recovery action",
                    "quorum_reasoning": quorum_gate.final_reasoning,
                }
            elif quorum_gate.result == QuorumResult.PENDING:
                case.status = CaseStatus.ESCALATED
                db.commit()
                _create_outcome(db, case, OutcomeStatus.ESCALATED, 0.0, correlation_id, audit_service)
                return {
                    "success": True,
                    "status": "escalated",
                    "message": "Quorum inconclusive, escalated to human",
                }

            case.status = CaseStatus.QUORUM_APPROVED
            db.commit()

        # Execute recovery through Saga
        saga_orchestrator = SagaOrchestrator(
            db=db,
            case=case,
            correlation_id=correlation_id,
            action_executor=lambda action, context, c=case: simulate_action(c, action),
        )
        saga_orchestrator.start(SagaState.EXECUTING)

        allowed_actions = policy_decision.allowed_actions
        for action in allowed_actions:
            step_type = _action_to_step_type(action)
            result = saga_orchestrator.execute_step(action, step_type, {"action": action})

            if not result.success:
                saga_orchestrator.complete(SagaState.STOPPED, "Step failed: " + (result.error or "Unknown error"))
                _create_outcome(db, case, OutcomeStatus.FAILED, 0.0, correlation_id, audit_service)
                return {
                    "success": True,
                    "status": "failed",
                    "message": f"Recovery step failed: {result.error}",
                }

        # All steps completed successfully
        saga_orchestrator.complete(SagaState.COMPLETED, "All recovery steps completed successfully")
        case.status = CaseStatus.COMPLETED
        db.commit()
        _create_outcome(db, case, OutcomeStatus.RECOVERED, case.amount, correlation_id, audit_service)

        return {
            "success": True,
            "status": "completed",
            "message": "Recovery completed successfully",
            "recovered_amount": case.amount,
        }

    except Exception as e:
        logger.error(f"Error recovering case {case_id}", extra={"error": str(e)})
        raise
    finally:
        clear_context()


def _run_policy_engine(db: Session, case: Case, diagnosis: Diagnosis, correlation_id: str, audit_service: AuditService) -> PolicyDecision:
    evaluation = evaluate_policy(db, case, diagnosis.category)

    audit_service.log_policy_evaluated(case, diagnosis.category.value, [a.value for a in evaluation.allowed_actions], correlation_id)

    policy_decision = create_policy_decision(db, case, diagnosis.category, evaluation)

    if policy_decision.status == PolicyDecisionStatus.APPROVED:
        audit_service.log_policy_approved(case, policy_decision.allowed_actions, policy_decision.requires_quorum, correlation_id)
    elif policy_decision.status == PolicyDecisionStatus.STOPPED:
        audit_service.log_policy_stopped(case, policy_decision.stopping_rules_triggered or [], correlation_id)
    else:
        audit_service.log_policy_escalated(case, policy_decision.escalation_reason or "", correlation_id)

    return policy_decision