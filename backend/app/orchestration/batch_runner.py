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

logger = get_logger(__name__)

_batch_status: Dict[str, Dict[str, Any]] = {}
_batch_cases: Dict[str, List[str]] = {}


def run_batch_recovery(run_id: str, case_ids: Optional[List[str]] = None, limit: Optional[int] = None) -> None:
    db = SessionLocal()
    correlation_id = str(uuid.uuid4())
    set_correlation_id(correlation_id)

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
                _process_case(db, case, correlation_id)
                _batch_status[run_id]["processed_cases"] += 1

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

        logger.info(f"Batch recovery completed", extra={"run_id": run_id, **_batch_status[run_id]})

    finally:
        clear_context()
        db.close()


def _process_case(db: Session, case: Case, correlation_id: str) -> None:
    logger.info(f"Processing case", extra={"case_id": case.id})

    _emit_event(db, case.id, EventType.DIAGNOSIS_STARTED, EventActor.SYSTEM, correlation_id=correlation_id)
    case.status = CaseStatus.DIAGNOSING
    db.commit()

    agent_analyses = _run_blackboard_diagnosis(db, case, correlation_id)
    diagnosis = _run_controller(db, case, agent_analyses, correlation_id)

    if diagnosis.convergence_status in [ConvergenceStatus.DISAGREED, ConvergenceStatus.INSUFFICIENT_CONFIDENCE, ConvergenceStatus.AGENT_ERROR]:
        case.status = CaseStatus.NEEDS_REVIEW
        diagnosis.escalated_to_human = True
        db.commit()
        _emit_event(db, case.id, EventType.DIAGNOSIS_NEEDS_REVIEW, EventActor.CONTROLLER,
                    {"reason": diagnosis.controller_reasoning}, correlation_id)
        _emit_event(db, case.id, EventType.HUMAN_REVIEW_REQUESTED, EventActor.SYSTEM,
                    {"reason": diagnosis.controller_reasoning}, correlation_id)
        return

    case.status = CaseStatus.DIAGNOSED
    _emit_event(db, case.id, EventType.DIAGNOSIS_COMMITTED, EventActor.CONTROLLER,
                {"category": diagnosis.category.value, "confidence": diagnosis.confidence}, correlation_id)
    db.commit()

    policy_decision = _run_policy_engine(db, case, diagnosis, correlation_id)

    if policy_decision.status in [PolicyDecisionStatus.REJECTED, PolicyDecisionStatus.STOPPED]:
        case.status = CaseStatus.STOPPED
        db.commit()
        _emit_event(db, case.id, EventType.POLICY_STOPPED, EventActor.POLICY_ENGINE,
                    {"reason": policy_decision.escalation_reason}, correlation_id)
        _create_outcome(db, case, OutcomeStatus.STOPPED, 0.0, correlation_id)
        return

    if policy_decision.status == PolicyDecisionStatus.ESCALATED:
        case.status = CaseStatus.ESCALATED
        db.commit()
        _emit_event(db, case.id, EventType.POLICY_ESCALATED, EventActor.POLICY_ENGINE,
                    {"reason": policy_decision.escalation_reason}, correlation_id)
        _emit_event(db, case.id, EventType.HUMAN_REVIEW_REQUESTED, EventActor.SYSTEM,
                    {"reason": policy_decision.escalation_reason}, correlation_id)
        _create_outcome(db, case, OutcomeStatus.ESCALATED, 0.0, correlation_id)
        return

    if policy_decision.requires_quorum:
        case.status = CaseStatus.QUORUM_PENDING
        db.commit()
        quorum_gate = _run_quorum_gate(db, case, policy_decision.allowed_actions, correlation_id)

        if quorum_gate.result == QuorumResult.REJECTED:
            case.status = CaseStatus.QUORUM_REJECTED
            db.commit()
            _emit_event(db, case.id, EventType.QUORUM_REJECTED, EventActor.QUORUM_VERIFIER,
                        {"reasoning": quorum_gate.final_reasoning}, correlation_id)
            _emit_event(db, case.id, EventType.HUMAN_REVIEW_REQUESTED, EventActor.SYSTEM,
                        {"reason": "Quorum rejected"}, correlation_id)
            _create_outcome(db, case, OutcomeStatus.ESCALATED, 0.0, correlation_id)
            return
        elif quorum_gate.result == QuorumResult.PENDING:
            case.status = CaseStatus.ESCALATED
            db.commit()
            _create_outcome(db, case, OutcomeStatus.ESCALATED, 0.0, correlation_id)
            return

    saga_execution = _run_saga(db, case, policy_decision.allowed_actions, correlation_id)

    if saga_execution.is_terminal:
        if saga_execution.current_state == SagaState.COMPLETED:
            case.status = CaseStatus.COMPLETED
        elif saga_execution.current_state == SagaState.STOPPED:
            case.status = CaseStatus.STOPPED
        elif saga_execution.current_state == SagaState.ESCALATED:
            case.status = CaseStatus.ESCALATED
        elif saga_execution.current_state == SagaState.FAILED:
            case.status = CaseStatus.FAILED
        db.commit()


