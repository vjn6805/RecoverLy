from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime
from pydantic import BaseModel

from backend.app.database import get_db
from backend.app.models import Case, Diagnosis, QuorumGate, Event, Outcome
from backend.app.metrics import aggregate_metrics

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
    metrics = aggregate_metrics(db)
    return {
        "kpi": metrics["kpi"],
        "recent_activity": metrics["recent_activity"],
        "case_feed": metrics["case_feed"],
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