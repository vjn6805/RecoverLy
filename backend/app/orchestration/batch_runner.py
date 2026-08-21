import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session

from backend.app.database import SessionLocal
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
    create_default_compensation_registry,
    CompensationExecutor,
)
from backend.app.events import AuditService, create_audit_service

logger = get_logger(__name__)

_batch_status: Dict[str, Dict[str, Any]] = {}
_batch_cases: Dict[str, List[str]] = {}


def run_batch_recovery(run_id: str, case_ids: Optional[List[str]] = None, limit: Optional[int] = None) -> None:
    db = SessionLocal()
    correlation_id = str(uuid.uuid4())
    set_correlation_id(correlation_id)

    audit_service = create_audit_service(db)
    audit_service.log_batch_started(run_id, 0, correlation_id)

    try:
        _batch_status[run_id] = {
            "run_id": run_id,
            "status": "running",
            "total_cases": 0,
            "processed_cases": 0,
            "succeeded_cases": 0,
            "failed_cases": 0,
            "escalated_cases": 0,
            "total_recovered": 0.0,
            "started_at": datetime.utcnow(),
            "completed_at": None,
            "current_case_id": None,
        }

        query = db.query(Case).filter(Case.status.in_(["ingested", "created"]))
        if case_ids:
            query = query.filter(Case.id.in_(case_ids))
        if limit:
            query = query.limit(limit)

        cases = query.all()
        _batch_status[run_id]["total_cases"] = len(cases)
        _batch_cases[run_id] = [c.id for c in cases]

        logger.info(f"Starting batch recovery", extra={"run_id": run_id, "case_count": len(cases)})

        for case in cases:
            _batch_status[run_id]["current_case_id"] = case.id
            set_case_id(case.id)

            try:
                _process_case(db, case, correlation_id, audit_service)
                _batch_status[run_id]["processed_cases"] += 1

                # Refresh case to avoid expired object issues
                try:
                    db.refresh(case)
                except Exception:
                    # Re-query the case if refresh fails
                    case = db.query(Case).filter(Case.id == case.id).first()

                outcome = db.query(Outcome).filter(Outcome.case_id == case.id).first()
                if outcome and outcome.recovered_amount > 0:
                    _batch_status[run_id]["succeeded_cases"] += 1
                    _batch_status[run_id]["total_recovered"] += outcome.recovered_amount
                elif case.status == CaseStatus.ESCALATED:
                    _batch_status[run_id]["escalated_cases"] += 1
                else:
                    _batch_status[run_id]["failed_cases"] += 1

            except Exception as e:
                logger.error(f"Error processing case {case.id}", extra={"error": str(e)})
                _batch_status[run_id]["failed_cases"] += 1
                _batch_status[run_id]["processed_cases"] += 1

        _batch_status[run_id]["status"] = "completed"
        _batch_status[run_id]["completed_at"] = datetime.utcnow()
        _batch_status[run_id]["current_case_id"] = None

        audit_service.log_batch_completed(run_id, _batch_status[run_id], correlation_id)

        logger.info(f"Batch recovery completed", extra={"run_id": run_id, **_batch_status[run_id]})

    finally:
        clear_context()
        db.close()


