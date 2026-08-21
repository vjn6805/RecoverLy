from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_, desc
from collections import defaultdict

from backend.app.models import (
    Case, Diagnosis, PolicyDecision, QuorumGate, QuorumVote,
    Outcome, Event, EventType, OutcomeStatus, PolicyDecisionStatus,
    QuorumResult, ConvergenceStatus, CaseStatus, DiagnosisCategory
)


class MetricsAggregator:
    def __init__(self, db: Session):
        self.db = db

    def get_kpi_snapshot(self) -> Dict[str, Any]:
        total_cases = self.db.query(func.count(Case.id)).scalar() or 0
        total_amount = self.db.query(func.coalesce(func.sum(Case.amount), 0)).scalar() or 0

        recovered_outcomes = self.db.query(Outcome).filter(
            Outcome.status.in_([OutcomeStatus.RECOVERED, OutcomeStatus.PARTIALLY_RECOVERED])
        ).all()
        total_recovered = sum(o.recovered_amount for o in recovered_outcomes)

        recovery_rate = (total_recovered / total_amount * 100) if total_amount > 0 else 0

        diagnoses = self.db.query(Diagnosis).all()
        correct = sum(1 for d in diagnoses if d.case.ground_truth_diagnosis and
                      d.case.ground_truth_diagnosis.lower() == d.category.lower())
        diagnosis_accuracy = (correct / len(diagnoses) * 100) if diagnoses else 0

        auto_resolved = self.db.query(func.count(Case.id)).filter(
            Case.status == CaseStatus.COMPLETED
        ).scalar() or 0

        escalated = self.db.query(func.count(Case.id)).filter(
            Case.status.in_([CaseStatus.ESCALATED, CaseStatus.NEEDS_REVIEW, CaseStatus.QUORUM_REJECTED])
        ).scalar() or 0

        return {
            "total_failed_payments": total_cases,
            "total_failed_amount": float(total_amount),
            "total_recovered": float(total_recovered),
            "recovery_rate": round(recovery_rate, 2),
            "diagnosis_accuracy": round(diagnosis_accuracy, 2),
            "auto_resolved": auto_resolved,
            "human_escalations": escalated,
        }

    def get_recent_activity(self, limit: int = 20) -> List[Dict[str, Any]]:
        events = self.db.query(Event).order_by(desc(Event.timestamp)).limit(limit).all()
        return [
            {
                "id": e.id,
                "case_id": e.case_id,
                "event_type": e.event_type.value,
                "actor": e.actor.value,
                "timestamp": e.timestamp.isoformat(),
                "summary": self._summarize_event(e),
            }
            for e in events
        ]

    def _summarize_event(self, event: Event) -> str:
        payload = event.payload or {}
        summaries = {
            EventType.DIAGNOSIS_COMMITTED: f"Diagnosis: {payload.get('category', 'N/A')}",
            EventType.POLICY_APPROVED: f"Policy approved: {', '.join(payload.get('actions', []))}",
            EventType.POLICY_STOPPED: f"Policy stopped: {', '.join(payload.get('rules', []))}",
            EventType.QUORUM_APPROVED: "Quorum approved",
            EventType.QUORUM_REJECTED: "Quorum rejected",
            EventType.SAGA_COMPLETED: "Recovery completed",
            EventType.SAGA_STOPPED: "Recovery stopped",
            EventType.RECOVERY_SUCCEEDED: f"Recovered: {payload.get('amount', 0)}",
            EventType.HUMAN_REVIEW_REQUESTED: f"Human review: {payload.get('reason', 'N/A')}",
            EventType.BATCH_COMPLETED: f"Batch completed: {payload.get('processed_cases', 0)} cases",
        }
        return summaries.get(event.event_type, event.event_type.value)

    def get_case_feed(self, limit: int = 20) -> List[Dict[str, Any]]:
        cases = self.db.query(Case).order_by(desc(Case.created_at)).limit(limit).all()
        return [
            {
                "case_id": c.id,
                "transaction_id": c.transaction_id,
                "amount": c.amount,
                "failure_code": c.failure_code.value,
                "case_type": c.case_type.value,
                "status": c.status.value,
                "diagnosis": c.diagnosis.category if c.diagnosis else None,
                "recovery_status": c.outcome.status.value if c.outcome else None,
                "recovered_amount": c.outcome.recovered_amount if c.outcome else 0.0,
                "timestamp": c.timestamp.isoformat(),
            }
            for c in cases
        ]

    def get_detailed_breakdowns(self) -> Dict[str, Any]:
        return {
            "recovery_by_diagnosis": self._recovery_by_diagnosis(),
            "recovery_by_payment_method": self._recovery_by_payment_method(),
            "failure_distribution": self._failure_distribution(),
            "ai_agreement": self._ai_agreement(),
            "outcome_distribution": self._outcome_distribution(),
            "quorum_details": self._quorum_details(),
            "policy_details": self._policy_details(),
        }

    def _recovery_by_diagnosis(self) -> Dict[str, Any]:
        results = defaultdict(lambda: {"cases": 0, "recovered": 0.0, "total_amount": 0.0})

        cases = self.db.query(Case).join(Diagnosis).all()
        for c in cases:
            if c.diagnosis:
                cat = c.diagnosis.category
                results[cat]["cases"] += 1
                results[cat]["total_amount"] += c.amount
                if c.outcome and c.outcome.recovered_amount > 0:
                    results[cat]["recovered"] += c.outcome.recovered_amount

        for cat, data in results.items():
            data["recovery_rate"] = round(data["recovered"] / data["total_amount"] * 100, 2) if data["total_amount"] > 0 else 0

        return dict(results)

    def _recovery_by_payment_method(self) -> Dict[str, Any]:
        results = defaultdict(lambda: {"cases": 0, "recovered": 0.0, "total_amount": 0.0})

        cases = self.db.query(Case).all()
        for c in cases:
            pm = c.payment_method
            results[pm]["cases"] += 1
            results[pm]["total_amount"] += c.amount
            if c.outcome and c.outcome.recovered_amount > 0:
                results[pm]["recovered"] += c.outcome.recovered_amount

        for pm, data in results.items():
            data["recovery_rate"] = round(data["recovered"] / data["total_amount"] * 100, 2) if data["total_amount"] > 0 else 0

        return dict(results)

    def _failure_distribution(self) -> Dict[str, int]:
        results = self.db.query(
            Case.failure_code, func.count(Case.id)
        ).group_by(Case.failure_code).all()
        return {fc.value: count for fc, count in results}

    def _ai_agreement(self) -> Dict[str, int]:
        results = self.db.query(
            Diagnosis.convergence_status, func.count(Diagnosis.id)
        ).group_by(Diagnosis.convergence_status).all()
        return {cs.value: count for cs, count in results}

    def _outcome_distribution(self) -> Dict[str, int]:
        results = self.db.query(
            Outcome.status, func.count(Outcome.id)
        ).group_by(Outcome.status).all()
        return {os.value: count for os, count in results}

    def _quorum_details(self) -> Dict[str, Any]:
        gates = self.db.query(QuorumGate).all()
        votes = self.db.query(QuorumVote).all()

        return {
            "total_gates": len(gates),
            "approved": sum(1 for g in gates if g.result == QuorumResult.APPROVED),
            "rejected": sum(1 for g in gates if g.result == QuorumResult.REJECTED),
            "pending": sum(1 for g in gates if g.result == QuorumResult.PENDING),
            "total_votes": len(votes),
            "safe_votes": sum(1 for v in votes if v.decision.value == "safe"),
            "unsafe_votes": sum(1 for v in votes if v.decision.value == "unsafe"),
            "abstain_votes": sum(1 for v in votes if v.decision.value == "abstain"),
        }

    def _policy_details(self) -> Dict[str, Any]:
        policies = self.db.query(PolicyDecision).all()
        return {
            "total": len(policies),
            "approved": sum(1 for p in policies if p.status == PolicyDecisionStatus.APPROVED),
            "stopped": sum(1 for p in policies if p.status == PolicyDecisionStatus.STOPPED),
            "escalated": sum(1 for p in policies if p.status == PolicyDecisionStatus.ESCALATED),
            "rejected": sum(1 for p in policies if p.status == PolicyDecisionStatus.REJECTED),
            "quorum_required": sum(1 for p in policies if p.requires_quorum),
        }


def aggregate_metrics(db: Session) -> Dict[str, Any]:
    aggregator = MetricsAggregator(db)
    return {
        "kpi": aggregator.get_kpi_snapshot(),
        "recent_activity": aggregator.get_recent_activity(),
        "case_feed": aggregator.get_case_feed(),
        "breakdowns": aggregator.get_detailed_breakdowns(),
    }