from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Optional
from datetime import datetime, timedelta
from pydantic import BaseModel

from backend.app.database import get_db
from backend.app.models import Case, Diagnosis, QuorumGate, SagaExecution, Event, Outcome

router = APIRouter()


class KPICard(BaseModel):
    total_failed_payments: int
    total_recovered: float
    recovery_rate: float
    diagnosis_accuracy: float
    auto_resolved: int
    human_escalations: int


class RecentActivity(BaseModel):
    id: str
    case_id: str
    transaction_id: str
    event_type: str
    actor: str
    timestamp: datetime
    summary: str


class CaseFeedItem(BaseModel):
    case_id: str
    transaction_id: str
    amount: float
    failure_code: str
    case_type: str
    status: str
    diagnosis: Optional[str]
    recovery_status: Optional[str]
    recovered_amount: float
    timestamp: datetime


@router.get("/dashboard/overview", response_model=dict)
async def get_dashboard_overview(db: Session = Depends(get_db)):
    total_cases = db.query(func.count(Case.id)).scalar() or 0

    total_failed = float(db.query(func.sum(Case.amount)).scalar() or 0)

    outcomes = db.query(Outcome).all()
    total_recovered = sum(o.recovered_amount for o in outcomes)
    recovered_count = sum(1 for o in outcomes if o.recovered_amount > 0)
    recovery_rate = (recovered_count / total_cases * 100) if total_cases > 0 else 0

    diagnoses = db.query(Diagnosis).all()
    correct = sum(
        1 for d in diagnoses
        if d.category.value == db.query(Case.ground_truth_diagnosis).filter(Case.id == d.case_id).scalar()
    )
    diagnosis_accuracy = (correct / len(diagnoses) * 100) if diagnoses else 0

    auto_resolved = db.query(func.count(Case.id)).filter(Case.status.in_(["completed", "stopped"])).scalar() or 0
    human_escalated = db.query(func.count(Case.id)).filter(Case.status == "escalated").scalar() or 0

    kpi = KPICard(
        total_failed_payments=total_cases,
        total_recovered=round(total_recovered, 2),
        recovery_rate=round(recovery_rate, 2),
        diagnosis_accuracy=round(diagnosis_accuracy, 2),
        auto_resolved=auto_resolved,
        human_escalations=human_escalated,
    )

    recent_events = db.query(Event).order_by(desc(Event.timestamp)).limit(20).all()
    recent_activity = [
        RecentActivity(
            id=e.id,
            case_id=e.case_id,
            transaction_id=db.query(Case.transaction_id).filter(Case.id == e.case_id).scalar() or "",
            event_type=e.event_type.value,
            actor=e.actor.value,
            timestamp=e.timestamp,
            summary=_event_summary(e),
        )
        for e in recent_events
    ]

    cases_feed = db.query(Case).order_by(desc(Case.created_at)).limit(10).all()
    case_feed = []
    for c in cases_feed:
        diag = db.query(Diagnosis).filter(Diagnosis.case_id == c.id).first()
        out = db.query(Outcome).filter(Outcome.case_id == c.id).first()
        case_feed.append(CaseFeedItem(
            case_id=c.id,
            transaction_id=c.transaction_id,
            amount=c.amount,
            failure_code=c.failure_code.value,
            case_type=c.case_type.value,
            status=c.status.value,
            diagnosis=diag.category.value if diag else None,
            recovery_status=out.status.value if out else None,
            recovered_amount=out.recovered_amount if out else 0,
            timestamp=c.created_at,
        ))

    return {
        "kpi": kpi.model_dump(),
        "recent_activity": [a.model_dump() for a in recent_activity],
        "case_feed": [c.model_dump() for c in case_feed],
    }


@router.get("/dashboard/human-review")
async def get_human_review_queue(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    review_cases = db.query(Case).filter(
        Case.status.in_(["needs_review", "escalated", "quorum_rejected"])
    ).order_by(desc(Case.updated_at)).offset(skip).limit(limit).all()

    result = []
    for c in review_cases:
        diag = db.query(Diagnosis).filter(Diagnosis.case_id == c.id).first()
        gate = db.query(QuorumGate).filter(QuorumGate.case_id == c.id).first()
        reason = "Unknown"
        if diag and diag.escalated_to_human:
            reason = diag.controller_reasoning or "AI disagreement or low confidence"
        elif gate and gate.escalated_to_human:
            reason = gate.final_reasoning or "Quorum split"
        elif c.status.value == "needs_review":
            reason = "Controller marked for review"

        result.append({
            "case_id": c.id,
            "transaction_id": c.transaction_id,
            "amount": c.amount,
            "failure_code": c.failure_code.value,
            "case_type": c.case_type.value,
            "status": c.status.value,
            "review_reason": reason,
            "diagnosis": diag.category.value if diag else None,
            "convergence_status": diag.convergence_status.value if diag else None,
            "quorum_result": gate.result.value if gate else None,
            "created_at": c.created_at,
            "updated_at": c.updated_at,
        })

    return {"items": result, "total": len(result)}


def _event_summary(event: Event) -> str:
    summaries = {
        "case_created": f"Case created",
        "case_ingested": f"Case ingested for processing",
        "diagnosis_started": "Blackboard diagnosis started",
        "agent_analysis_completed": f"Agent analysis completed",
        "agent_analysis_failed": f"Agent analysis failed",
        "diagnosis_committed": f"Diagnosis committed: {event.payload.get('category', 'unknown')}",
        "diagnosis_needs_review": "Case needs human review",
        "policy_evaluated": "Policy evaluated",
        "policy_approved": "Policy approved actions",
        "policy_rejected": "Policy rejected",
        "policy_stopped": "Policy stopped recovery",
        "policy_escalated": "Policy escalated to human",
        "quorum_started": "Quorum verification started",
        "quorum_vote_cast": "Quorum vote cast",
        "quorum_approved": "Quorum approved action",
        "quorum_rejected": "Quorum rejected action",
        "quorum_escalated": "Quorum escalated to human",
        "saga_started": "Saga execution started",
        "saga_state_changed": f"State changed to {event.payload.get('new_state', 'unknown')}",
        "saga_step_started": f"Step started: {event.payload.get('step_type', 'unknown')}",
        "saga_step_completed": f"Step completed: {event.payload.get('step_type', 'unknown')}",
        "saga_step_failed": f"Step failed: {event.payload.get('step_type', 'unknown')}",
        "saga_compensation": "Compensation action executed",
        "saga_completed": "Saga completed successfully",
        "saga_stopped": "Saga stopped",
        "saga_escalated": "Saga escalated to human",
        "outcome_simulated": "Outcome simulated",
        "recovery_succeeded": f"Recovery succeeded: ₹{event.payload.get('amount', 0)}",
        "recovery_failed": "Recovery failed",
        "human_review_requested": "Human review requested",
        "human_review_resolved": "Human review resolved",
        "error_occurred": f"Error: {event.payload.get('error', 'unknown')}",
    }
    return summaries.get(event.event_type.value, "Event recorded")