def _run_blackboard_diagnosis(db: Session, case: Case, correlation_id: str) -> List[AgentAnalysis]:
    analyses = []

    for agent_type in [AgentType.BANK_NETWORK, AgentType.CUSTOMER_BEHAVIOR, AgentType.UX_FUNNEL]:
        analysis = _call_specialist_agent(db, case, agent_type, correlation_id)
        analyses.append(analysis)

    return analyses


def _call_specialist_agent(db: Session, case: Case, agent_type: AgentType, correlation_id: str) -> AgentAnalysis:
    import time
    start_time = time.time()

    if settings.ai_mode == "mock":
        hypothesis, confidence, reasoning, evidence = _mock_agent_response(case, agent_type)
        error = None
    else:
        hypothesis, confidence, reasoning, evidence, error = _live_agent_response(case, agent_type)

    processing_time = int((time.time() - start_time) * 1000)

    analysis = AgentAnalysis(
        case_id=case.id,
        agent_type=agent_type,
        hypothesis=hypothesis,
        confidence=confidence,
        reasoning=reasoning,
        evidence_summary=evidence,
        processing_time_ms=processing_time,
        error=error,
    )
    db.add(analysis)
    db.commit()

    _emit_event(db, case.id, EventType.AGENT_ANALYSIS_COMPLETED, _agent_to_actor(agent_type),
                {"hypothesis": hypothesis, "confidence": confidence}, correlation_id)

    return analysis


def _mock_agent_response(case: Case, agent_type: AgentType):
    failure_code = case.failure_code.value
    risk_attrs = case.synthetic_risk_attributes or {}
    payment_history = case.customer_payment_history or {}

    if agent_type == AgentType.BANK_NETWORK:
        if failure_code in ["insufficient_funds", "do_not_honor", "limit_exceeded"]:
            return "insufficient_funds", 0.85, "Bank signals indicate insufficient funds", {"failure_code": failure_code}
        elif failure_code in ["issuer_down", "network_timeout", "processing_error"]:
            return "issuer_down", 0.9, "Issuer/network issues detected", {"failure_code": failure_code}
        elif failure_code in ["risk_block", "fraud_suspected"]:
            return "risk_block", 0.8, "Risk system blocked transaction", {"velocity": risk_attrs.get("velocity_check")}
        elif failure_code in ["card_expired", "invalid_card"]:
            return failure_code, 0.95, "Card validation failed", {"failure_code": failure_code}
        else:
            return "unknown", 0.4, "Unclear bank signal", {"failure_code": failure_code}

    elif agent_type == AgentType.CUSTOMER_BEHAVIOR:
        if failure_code == "user_abandoned" or case.case_type.value == "checkout_abandonment":
            return "user_abandoned", 0.9, "Customer abandoned checkout", {"step": case.checkout_step_where_it_failed}
        elif failure_code in ["insufficient_funds", "do_not_honor"]:
            late_payments = payment_history.get("late_payments", 0)
            if late_payments > 3:
                return "insufficient_funds", 0.8, "Customer has history of late payments", {"late_payments": late_payments}
            return "insufficient_funds", 0.7, "Likely temporary insufficient funds", {"late_payments": late_payments}
        elif failure_code in ["risk_block", "fraud_suspected"]:
            return "risk_block", 0.75, "Customer behavior flags risk", {"risk_attrs": risk_attrs}
        else:
            return "unknown", 0.35, "Insufficient behavioral signals", {}

    elif agent_type == AgentType.UX_FUNNEL:
        if case.case_type.value == "checkout_abandonment" or failure_code == "user_abandoned":
            step = case.checkout_step_where_it_failed or "unknown"
            return "user_abandoned", 0.88, f"Abandonment at {step}", {"checkout_step": step}
        elif failure_code in ["processing_error", "network_timeout"]:
            return "processing_error", 0.7, "UX friction detected during payment", {"failure_code": failure_code}
        else:
            return "unknown", 0.3, "No UX signals", {}

    return "unknown", 0.2, "No match", {}


