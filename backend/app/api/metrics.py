from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Dict, Any

from backend.app.database import get_db
from backend.app.metrics import calculate_metrics, aggregate_metrics

router = APIRouter()


@router.get("/metrics")
async def get_metrics(db: Session = Depends(get_db)):
    return calculate_metrics(db)


@router.get("/metrics/summary")
async def get_metrics_summary(db: Session = Depends(get_db)):
    metrics = calculate_metrics(db)
    return {
        "total_cases": metrics["total_cases"],
        "total_failed_amount": metrics["total_failed_amount"],
        "total_recovered_amount": metrics["total_recovered_amount"],
        "recovery_rate": metrics["recovery_rate"],
        "diagnosis_accuracy": metrics["diagnosis_accuracy"],
        "auto_resolved_count": metrics["auto_resolved_count"],
        "human_escalation_count": metrics["human_escalation_count"],
        "policy_stopped_count": metrics["policy_stopped_count"],
        "quorum_approval_rate": metrics["quorum_approval_rate"],
        "quorum_rejection_count": metrics["quorum_rejection_count"],
        "disagreement_count": metrics["disagreement_count"],
        "human_review_count": metrics["human_review_count"],
        "average_recovery_amount": metrics["average_recovery_amount"],
    }


@router.get("/metrics/dashboard")
async def get_dashboard_metrics(db: Session = Depends(get_db)):
    return aggregate_metrics(db)