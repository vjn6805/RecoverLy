from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc, func
from typing import Optional, List
from pydantic import BaseModel
from datetime import datetime

from backend.app.database import get_db
from backend.app.models import Case, AgentAnalysis, Diagnosis, PolicyDecision, QuorumVote, QuorumGate, SagaExecution, Event, Outcome
from backend.app.services import diagnose_case, recover_case

router = APIRouter()


class CaseSummary(BaseModel):
    id: str
    transaction_id: str
    merchant_id: str
    customer_id: str
    amount: float
    currency: str
    payment_method: str
    failure_code: str
    case_type: str
    status: str
    timestamp: datetime
    created_at: datetime


class CaseDetail(BaseModel):
    id: str
    transaction_id: str
    merchant_id: str
    customer_id: str
    amount: float
    currency: str
    payment_method: str
    failure_code: str
    case_type: str
    timestamp: datetime
    retry_count_so_far: int
    customer_payment_history: dict
    issuer_bank: Optional[str]
    checkout_step_where_it_failed: Optional[str]
    status: str
    ground_truth_diagnosis: Optional[str]
    ground_truth_outcome: Optional[str]
    ground_truth_recoverable_amount: Optional[float]
    ground_truth_recovery_probability: Optional[float]
    synthetic_risk_attributes: Optional[dict]
    created_at: datetime
    updated_at: datetime


class AgentAnalysisResponse(BaseModel):
    id: str
    agent_type: str
    hypothesis: str
    confidence: float
    reasoning: Optional[str]
    evidence_summary: Optional[dict]
    processing_time_ms: Optional[int]
    error: Optional[str]
    created_at: datetime


class DiagnosisResponse(BaseModel):
    id: str
    category: str
    confidence: float
    convergence_status: str
    agreeing_agents: Optional[list]
    disagreeing_agents: Optional[list]
    controller_reasoning: Optional[str]
    requires_quorum: bool
    escalated_to_human: bool
    created_at: datetime


class PolicyDecisionResponse(BaseModel):
    id: str
    diagnosis_category: str
    status: str
    allowed_actions: list
    blocked_actions: Optional[list]
    stopping_rules_triggered: Optional[list]
    requires_quorum: bool
    escalation_reason: Optional[str]
    max_retries: Optional[int]
    max_contacts: Optional[int]
    cooldown_hours: Optional[int]
    created_at: datetime


class QuorumVoteResponse(BaseModel):
    id: str
    verifier_id: int
    action_being_verified: str
    decision: str
    confidence: float
    reasoning: Optional[str]
    concerns: Optional[list]
    created_at: datetime


class QuorumGateResponse(BaseModel):
    id: str
    action_being_verified: str
    required_votes: int
    total_verifiers: int
    safe_votes: int
    unsafe_votes: int
    abstain_votes: int
    result: str
    final_reasoning: Optional[str]
    escalated_to_human: bool
    created_at: datetime


class SagaStepResponse(BaseModel):
    id: str
    step_number: int
    step_type: str
    status: str
    action_details: Optional[dict]
    result_details: Optional[dict]
    error: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]


class SagaExecutionResponse(BaseModel):
    id: str
    current_state: str
    previous_state: Optional[str]
    total_steps: int
    completed_steps: int
    failed_steps: int
    compensation_steps: int
    is_terminal: bool
    terminal_reason: Optional[str]
    steps: List[SagaStepResponse]
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime]


class EventResponse(BaseModel):
    id: str
    event_type: str
    actor: str
    payload: Optional[dict]
    correlation_id: Optional[str]
    timestamp: datetime


class OutcomeResponse(BaseModel):
    id: str
    status: str
    recovered_amount: float
    recovery_probability_used: Optional[float]
    simulation_seed: Optional[str]
    simulation_details: Optional[dict]
    attempts_made: Optional[list]
    final_failure_reason: Optional[str]
    created_at: datetime
    updated_at: datetime