def _process_case(db: Session, case: Case, correlation_id: str, audit_service: AuditService) -> None:
    logger.info(f"Processing case", extra={"case_id": case.id})

    audit_service.log_diagnosis_started(case, correlation_id)
    case.status = CaseStatus.DIAGNOSING
    db.commit()

    # Run agents sequentially to avoid async/session issues
    agent_analyses = run_blackboard_diagnosis_sync(case, db, correlation_id)
    diagnosis = run_controller(db, case, agent_analyses)

    if diagnosis.convergence_status in [ConvergenceStatus.DISAGREED, ConvergenceStatus.INSUFFICIENT_CONFIDENCE, ConvergenceStatus.AGENT_ERROR]:
        case.status = CaseStatus.NEEDS_REVIEW
        diagnosis.escalated_to_human = True
        db.commit()
        audit_service.log_diagnosis_needs_review(case, diagnosis.controller_reasoning, correlation_id)
        audit_service.log_human_review_requested(case, diagnosis.controller_reasoning, correlation_id)
        return

    case.status = CaseStatus.DIAGNOSED
    audit_service.log_diagnosis_committed(case, diagnosis.category.value, diagnosis.confidence, diagnosis.convergence_status.value, correlation_id)
    db.commit()

    policy_decision = _run_policy_engine(db, case, diagnosis, correlation_id, audit_service)

    if policy_decision.status in [PolicyDecisionStatus.REJECTED, PolicyDecisionStatus.STOPPED]:
        case.status = CaseStatus.STOPPED
        db.commit()
        audit_service.log_policy_stopped(case, policy_decision.stopping_rules_triggered or [], correlation_id)
        _create_outcome(db, case, OutcomeStatus.STOPPED, 0.0, correlation_id, audit_service)
        return

    if policy_decision.status == PolicyDecisionStatus.ESCALATED:
        case.status = CaseStatus.ESCALATED
        db.commit()
        audit_service.log_policy_escalated(case, policy_decision.escalation_reason or "", correlation_id)
        audit_service.log_human_review_requested(case, policy_decision.escalation_reason or "", correlation_id)
        _create_outcome(db, case, OutcomeStatus.ESCALATED, 0.0, correlation_id, audit_service)
        return

    if policy_decision.requires_quorum:
        case.status = CaseStatus.QUORUM_PENDING
        db.commit()
        quorum_gate = _run_quorum_gate(db, case, policy_decision.allowed_actions, correlation_id, audit_service)

        if quorum_gate.result == QuorumResult.REJECTED:
            case.status = CaseStatus.QUORUM_REJECTED
            db.commit()
            audit_service.log_quorum_result(case, "rejected", quorum_gate.safe_votes, quorum_gate.total_verifiers, quorum_gate.final_reasoning or "", correlation_id)
            audit_service.log_human_review_requested(case, "Quorum rejected", correlation_id)
            _create_outcome(db, case, OutcomeStatus.ESCALATED, 0.0, correlation_id, audit_service)
            return
        elif quorum_gate.result == QuorumResult.PENDING:
            case.status = CaseStatus.ESCALATED
            db.commit()
            _create_outcome(db, case, OutcomeStatus.ESCALATED, 0.0, correlation_id, audit_service)
            return

        case.status = CaseStatus.QUORUM_APPROVED
        db.commit()

    # Execute recovery through Saga
    saga_orchestrator = SagaOrchestrator(
        db=db,
        case=case,
        correlation_id=correlation_id,
        action_executor=lambda action, context: simulate_action(case, action),
    )
    saga_orchestrator.start(SagaState.EXECUTING)

    allowed_actions = policy_decision.allowed_actions
    for action in allowed_actions:
        step_type = _action_to_step_type(action)
        result = saga_orchestrator.execute_step(action, step_type, {"action": action})

        if not result.success:
            # Step failed, saga handles compensation internally
            saga_orchestrator.complete(SagaState.STOPPED, "Step failed: " + (result.error or "Unknown error"))
            _create_outcome(db, case, OutcomeStatus.FAILED, 0.0, correlation_id, audit_service)
            return

    # All steps completed successfully
    saga_orchestrator.complete(SagaState.COMPLETED, "All recovery steps completed successfully")
    case.status = CaseStatus.COMPLETED
    db.commit()
    _create_outcome(db, case, OutcomeStatus.RECOVERED, case.amount, correlation_id, audit_service)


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