def _live_agent_response(case: Case, agent_type: AgentType):
    from backend.app.agents.client import call_claude_agent
    return call_claude_agent(case, agent_type)


def _agent_to_actor(agent_type: AgentType) -> EventActor:
    mapping = {
        AgentType.BANK_NETWORK: EventActor.BANK_NETWORK_AGENT,
        AgentType.CUSTOMER_BEHAVIOR: EventActor.CUSTOMER_BEHAVIOR_AGENT,
        AgentType.UX_FUNNEL: EventActor.UX_FUNNEL_AGENT,
    }
    return mapping.get(agent_type, EventActor.SYSTEM)


def _run_controller(db: Session, case: Case, analyses: List[AgentAnalysis], correlation_id: str):
    hypotheses = [a.hypothesis for a in analyses]
    confidences = [a.confidence for a in analyses]

    unique_hypotheses = list(set(hypotheses))
    if len(unique_hypotheses) == 1:
        final_hypothesis = unique_hypotheses[0]
        avg_confidence = sum(confidences) / len(confidences)
        convergence = ConvergenceStatus.AGREED
        agreeing = [a.agent_type.value for a in analyses]
        disagreeing = []
        reasoning = f"All three agents agreed on {final_hypothesis}"
    else:
        hypothesis_counts = {}
        for h in hypotheses:
            hypothesis_counts[h] = hypothesis_counts.get(h, 0) + 1

        max_count = max(hypothesis_counts.values())
        top_hypotheses = [h for h, c in hypothesis_counts.items() if c == max_count]

        if max_count >= 2:
            final_hypothesis = top_hypotheses[0]
            avg_confidence = sum(a.confidence for a in analyses if a.hypothesis == final_hypothesis) / max_count
            convergence = ConvergenceStatus.PARTIAL_AGREEMENT
            agreeing = [a.agent_type.value for a in analyses if a.hypothesis == final_hypothesis]
            disagreeing = [a.agent_type.value for a in analyses if a.hypothesis != final_hypothesis]
            reasoning = f"Partial agreement: {max_count}/3 agents chose {final_hypothesis}"
        else:
            final_hypothesis = "needs_review"
            avg_confidence = sum(confidences) / len(confidences)
            convergence = ConvergenceStatus.DISAGREED
            agreeing = []
            disagreeing = [a.agent_type.value for a in analyses]
            reasoning = f"Three-way disagreement: {', '.join(hypotheses)}"

    diagnosis = Diagnosis(
        case_id=case.id,
        category=DiagnosisCategory(final_hypothesis) if final_hypothesis != "needs_review" else DiagnosisCategory.NEEDS_REVIEW,
        confidence=avg_confidence,
        convergence_status=convergence,
        agreeing_agents=agreeing,
        disagreeing_agents=disagreeing,
        controller_reasoning=reasoning,
        requires_quorum=final_hypothesis in ["risk_block", "fraud_suspected", "do_not_honor"],
        escalated_to_human=convergence in [ConvergenceStatus.DISAGREED, ConvergenceStatus.INSUFFICIENT_CONFIDENCE],
    )
    db.add(diagnosis)
    db.commit()

    return diagnosis