@router.get("/cases", response_model=List[CaseSummary])
async def list_cases(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: Optional[str] = None,
    case_type: Optional[str] = None,
    failure_code: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(Case)
    if status:
        query = query.filter(Case.status == status)
    if case_type:
        query = query.filter(Case.case_type == case_type)
    if failure_code:
        query = query.filter(Case.failure_code == failure_code)
    cases = query.order_by(desc(Case.created_at)).offset(skip).limit(limit).all()
    return cases


@router.get("/cases/{case_id}", response_model=CaseDetail)
async def get_case(case_id: str, db: Session = Depends(get_db)):
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


class DiagnoseRequest(BaseModel):
    correlation_id: Optional[str] = None


class DiagnoseResponse(BaseModel):
    success: bool
    status: str
    message: str
    diagnosis: Optional[DiagnosisResponse] = None


class RecoverRequest(BaseModel):
    correlation_id: Optional[str] = None


class RecoverResponse(BaseModel):
    success: bool
    status: str
    message: str
    recovered_amount: Optional[float] = None
    stopping_rules: Optional[list] = None
    escalation_reason: Optional[str] = None
    quorum_reasoning: Optional[str] = None


@router.post("/cases/{case_id}/diagnose", response_model=DiagnoseResponse)
async def diagnose_case_endpoint(
    case_id: str,
    request: DiagnoseRequest,
    db: Session = Depends(get_db),
):
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    try:
        result = diagnose_case(db, case_id, request.correlation_id)
        diagnosis_response = None
        if result.get("diagnosis"):
            diag = result["diagnosis"]
            diagnosis_response = DiagnosisResponse(
                id=diag.id,
                category=diag.category.value if hasattr(diag.category, 'value') else diag.category,
                confidence=diag.confidence,
                convergence_status=diag.convergence_status.value if hasattr(diag.convergence_status, 'value') else diag.convergence_status,
                agreeing_agents=diag.agreeing_agents,
                disagreeing_agents=diag.disagreeing_agents,
                controller_reasoning=diag.controller_reasoning,
                requires_quorum=diag.requires_quorum,
                escalated_to_human=diag.escalated_to_human,
                created_at=diag.created_at,
            )
        return DiagnoseResponse(
            success=result["success"],
            status=result["status"],
            message=result["message"],
            diagnosis=diagnosis_response,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/cases/{case_id}/recover", response_model=RecoverResponse)
async def recover_case_endpoint(
    case_id: str,
    request: RecoverRequest,
    db: Session = Depends(get_db),
):
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    try:
        result = recover_case(db, case_id, request.correlation_id)
        return RecoverResponse(
            success=result["success"],
            status=result["status"],
            message=result["message"],
            recovered_amount=result.get("recovered_amount"),
            stopping_rules=result.get("stopping_rules"),
            escalation_reason=result.get("escalation_reason"),
            quorum_reasoning=result.get("quorum_reasoning"),
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/cases/{case_id}/agents", response_model=List[AgentAnalysisResponse])
async def get_case_agents(case_id: str, db: Session = Depends(get_db)):
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    analyses = db.query(AgentAnalysis).filter(AgentAnalysis.case_id == case_id).all()
    return analyses


@router.get("/cases/{case_id}/diagnosis", response_model=DiagnosisResponse)
async def get_case_diagnosis(case_id: str, db: Session = Depends(get_db)):
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    diagnosis = db.query(Diagnosis).filter(Diagnosis.case_id == case_id).first()
    if not diagnosis:
        raise HTTPException(status_code=404, detail="Diagnosis not found")
    return diagnosis


@router.get("/cases/{case_id}/policy", response_model=PolicyDecisionResponse)
async def get_case_policy(case_id: str, db: Session = Depends(get_db)):
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    policy = db.query(PolicyDecision).filter(PolicyDecision.case_id == case_id).first()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy decision not found")
    return policy


@router.get("/cases/{case_id}/quorum")
async def get_case_quorum(case_id: str, db: Session = Depends(get_db)):
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    votes = db.query(QuorumVote).filter(QuorumVote.case_id == case_id).all()
    gate = db.query(QuorumGate).filter(QuorumGate.case_id == case_id).first()
    return {
        "votes": [
            {
                "id": v.id,
                "verifier_id": v.verifier_id,
                "action_being_verified": v.action_being_verified,
                "decision": v.decision.value if hasattr(v.decision, 'value') else v.decision,
                "confidence": v.confidence,
                "reasoning": v.reasoning,
                "concerns": v.concerns,
                "created_at": v.created_at,
            }
            for v in votes
        ],
        "gate": {
            "id": gate.id if gate else None,
            "action_being_verified": gate.action_being_verified if gate else None,
            "required_votes": gate.required_votes if gate else None,
            "total_verifiers": gate.total_verifiers if gate else None,
            "safe_votes": gate.safe_votes if gate else None,
            "unsafe_votes": gate.unsafe_votes if gate else None,
            "abstain_votes": gate.abstain_votes if gate else None,
            "result": gate.result.value if gate and hasattr(gate.result, 'value') else (gate.result if gate else None),
            "final_reasoning": gate.final_reasoning if gate else None,
            "escalated_to_human": gate.escalated_to_human if gate else None,
            "created_at": gate.created_at if gate else None,
        } if gate else None,
    }


@router.get("/cases/{case_id}/saga", response_model=SagaExecutionResponse)
async def get_case_saga(case_id: str, db: Session = Depends(get_db)):
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    saga = db.query(SagaExecution).filter(SagaExecution.case_id == case_id).first()
    if not saga:
        raise HTTPException(status_code=404, detail="Saga execution not found")
    return saga


@router.get("/cases/{case_id}/events", response_model=List[EventResponse])
async def get_case_events(case_id: str, db: Session = Depends(get_db)):
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    events = db.query(Event).filter(Event.case_id == case_id).order_by(Event.timestamp).all()
    return events


@router.get("/cases/{case_id}/outcome", response_model=OutcomeResponse)
async def get_case_outcome(case_id: str, db: Session = Depends(get_db)):
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    outcome = db.query(Outcome).filter(Outcome.case_id == case_id).first()
    if not outcome:
        raise HTTPException(status_code=404, detail="Outcome not found")
    return outcome