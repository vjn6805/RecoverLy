from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, case
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from pydantic import BaseModel

from backend.app.database import get_db
from backend.app.models import Case, Diagnosis, PolicyDecision, QuorumVote, QuorumGate, Outcome, MetricSnapshot

router = APIRouter()


class MetricsSummary(BaseModel):
    total_cases: int
    total_failed_amount: float
    total_recovered_amount: float
    recovery_rate: float
    diagnosis_accuracy: float
    auto_resolved_count: int
    human_escalation_count: int
    policy_stopped_count: int
    quorum_approval_rate: float
    quorum_rejection_count: int
    disagreement_count: int
    human_review_count: int
    average_recovery_amount: float


class RecoveryByDiagnosis(BaseModel):
    diagnosis: str
    cases: int
    recovered: int
    total_amount: float
    recovered_amount: float
    recovery_rate: float


class FailureDistribution(BaseModel):
    failure_code: str
    count: int
    percentage: float


class OutcomeDistribution(BaseModel):
    status: str
    count: int
    percentage: float


class AIAgreementDistribution(BaseModel):
    convergence_status: str
    count: int
    percentage: float


class RecoveredRevenueOverTime(BaseModel):
    period: str
    recovered_amount: float
    cases_count: int


class MetricsResponse(BaseModel):
    summary: MetricsSummary
    recovery_by_diagnosis: List[RecoveryByDiagnosis]
    failure_distribution: List[FailureDistribution]
    outcome_distribution: List[OutcomeDistribution]
    ai_agreement_distribution: List[AIAgreementDistribution]
    recovered_revenue_over_time: List[RecoveredRevenueOverTime]


@router.get("/metrics", response_model=MetricsResponse)
async def get_metrics(db: Session = Depends(get_db)):
    total_cases = db.query(func.count(Case.id)).scalar() or 0
    if total_cases == 0:
        return _empty_metrics()

    total_failed_amount = float(db.query(func.sum(Case.amount)).scalar() or 0)

    outcomes = db.query(Outcome).all()
    total_recovered = sum(o.recovered_amount for o in outcomes)
    recovered_cases = sum(1 for o in outcomes if o.recovered_amount > 0)
    recovery_rate = (recovered_cases / total_cases * 100) if total_cases > 0 else 0

    diagnoses = db.query(Diagnosis).all()
    correct_diagnoses = sum(
        1 for d in diagnoses
        if d.category.value == db.query(Case.ground_truth_diagnosis).filter(Case.id == d.case_id).scalar()
    )
    diagnosis_accuracy = (correct_diagnoses / len(diagnoses) * 100) if diagnoses else 0

    auto_resolved = db.query(func.count(Case.id)).filter(Case.status.in_(["completed", "stopped"])).scalar() or 0
    human_escalated = db.query(func.count(Case.id)).filter(Case.status == "escalated").scalar() or 0
    policy_stopped = db.query(func.count(PolicyDecision.id)).filter(PolicyDecision.status == "stopped").scalar() or 0

    gates = db.query(QuorumGate).all()
    quorum_approved = sum(1 for g in gates if g.result.value == "approved")
    quorum_total = len(gates)
    quorum_approval_rate = (quorum_approved / quorum_total * 100) if quorum_total > 0 else 0
    quorum_rejected = sum(1 for g in gates if g.result.value == "rejected")

    diagnoses_all = db.query(Diagnosis).all()
    disagreement_count = sum(1 for d in diagnoses_all if d.convergence_status.value in ["disagreed", "partial_agreement"])
    human_review_count = sum(1 for d in diagnoses_all if d.escalated_to_human)

    avg_recovery = total_recovered / recovered_cases if recovered_cases > 0 else 0

    recovery_by_diagnosis = _get_recovery_by_diagnosis(db)
    failure_distribution = _get_failure_distribution(db)
    outcome_distribution = _get_outcome_distribution(db)
    ai_agreement = _get_ai_agreement_distribution(db)
    revenue_over_time = _get_recovered_revenue_over_time(db)

    return MetricsResponse(
        summary=MetricsSummary(
            total_cases=total_cases,
            total_failed_amount=round(total_failed_amount, 2),
            total_recovered_amount=round(total_recovered, 2),
            recovery_rate=round(recovery_rate, 2),
            diagnosis_accuracy=round(diagnosis_accuracy, 2),
            auto_resolved_count=auto_resolved,
            human_escalation_count=human_escalated,
            policy_stopped_count=policy_stopped,
            quorum_approval_rate=round(quorum_approval_rate, 2),
            quorum_rejection_count=quorum_rejected,
            disagreement_count=disagreement_count,
            human_review_count=human_review_count,
            average_recovery_amount=round(avg_recovery, 2),
        ),
        recovery_by_diagnosis=recovery_by_diagnosis,
        failure_distribution=failure_distribution,
        outcome_distribution=outcome_distribution,
        ai_agreement_distribution=ai_agreement,
        recovered_revenue_over_time=revenue_over_time,
    )


