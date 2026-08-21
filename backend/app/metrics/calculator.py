from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func, case, and_, or_
from collections import defaultdict

from backend.app.models import (
    Case, Diagnosis, PolicyDecision, QuorumGate, QuorumVote,
    SagaExecution, Outcome, Event, EventType, ConvergenceStatus,
    PolicyDecisionStatus, QuorumResult, OutcomeStatus, DiagnosisCategory,
    CaseStatus, SagaState
)


class MetricsCalculator:
    def __init__(self, db: Session):
        self.db = db

    def calculate_overall_metrics(self) -> Dict[str, Any]:
        total_cases = self.db.query(func.count(Case.id)).scalar() or 0

        total_failed_amount = self.db.query(func.coalesce(func.sum(Case.amount), 0)).scalar() or 0

        outcomes = self.db.query(Outcome).all()
        recovered_outcomes = [o for o in outcomes if o.status == OutcomeStatus.RECOVERED]
        partial_outcomes = [o for o in outcomes if o.status == OutcomeStatus.PARTIALLY_RECOVERED]

        total_recovered_amount = sum(o.recovered_amount for o in recovered_outcomes)
        total_recovered_amount += sum(o.recovered_amount for o in partial_outcomes)

        recovery_rate = (total_recovered_amount / total_failed_amount * 100) if total_failed_amount > 0 else 0

        diagnoses = self.db.query(Diagnosis).all()
        correct_diagnoses = 0
        for d in diagnoses:
            gt = d.case.ground_truth_diagnosis
            if gt and gt.lower() == d.category.lower():
                correct_diagnoses += 1
        diagnosis_accuracy = (correct_diagnoses / len(diagnoses) * 100) if diagnoses else 0

        auto_resolved = self.db.query(func.count(Case.id)).filter(
            Case.status.in_([CaseStatus.COMPLETED, CaseStatus.STOPPED])
        ).scalar() or 0

        human_escalations = self.db.query(func.count(Case.id)).filter(
            Case.status.in_([CaseStatus.ESCALATED, CaseStatus.NEEDS_REVIEW, CaseStatus.QUORUM_REJECTED])
        ).scalar() or 0

        policy_stopped = self.db.query(func.count(PolicyDecision.id)).filter(
            PolicyDecision.status == PolicyDecisionStatus.STOPPED
        ).scalar() or 0

        quorum_gates = self.db.query(QuorumGate).all()
        quorum_approved = sum(1 for g in quorum_gates if g.result == QuorumResult.APPROVED)
        quorum_rejected = sum(1 for g in quorum_gates if g.result == QuorumResult.REJECTED)
        quorum_approval_rate = (quorum_approved / len(quorum_gates) * 100) if quorum_gates else 0

        disagreement_count = self.db.query(func.count(Diagnosis.id)).filter(
            Diagnosis.convergence_status == ConvergenceStatus.DISAGREED
        ).scalar() or 0

        human_review_count = self.db.query(func.count(Case.id)).filter(
            Case.status == CaseStatus.NEEDS_REVIEW
        ).scalar() or 0

        avg_recovery = total_recovered_amount / (len(recovered_outcomes) + len(partial_outcomes)) if (recovered_outcomes or partial_outcomes) else 0

        return {
            "total_cases": total_cases,
            "total_failed_amount": float(total_failed_amount),
            "total_recovered_amount": float(total_recovered_amount),
            "recovery_rate": round(recovery_rate, 2),
            "diagnosis_accuracy": round(diagnosis_accuracy, 2),
            "auto_resolved_count": auto_resolved,
            "human_escalation_count": human_escalations,
            "policy_stopped_count": policy_stopped,
            "quorum_approval_rate": round(quorum_approval_rate, 2),
            "quorum_rejection_count": quorum_rejected,
            "disagreement_count": disagreement_count,
            "human_review_count": human_review_count,
            "average_recovery_amount": round(avg_recovery, 2),
        }

    def calculate_recovery_by_diagnosis(self) -> Dict[str, Dict[str, Any]]:
        results = defaultdict(lambda: {"count": 0, "recovered": 0.0, "recovery_rate": 0.0})

        cases = self.db.query(Case).join(Diagnosis).all()
        for c in cases:
            diag = c.diagnosis
            if diag:
                cat = diag.category
                results[cat]["count"] += 1
                if c.outcome and c.outcome.recovered_amount > 0:
                    results[cat]["recovered"] += c.outcome.recovered_amount

        for cat, data in results.items():
            cat_cases = self.db.query(Case).join(Diagnosis).filter(Diagnosis.category == cat).all()
            cat_total = sum(c.amount for c in cat_cases)
            data["recovery_rate"] = round(data["recovered"] / cat_total * 100, 2) if cat_total > 0 else 0

        return dict(results)

    def calculate_recovery_by_payment_method(self) -> Dict[str, Dict[str, Any]]:
        results = defaultdict(lambda: {"count": 0, "recovered": 0.0, "recovery_rate": 0.0})

        cases = self.db.query(Case).all()
        for c in cases:
            pm = c.payment_method
            results[pm]["count"] += 1
            if c.outcome and c.outcome.recovered_amount > 0:
                results[pm]["recovered"] += c.outcome.recovered_amount

        for pm, data in results.items():
            pm_cases = [c for c in cases if c.payment_method == pm]
            pm_total = sum(c.amount for c in pm_cases)
            data["recovery_rate"] = round(data["recovered"] / pm_total * 100, 2) if pm_total > 0 else 0

        return dict(results)

    def calculate_failure_distribution(self) -> Dict[str, int]:
        results = self.db.query(
            Case.failure_code, func.count(Case.id)
        ).group_by(Case.failure_code).all()
        return {fc.value: count for fc, count in results}

    def calculate_ai_agreement_distribution(self) -> Dict[str, int]:
        results = self.db.query(
            Diagnosis.convergence_status, func.count(Diagnosis.id)
        ).group_by(Diagnosis.convergence_status).all()
        return {cs.value: count for cs, count in results}

    def calculate_outcome_distribution(self) -> Dict[str, int]:
        results = self.db.query(
            Outcome.status, func.count(Outcome.id)
        ).group_by(Outcome.status).all()
        return {os.value: count for os, count in results}

    def calculate_recovered_revenue_timeline(self, days: int = 30) -> List[Dict[str, Any]]:
        cutoff = datetime.utcnow() - timedelta(days=days)

        outcomes = self.db.query(Outcome).filter(
            Outcome.created_at >= cutoff,
            Outcome.recovered_amount > 0
        ).order_by(Outcome.created_at).all()

        daily = defaultdict(float)
        for o in outcomes:
            day = o.created_at.date().isoformat()
            daily[day] += o.recovered_amount

        return [
            {"date": day, "recovered_amount": round(amount, 2)}
            for day, amount in sorted(daily.items())
        ]


def calculate_metrics(db: Session) -> Dict[str, Any]:
    calculator = MetricsCalculator(db)
    metrics = calculator.calculate_overall_metrics()
    metrics["recovery_by_diagnosis"] = calculator.calculate_recovery_by_diagnosis()
    metrics["recovery_by_payment_method"] = calculator.calculate_recovery_by_payment_method()
    metrics["failure_distribution"] = calculator.calculate_failure_distribution()
    metrics["ai_agreement_distribution"] = calculator.calculate_ai_agreement_distribution()
    metrics["outcome_distribution"] = calculator.calculate_outcome_distribution()
    metrics["recovered_revenue_timeline"] = calculator.calculate_recovered_revenue_timeline()
    return metrics