def _run_policy_engine(db: Session, case: Case, diagnosis: Diagnosis, correlation_id: str) -> PolicyDecision:
    category = diagnosis.category.value
    amount = case.amount

    policy_map = {
        "insufficient_funds": {
            "actions": [PolicyActionType.RETRY_WITH_DELAY, PolicyActionType.OFFER_ALTERNATIVE_METHOD],
            "max_retries": 3,
            "max_contacts": 2,
            "cooldown_hours": 72,
            "requires_quorum": amount > 10000,
        },
        "issuer_down": {
            "actions": [PolicyActionType.RETRY_PAYMENT],
            "max_retries": 2,
            "max_contacts": 0,
            "cooldown_hours": 2,
            "requires_quorum": False,
        },
        "risk_block": {
            "actions": [PolicyActionType.ESCALATE_TO_HUMAN],
            "max_retries": 0,
            "max_contacts": 0,
            "cooldown_hours": 0,
            "requires_quorum": True,
        },
        "user_abandoned": {
            "actions": [PolicyActionType.SEND_REMINDER],
            "max_retries": 0,
            "max_contacts": 2,
            "cooldown_hours": 24,
            "requires_quorum": amount > 5000,
        },
        "card_expired": {
            "actions": [PolicyActionType.OFFER_ALTERNATIVE_METHOD, PolicyActionType.SEND_REMINDER],
            "max_retries": 1,
            "max_contacts": 1,
            "cooldown_hours": 24,
            "requires_quorum": False,
        },
        "invalid_card": {
            "actions": [PolicyActionType.OFFER_ALTERNATIVE_METHOD, PolicyActionType.SEND_REMINDER],
            "max_retries": 1,
            "max_contacts": 1,
            "cooldown_hours": 24,
            "requires_quorum": False,
        },
        "do_not_honor": {
            "actions": [PolicyActionType.OFFER_ALTERNATIVE_METHOD, PolicyActionType.ESCALATE_TO_HUMAN],
            "max_retries": 0,
            "max_contacts": 1,
            "cooldown_hours": 48,
            "requires_quorum": True,
        },
        "processing_error": {
            "actions": [PolicyActionType.RETRY_PAYMENT],
            "max_retries": 2,
            "max_contacts": 0,
            "cooldown_hours": 1,
            "requires_quorum": False,
        },
        "network_timeout": {
            "actions": [PolicyActionType.RETRY_PAYMENT],
            "max_retries": 2,
            "max_contacts": 0,
            "cooldown_hours": 1,
            "requires_quorum": False,
        },
        "fraud_suspected": {
            "actions": [PolicyActionType.ESCALATE_TO_HUMAN],
            "max_retries": 0,
            "max_contacts": 0,
            "cooldown_hours": 0,
            "requires_quorum": True,
        },
        "limit_exceeded": {
            "actions": [PolicyActionType.OFFER_ALTERNATIVE_METHOD, PolicyActionType.SEND_REMINDER],
            "max_retries": 1,
            "max_contacts": 1,
            "cooldown_hours": 24,
            "requires_quorum": amount > 10000,
        },
        "unknown": {
            "actions": [PolicyActionType.ESCALATE_TO_HUMAN],
            "max_retries": 0,
            "max_contacts": 0,
            "cooldown_hours": 0,
            "requires_quorum": False,
        },
    }

    policy = policy_map.get(category, policy_map["unknown"])

    stopping_rules = []
    if case.retry_count_so_far >= policy["max_retries"]:
        stopping_rules.append(f"Max retries ({policy['max_retries']}) exceeded")

    payment_history = case.customer_payment_history or {}
    if payment_history.get("do_not_contact", False) and policy["max_contacts"] > 0:
        stopping_rules.append("Customer opted out of contact")

    if category == "risk_block" and case.retry_count_so_far > 0:
        stopping_rules.append("Risk-blocked cases cannot be retried")

    if stopping_rules:
        policy_decision = PolicyDecision(
            case_id=case.id,
            diagnosis_category=category,
            status=PolicyDecisionStatus.STOPPED,
            allowed_actions=[],
            blocked_actions=[a.value for a in policy["actions"]],
            stopping_rules_triggered=stopping_rules,
            requires_quorum=False,
            escalation_reason="; ".join(stopping_rules),
        )
    else:
        policy_decision = PolicyDecision(
            case_id=case.id,
            diagnosis_category=category,
            status=PolicyDecisionStatus.APPROVED,
            allowed_actions=[a.value for a in policy["actions"]],
            blocked_actions=[],
            stopping_rules_triggered=[],
            requires_quorum=policy["requires_quorum"],
            max_retries=policy["max_retries"],
            max_contacts=policy["max_contacts"],
            cooldown_hours=policy["cooldown_hours"],
            amount_threshold=str(amount) if policy["requires_quorum"] else None,
        )

    db.add(policy_decision)
    db.commit()

    _emit_event(db, case.id, EventType.POLICY_EVALUATED, EventActor.POLICY_ENGINE,
                {"category": category, "actions": [a.value for a in policy["actions"]]}, correlation_id)

    if policy_decision.status == PolicyDecisionStatus.APPROVED:
        _emit_event(db, case.id, EventType.POLICY_APPROVED, EventActor.POLICY_ENGINE,
                    {"actions": policy_decision.allowed_actions}, correlation_id)
    elif policy_decision.status == PolicyDecisionStatus.STOPPED:
        _emit_event(db, case.id, EventType.POLICY_STOPPED, EventActor.POLICY_ENGINE,
                    {"rules": stopping_rules}, correlation_id)
    else:
        _emit_event(db, case.id, EventType.POLICY_ESCALATED, EventActor.POLICY_ENGINE,
                    {"reason": policy_decision.escalation_reason}, correlation_id)

    return policy_decision