def _run_quorum_gate(db: Session, case: Case, actions: List[str], correlation_id: str, audit_service: AuditService) -> QuorumGate:
    action_str = ", ".join(actions)

    gate = QuorumGate(
        case_id=case.id,
        action_being_verified=action_str,
        required_votes=settings.quorum_required_votes,
        total_verifiers=settings.quorum_total_verifiers,
        safe_votes=0,
        unsafe_votes=0,
        abstain_votes=0,
        result=QuorumResult.PENDING,
    )
    db.add(gate)
    db.commit()

    audit_service.log_quorum_started(case, action_str, settings.quorum_required_votes, settings.quorum_total_verifiers, correlation_id)

    safe_count = 0
    unsafe_count = 0
    abstain_count = 0

    for verifier_id in range(1, settings.quorum_total_verifiers + 1):
        if settings.ai_mode == "mock":
            decision, confidence, reasoning, concerns = _mock_quorum_verifier(case, actions, verifier_id)
        else:
            decision, confidence, reasoning, concerns = _live_quorum_verifier(case, actions, verifier_id)

        vote = QuorumVote(
            case_id=case.id,
            verifier_id=verifier_id,
            action_being_verified=action_str,
            decision=decision,
            confidence=confidence,
            reasoning=reasoning,
            concerns=concerns,
        )
        db.add(vote)

        if decision == QuorumVoteDecision.SAFE:
            safe_count += 1
        elif decision == QuorumVoteDecision.UNSAFE:
            unsafe_count += 1
        else:
            abstain_count += 1

        audit_service.log_quorum_vote(case, verifier_id, decision.value, confidence, reasoning, correlation_id)

    gate.safe_votes = safe_count
    gate.unsafe_votes = unsafe_count
    gate.abstain_votes = abstain_count

    if safe_count >= settings.quorum_required_votes:
        gate.result = QuorumResult.APPROVED
        gate.final_reasoning = f"Quorum achieved: {safe_count}/{settings.quorum_total_verifiers} verifiers approved"
    else:
        gate.result = QuorumResult.REJECTED
        gate.escalated_to_human = True
        gate.final_reasoning = f"Quorum failed: only {safe_count}/{settings.quorum_total_verifiers} verifiers approved"

    db.commit()

    audit_service.log_quorum_result(case, gate.result.value, safe_count, settings.quorum_total_verifiers, gate.final_reasoning, correlation_id)

    return gate


def _mock_quorum_verifier(case: Case, actions: List[str], verifier_id: int):
    category = case.failure_code.value
    amount = case.amount

    if category in ["risk_block", "fraud_suspected"]:
        if verifier_id == 1:
            return QuorumVoteDecision.UNSAFE, 0.9, "High-risk action, needs human review", ["fraud_risk"]
        elif verifier_id == 2:
            return QuorumVoteDecision.UNSAFE, 0.85, "Cannot auto-approve risk-blocked payment", ["compliance"]
        else:
            return QuorumVoteDecision.ABSTAIN, 0.5, "Insufficient context", ["needs_human"]

    if category == "do_not_honor" and amount > 5000:
        if verifier_id <= 2:
            return QuorumVoteDecision.SAFE, 0.75, "Alternative method offered, customer contact limited", []
        else:
            return QuorumVoteDecision.UNSAFE, 0.7, "High value do_not_honor needs review", ["high_value"]

    if "retry" in str(actions).lower() and category in ["issuer_down", "processing_error", "network_timeout"]:
        return QuorumVoteDecision.SAFE, 0.9, "Safe retry for transient failure", []

    return QuorumVoteDecision.SAFE, 0.8, "Action appears safe", []


def _live_quorum_verifier(case: Case, actions: List[str], verifier_id: int):
    from backend.app.agents.client import call_claude_quorum
    return call_claude_quorum(case, actions, verifier_id)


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
            simulation_details={"source": "saga_completion"},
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


def get_batch_status(run_id: str) -> Optional[Dict[str, Any]]:
    return _batch_status.get(run_id)


def get_batch_cases(run_id: str, skip: int = 0, limit: int = 50) -> Optional[List[Dict[str, Any]]]:
    case_ids = _batch_cases.get(run_id)
    if not case_ids:
        return None

    db = SessionLocal()
    try:
        cases = db.query(Case).filter(Case.id.in_(case_ids[skip:skip+limit])).all()
        return [
            {
                "case_id": c.id,
                "transaction_id": c.transaction_id,
                "amount": c.amount,
                "status": c.status.value,
                "failure_code": c.failure_code.value,
            }
            for c in cases
        ]
    finally:
        db.close()