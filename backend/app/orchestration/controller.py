from typing import List, Optional
from sqlalchemy.orm import Session

from backend.app.models import (
    Case, AgentAnalysis, Diagnosis, DiagnosisCategory, ConvergenceStatus,
    AgentType
)
from backend.app.agents.base import get_agent
from backend.app.utils.logging import get_logger

logger = get_logger(__name__)

QUORUM_REQUIRED_CATEGORIES = {
    DiagnosisCategory.RISK_BLOCK,
    DiagnosisCategory.FRAUD_SUSPECTED,
    DiagnosisCategory.DO_NOT_HONOR,
}


class Controller:
    def __init__(self, min_agreement: int = 2, min_confidence: float = 0.5):
        self.min_agreement = min_agreement
        self.min_confidence = min_confidence

    def converge(self, db: Session, case: Case, analyses: List[AgentAnalysis]) -> Diagnosis:
        hypotheses = [a.hypothesis for a in analyses]
        confidences = [a.confidence for a in analyses]
        agent_types = [a.agent_type.value for a in analyses]

        hypothesis_counts = {}
        for h in hypotheses:
            hypothesis_counts[h] = hypothesis_counts.get(h, 0) + 1

        max_count = max(hypothesis_counts.values())
        top_hypotheses = [h for h, c in hypothesis_counts.items() if c == max_count]

        def _get_hypothesis_value(h):
            return h.value if hasattr(h, 'value') else h

        if max_count >= self.min_agreement:
            final_hypothesis = top_hypotheses[0]
            matching_analyses = [a for a in analyses if a.hypothesis == final_hypothesis]
            avg_confidence = sum(a.confidence for a in matching_analyses) / len(matching_analyses)

            if avg_confidence >= self.min_confidence:
                convergence = ConvergenceStatus.AGREED if max_count == 3 else ConvergenceStatus.PARTIAL_AGREEMENT
                agreeing = [a.agent_type.value for a in matching_analyses]
                disagreeing = [a.agent_type.value for a in analyses if a.hypothesis != final_hypothesis]
                reasoning = f"{'All three' if max_count == 3 else f'{max_count}/3'} agents agreed on {_get_hypothesis_value(final_hypothesis)}"
                escalated = False
            else:
                convergence = ConvergenceStatus.INSUFFICIENT_CONFIDENCE
                final_hypothesis = DiagnosisCategory.NEEDS_REVIEW
                avg_confidence = sum(confidences) / len(confidences)
                agreeing = []
                disagreeing = agent_types
                reasoning = f"Agreement reached but confidence {avg_confidence:.2f} below threshold {self.min_confidence}"
                escalated = True
        else:
            convergence = ConvergenceStatus.DISAGREED
            final_hypothesis = DiagnosisCategory.NEEDS_REVIEW
            avg_confidence = sum(confidences) / len(confidences)
            agreeing = []
            disagreeing = agent_types
            reasoning = f"Disagreement: {', '.join([f'{a.agent_type.value}={_get_hypothesis_value(a.hypothesis)}' for a in analyses])}"
            escalated = True

        requires_quorum = _get_hypothesis_value(final_hypothesis) in [c.value for c in QUORUM_REQUIRED_CATEGORIES]

        diagnosis = Diagnosis(
            case_id=case.id,
            category=_get_hypothesis_value(final_hypothesis),
            confidence=avg_confidence,
            convergence_status=convergence,
            agreeing_agents=agreeing,
            disagreeing_agents=disagreeing,
            controller_reasoning=reasoning,
            requires_quorum=requires_quorum,
            escalated_to_human=escalated,
        )
        db.add(diagnosis)
        db.commit()
        db.refresh(diagnosis)

        logger.info(
            f"Controller converged diagnosis",
            extra={
                "case_id": case.id,
                "diagnosis": _get_hypothesis_value(final_hypothesis),
                "confidence": avg_confidence,
                "convergence": convergence.value,
                "escalated": escalated,
            }
        )

        return diagnosis


def run_controller(db: Session, case: Case, analyses: List[AgentAnalysis]) -> Diagnosis:
    controller = Controller()
    return controller.converge(db, case, analyses)