def _run_quorum_gate(db: Session, case: Case, actions: List[str], correlation_id: str) -> QuorumGate:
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

    _emit_event(db, case.id, EventType.QUORUM_STARTED, EventActor.QUORUM_VERIFIER,
                {"action": action_str, "required_votes": settings.quorum_required_votes}, correlation_id)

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

        _emit_event(db, case.id, EventType.QUORUM_VOTE_CAST, EventActor.QUORUM_VERIFIER,
                    {"verifier_id": verifier_id, "decision": decision.value, "confidence": confidence}, correlation_id)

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

    if gate.result == QuorumResult.APPROVED:
        _emit_event(db, case.id, EventType.QUORUM_APPROVED, EventActor.QUORUM_VERIFIER,
                    {"safe_votes": safe_count, "total": settings.quorum_total_verifiers}, correlation_id)
    else:
        _emit_event(db, case.id, EventType.QUORUM_REJECTED, EventActor.QUORUM_VERIFIER,
                    {"reasoning": gate.final_reasoning}, correlation_id)
        _emit_event(db, case.id, EventType.HUMAN_REVIEW_REQUESTED, EventActor.SYSTEM,
                    {"reason": "Quorum rejected"}, correlation_id)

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


def _run_saga(db: Session, case: Case, allowed_actions: List[str], correlation_id: str) -> SagaExecution:
    saga = SagaExecution(
        case_id=case.id,
        current_state=SagaState.EXECUTING,
        total_steps=len(allowed_actions),
        completed_steps=0,
        is_terminal=False,
    )
    db.add(saga)
    db.commit()

    _emit_event(db, case.id, EventType.SAGA_STARTED, EventActor.SAGA_EXECUTOR,
                {"actions": allowed_actions}, correlation_id)

    for i, action in enumerate(allowed_actions):
        step = SagaStep(
            saga_execution_id=saga.id,
            step_number=i + 1,
            step_type=_action_to_step_type(action),
            status=SagaStepStatus.IN_PROGRESS,
            action_details={"action": action},
            started_at=datetime.utcnow(),
        )
        db.add(step)
        db.commit()

        _emit_event(db, case.id, EventType.SAGA_STEP_STARTED, EventActor.SAGA_EXECUTOR,
                    {"step_number": i + 1, "action": action}, correlation_id)

        case.status = CaseStatus.EXECUTING
        db.commit()

        result, success = _execute_saga_step(db, case, action, correlation_id)

        step.status = SagaStepStatus.COMPLETED if success else SagaStepStatus.FAILED
        step.result_details = result
        step.completed_at = datetime.utcnow()
        db.commit()

        if success:
            saga.completed_steps += 1
            _emit_event(db, case.id, EventType.SAGA_STEP_COMPLETED, EventActor.SAGA_EXECUTOR,
                        {"step_number": i + 1, "action": action, "result": result}, correlation_id)
        else:
            saga.failed_steps += 1
            step.error = result.get("error", "Step failed")
            _emit_event(db, case.id, EventType.SAGA_STEP_FAILED, EventActor.SAGA_EXECUTOR,
                        {"step_number": i + 1, "action": action, "error": step.error}, correlation_id)

            if _should_compensate(action):
                comp_step = SagaStep(
                    saga_execution_id=saga.id,
                    step_number=saga.total_steps + saga.compensation_steps + 1,
                    step_type=SagaStepType.COMPENSATION,
                    status=SagaStepStatus.COMPLETED,
                    action_details={"compensation_for": action},
                    result_details={"compensated": True},
                    completed_at=datetime.utcnow(),
                )
                db.add(comp_step)
                saga.compensation_steps += 1
                _emit_event(db, case.id, EventType.SAGA_COMPENSATION, EventActor.SAGA_EXECUTOR,
                            {"compensated_action": action}, correlation_id)
            break

    if saga.failed_steps == 0 and saga.completed_steps == saga.total_steps:
        saga.current_state = SagaState.COMPLETED
        saga.is_terminal = True
        saga.completed_at = datetime.utcnow()
        _emit_event(db, case.id, EventType.SAGA_COMPLETED, EventActor.SAGA_EXECUTOR, {}, correlation_id)
        _create_outcome(db, case, OutcomeStatus.RECOVERED, case.amount, correlation_id)
    elif saga.failed_steps > 0:
        saga.current_state = SagaState.STOPPED
        saga.is_terminal = True
        saga.terminal_reason = "Step failed"
        saga.completed_at = datetime.utcnow()
        _emit_event(db, case.id, EventType.SAGA_STOPPED, EventActor.SAGA_EXECUTOR,
                    {"reason": "Step failed"}, correlation_id)
        _create_outcome(db, case, OutcomeStatus.FAILED, 0.0, correlation_id)

    db.commit()
    return saga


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


