from typing import List, Dict, Any, Optional
from datetime import datetime

from sqlalchemy.orm import Session

from backend.app.models import (
    Case, QuorumVote, QuorumGate, QuorumVoteDecision, QuorumResult
)
from backend.app.quorum.voting import (
    run_quorum_verification,
    create_deterministic_quorum_scenario,
    QuorumVotingEngine,
    VerifierVote,
    QuorumOutcome,
)
from backend.app.events import AuditService, create_audit_service
from backend.app.utils.logging import get_logger
from backend.app.config import settings

logger = get_logger(__name__)


class QuorumGateService:
    def __init__(self, db: Session):
        self.db = db
        self.audit_service = create_audit_service(db)
        self.engine = QuorumVotingEngine(
            required_votes=settings.quorum_required_votes,
            total_verifiers=settings.quorum_total_verifiers,
        )

    def execute_quorum(
        self,
        case: Case,
        actions: List[str],
        correlation_id: str,
        scenario: Optional[str] = None,
    ) -> QuorumGate:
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
        self.db.add(gate)
        self.db.commit()
        self.db.refresh(gate)

        self.audit_service.log_quorum_started(
            case, action_str,
            settings.quorum_required_votes,
            settings.quorum_total_verifiers,
            correlation_id
        )

        logger.info(
            f"Starting quorum verification",
            extra={"case_id": case.id, "action": action_str, "gate_id": gate.id}
        )

        if scenario:
            outcome = create_deterministic_quorum_scenario(scenario, case, actions)
        else:
            outcome = run_quorum_verification(
                case, actions,
                required_votes=settings.quorum_required_votes,
                total_verifiers=settings.quorum_total_verifiers,
                ai_mode=settings.ai_mode,
            )

        vote_records = self.engine.create_vote_records(case.id, action_str, outcome)
        for record in vote_records:
            self.db.add(record)
            self.audit_service.log_quorum_vote(
                case, record.verifier_id,
                record.decision.value, record.confidence,
                record.reasoning, correlation_id
            )

        gate.safe_votes = outcome.safe_count
        gate.unsafe_votes = outcome.unsafe_count
        gate.abstain_votes = outcome.abstain_count
        gate.result = outcome.result
        gate.final_reasoning = outcome.final_reasoning
        gate.escalated_to_human = (outcome.result == QuorumResult.REJECTED)
        self.db.commit()

        self.audit_service.log_quorum_result(
            case, outcome.result.value,
            outcome.safe_count, settings.quorum_total_verifiers,
            outcome.final_reasoning, correlation_id
        )

        logger.info(
            f"Quorum completed",
            extra={
                "case_id": case.id,
                "gate_id": gate.id,
                "result": outcome.result.value,
                "safe_votes": outcome.safe_count,
                "total_verifiers": settings.quorum_total_verifiers,
            }
        )

        return gate

    def get_quorum_gate(self, case_id: str) -> Optional[QuorumGate]:
        return self.db.query(QuorumGate).filter(QuorumGate.case_id == case_id).first()

    def get_quorum_votes(self, case_id: str) -> List[QuorumVote]:
        return self.db.query(QuorumVote).filter(QuorumVote.case_id == case_id).all()


def create_quorum_gate_service(db: Session) -> QuorumGateService:
    return QuorumGateService(db)