@router.get("/metrics/summary", response_model=MetricsSummary)
async def get_metrics_summary(db: Session = Depends(get_db)):
    metrics = await get_metrics(db)
    return metrics.summary


def _empty_metrics() -> MetricsResponse:
    return MetricsResponse(
        summary=MetricsSummary(
            total_cases=0,
            total_failed_amount=0,
            total_recovered_amount=0,
            recovery_rate=0,
            diagnosis_accuracy=0,
            auto_resolved_count=0,
            human_escalation_count=0,
            policy_stopped_count=0,
            quorum_approval_rate=0,
            quorum_rejection_count=0,
            disagreement_count=0,
            human_review_count=0,
            average_recovery_amount=0,
        ),
        recovery_by_diagnosis=[],
        failure_distribution=[],
        outcome_distribution=[],
        ai_agreement_distribution=[],
        recovered_revenue_over_time=[],
    )


def _get_recovery_by_diagnosis(db: Session) -> List[RecoveryByDiagnosis]:
    results = []
    diag_categories = [
        "insufficient_funds", "issuer_down", "risk_block", "user_abandoned",
        "card_expired", "invalid_card", "do_not_honor", "processing_error",
        "network_timeout", "fraud_suspected", "limit_exceeded", "unknown",
    ]

    for cat in diag_categories:
        cases = db.query(Case).join(Diagnosis).filter(Diagnosis.category == cat).all()
        if not cases:
            continue
        case_ids = [c.id for c in cases]
        outcomes = db.query(Outcome).filter(Outcome.case_id.in_(case_ids)).all()
        total_amount = sum(c.amount for c in cases)
        recovered_amount = sum(o.recovered_amount for o in outcomes)
        recovered_cases = sum(1 for o in outcomes if o.recovered_amount > 0)
        rate = (recovered_cases / len(cases) * 100) if cases else 0
        results.append(RecoveryByDiagnosis(
            diagnosis=cat,
            cases=len(cases),
            recovered=recovered_cases,
            total_amount=round(total_amount, 2),
            recovered_amount=round(recovered_amount, 2),
            recovery_rate=round(rate, 2),
        ))
    return results


def _get_failure_distribution(db: Session) -> List[FailureDistribution]:
    total = db.query(func.count(Case.id)).scalar() or 1
    results = db.query(Case.failure_code, func.count(Case.id)).group_by(Case.failure_code).all()
    return [
        FailureDistribution(
            failure_code=r[0].value if hasattr(r[0], "value") else r[0],
            count=r[1],
            percentage=round(r[1] / total * 100, 2),
        )
        for r in results
    ]


def _get_outcome_distribution(db: Session) -> List[OutcomeDistribution]:
    total = db.query(func.count(Outcome.id)).scalar() or 1
    results = db.query(Outcome.status, func.count(Outcome.id)).group_by(Outcome.status).all()
    return [
        OutcomeDistribution(
            status=r[0].value if hasattr(r[0], "value") else r[0],
            count=r[1],
            percentage=round(r[1] / total * 100, 2),
        )
        for r in results
    ]


def _get_ai_agreement_distribution(db: Session) -> List[AIAgreementDistribution]:
    total = db.query(func.count(Diagnosis.id)).scalar() or 1
    results = db.query(Diagnosis.convergence_status, func.count(Diagnosis.id)).group_by(Diagnosis.convergence_status).all()
    return [
        AIAgreementDistribution(
            convergence_status=r[0].value if hasattr(r[0], "value") else r[0],
            count=r[1],
            percentage=round(r[1] / total * 100, 2),
        )
        for r in results
    ]


def _get_recovered_revenue_over_time(db: Session) -> List[RecoveredRevenueOverTime]:
    outcomes = db.query(Outcome).filter(Outcome.recovered_amount > 0).order_by(Outcome.created_at).all()
    if not outcomes:
        return []

    from collections import defaultdict
    daily = defaultdict(lambda: {"amount": 0.0, "count": 0})
    for o in outcomes:
        day = o.created_at.strftime("%Y-%m-%d")
        daily[day]["amount"] += o.recovered_amount
        daily[day]["count"] += 1

    return [
        RecoveredRevenueOverTime(
            period=day,
            recovered_amount=round(data["amount"], 2),
            cases_count=data["count"],
        )
        for day, data in sorted(daily.items())
    ]