def _execute_saga_step(db: Session, case: Case, action: str, correlation_id: str) -> tuple[dict, bool]:
    from backend.app.simulation.outcome_engine import simulate_action

    result = simulate_action(case, action)
    return result, result.get("success", False)


def _should_compensate(action: str) -> bool:
    return action in ["retry_payment", "retry_with_delay", "contact_customer", "send_reminder"]


def _create_outcome(db: Session, case: Case, status: OutcomeStatus, recovered_amount: float, correlation_id: str):
    from backend.app.simulation.outcome_engine import simulate_final_outcome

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

    _emit_event(db, case.id, EventType.OUTCOME_SIMULATED, EventActor.SIMULATION_ENGINE,
                {"status": status.value, "recovered_amount": recovered_amount}, correlation_id)

    if status == OutcomeStatus.RECOVERED:
        _emit_event(db, case.id, EventType.RECOVERY_SUCCEEDED, EventActor.SIMULATION_ENGINE,
                    {"amount": recovered_amount}, correlation_id)
    elif status in [OutcomeStatus.FAILED, OutcomeStatus.STOPPED]:
        _emit_event(db, case.id, EventType.RECOVERY_FAILED, EventActor.SIMULATION_ENGINE,
                    {"reason": status.value}, correlation_id)


def _emit_event(db: Session, case_id: str, event_type: EventType, actor: EventActor,
                payload: dict = None, correlation_id: str = None):
    event = Event(
        case_id=case_id,
        event_type=event_type,
        actor=actor,
        payload=payload,
        correlation_id=correlation_id,
    )
    db.add(event)
    db.commit()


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