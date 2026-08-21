from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum
from datetime import datetime

from backend.app.models import QuorumVoteDecision, QuorumResult, QuorumVote, QuorumGate
from backend.app.utils.ids import generate_quorum_vote_id, generate_quorum_gate_id
from backend.app.utils.logging import get_logger
from backend.app.config import settings

logger = get_logger(__name__)


@dataclass
class VerifierVote:
    verifier_id: int
    decision: QuorumVoteDecision
    confidence: float
    reasoning: str
    concerns: List[str]
    raw_response: Optional[Dict[str, Any]] = None
    processing_time_ms: Optional[int] = None
    error: Optional[str] = None


@dataclass
class QuorumOutcome:
    gate: QuorumGate
    votes: List[VerifierVote]
    safe_count: int
    unsafe_count: int
    abstain_count: int
    result: QuorumResult
    final_reasoning: str


class QuorumVotingEngine:
    def __init__(
        self,
        required_votes: int = None,
        total_verifiers: int = None,
    ):
        self.required_votes = required_votes or settings.quorum_required_votes
        self.total_verifiers = total_verifiers or settings.quorum_total_verifiers

    def evaluate_votes(self, votes: List[VerifierVote]) -> QuorumOutcome:
        safe_count = sum(1 for v in votes if v.decision == QuorumVoteDecision.SAFE)
        unsafe_count = sum(1 for v in votes if v.decision == QuorumVoteDecision.UNSAFE)
        abstain_count = sum(1 for v in votes if v.decision == QuorumVoteDecision.ABSTAIN)

        if safe_count >= self.required_votes:
            result = QuorumResult.APPROVED
            final_reasoning = f"Quorum achieved: {safe_count}/{self.total_verifiers} verifiers approved"
        else:
            result = QuorumResult.REJECTED
            final_reasoning = f"Quorum failed: only {safe_count}/{self.total_verifiers} verifiers approved"

        gate = QuorumGate(
            id=generate_quorum_gate_id(),
            case_id="",
            action_being_verified="",
            required_votes=self.required_votes,
            total_verifiers=self.total_verifiers,
            safe_votes=safe_count,
            unsafe_votes=unsafe_count,
            abstain_votes=abstain_count,
            result=result,
            final_reasoning=final_reasoning,
            escalated_to_human=(result == QuorumResult.REJECTED),
        )

        return QuorumOutcome(
            gate=gate,
            votes=votes,
            safe_count=safe_count,
            unsafe_count=unsafe_count,
            abstain_count=abstain_count,
            result=result,
            final_reasoning=final_reasoning,
        )

    def create_vote_records(self, case_id: str, action: str, outcome: QuorumOutcome) -> List[QuorumVote]:
        records = []
        for vote in outcome.votes:
            record = QuorumVote(
                id=generate_quorum_vote_id(),
                case_id=case_id,
                verifier_id=vote.verifier_id,
                action_being_verified=action,
                decision=vote.decision,
                confidence=vote.confidence,
                reasoning=vote.reasoning,
                concerns=vote.concerns,
                raw_response=vote.raw_response,
                processing_time_ms=vote.processing_time_ms,
                error=vote.error,
            )
            records.append(record)
        return records


class MockQuorumVerifier:
    def __init__(self):
        self.call_count = 0

    def verify(
        self,
        case: Any,
        actions: List[str],
        verifier_id: int,
    ) -> VerifierVote:
        self.call_count += 1

        category = case.failure_code.value if hasattr(case.failure_code, 'value') else str(case.failure_code)
        amount = case.amount

        if category in ["risk_block", "fraud_suspected"]:
            if verifier_id == 1:
                return VerifierVote(
                    verifier_id=verifier_id,
                    decision=QuorumVoteDecision.UNSAFE,
                    confidence=0.9,
                    reasoning="High-risk action, needs human review",
                    concerns=["fraud_risk", "compliance"],
                )
            elif verifier_id == 2:
                return VerifierVote(
                    verifier_id=verifier_id,
                    decision=QuorumVoteDecision.UNSAFE,
                    confidence=0.85,
                    reasoning="Cannot auto-approve risk-blocked payment",
                    concerns=["compliance"],
                )
            else:
                return VerifierVote(
                    verifier_id=verifier_id,
                    decision=QuorumVoteDecision.ABSTAIN,
                    confidence=0.5,
                    reasoning="Insufficient context for high-risk decision",
                    concerns=["needs_human"],
                )

        if category == "do_not_honor" and amount > 5000:
            if verifier_id <= 2:
                return VerifierVote(
                    verifier_id=verifier_id,
                    decision=QuorumVoteDecision.SAFE,
                    confidence=0.75,
                    reasoning="Alternative method offered, customer contact limited",
                    concerns=[],
                )
            else:
                return VerifierVote(
                    verifier_id=verifier_id,
                    decision=QuorumVoteDecision.UNSAFE,
                    confidence=0.7,
                    reasoning="High value do_not_honor needs review",
                    concerns=["high_value"],
                )

        if "retry" in str(actions).lower() and category in ["issuer_down", "processing_error", "network_timeout"]:
            return VerifierVote(
                verifier_id=verifier_id,
                decision=QuorumVoteDecision.SAFE,
                confidence=0.9,
                reasoning="Safe retry for transient failure",
                concerns=[],
            )

        if category == "overdue_receivable" and amount > 10000:
            if verifier_id == 1:
                return VerifierVote(
                    verifier_id=verifier_id,
                    decision=QuorumVoteDecision.SAFE,
                    confidence=0.8,
                    reasoning="Promise-to-pay sequence is standard recovery",
                    concerns=[],
                )
            elif verifier_id == 2:
                return VerifierVote(
                    verifier_id=verifier_id,
                    decision=QuorumVoteDecision.SAFE,
                    confidence=0.75,
                    reasoning="Controlled contact sequence within limits",
                    concerns=[],
                )
            else:
                return VerifierVote(
                    verifier_id=verifier_id,
                    decision=QuorumVoteDecision.ABSTAIN,
                    confidence=0.5,
                    reasoning="Need more context on customer history",
                    concerns=["customer_history"],
                )

        return VerifierVote(
            verifier_id=verifier_id,
            decision=QuorumVoteDecision.SAFE,
            confidence=0.8,
            reasoning="Action appears safe for this category",
            concerns=[],
        )


class LiveQuorumVerifier:
    def __init__(self):
        pass

    def verify(
        self,
        case: Any,
        actions: List[str],
        verifier_id: int,
    ) -> VerifierVote:
        from backend.app.agents.client import call_claude_quorum
        decision, confidence, reasoning, concerns = call_claude_quorum(case, actions, verifier_id)
        return VerifierVote(
            verifier_id=verifier_id,
            decision=decision,
            confidence=confidence,
            reasoning=reasoning,
            concerns=concerns,
        )


def run_quorum_verification(
    case: Any,
    actions: List[str],
    required_votes: int = None,
    total_verifiers: int = None,
    ai_mode: str = "mock",
) -> QuorumOutcome:
    engine = QuorumVotingEngine(required_votes, total_verifiers)

    if ai_mode == "mock":
        verifier = MockQuorumVerifier()
    else:
        verifier = LiveQuorumVerifier()

    votes = []
    for verifier_id in range(1, engine.total_verifiers + 1):
        vote = verifier.verify(case, actions, verifier_id)
        votes.append(vote)

    outcome = engine.evaluate_votes(votes)
    return outcome


def create_deterministic_quorum_scenario(
    scenario: str,
    case: Any,
    actions: List[str],
) -> QuorumOutcome:
    engine = QuorumVotingEngine()

    if scenario == "3_3_approve":
        votes = [
            VerifierVote(1, QuorumVoteDecision.SAFE, 0.9, "Approved", []),
            VerifierVote(2, QuorumVoteDecision.SAFE, 0.85, "Approved", []),
            VerifierVote(3, QuorumVoteDecision.SAFE, 0.8, "Approved", []),
        ]
    elif scenario == "2_3_approve":
        votes = [
            VerifierVote(1, QuorumVoteDecision.SAFE, 0.9, "Approved", []),
            VerifierVote(2, QuorumVoteDecision.SAFE, 0.85, "Approved", []),
            VerifierVote(3, QuorumVoteDecision.UNSAFE, 0.7, "Rejected - concerns", ["risk"]),
        ]
    elif scenario == "1_3_approve":
        votes = [
            VerifierVote(1, QuorumVoteDecision.SAFE, 0.7, "Approved", []),
            VerifierVote(2, QuorumVoteDecision.UNSAFE, 0.8, "Rejected", ["risk"]),
            VerifierVote(3, QuorumVoteDecision.UNSAFE, 0.75, "Rejected", ["compliance"]),
        ]
    elif scenario == "0_3_approve":
        votes = [
            VerifierVote(1, QuorumVoteDecision.UNSAFE, 0.9, "Rejected", ["risk"]),
            VerifierVote(2, QuorumVoteDecision.UNSAFE, 0.85, "Rejected", ["compliance"]),
            VerifierVote(3, QuorumVoteDecision.UNSAFE, 0.8, "Rejected", ["fraud_risk"]),
        ]
    elif scenario == "2_1_abstain":
        votes = [
            VerifierVote(1, QuorumVoteDecision.SAFE, 0.8, "Approved", []),
            VerifierVote(2, QuorumVoteDecision.SAFE, 0.75, "Approved", []),
            VerifierVote(3, QuorumVoteDecision.ABSTAIN, 0.5, "Abstained", ["needs_human"]),
        ]
    elif scenario == "1_2_abstain":
        votes = [
            VerifierVote(1, QuorumVoteDecision.SAFE, 0.7, "Approved", []),
            VerifierVote(2, QuorumVoteDecision.ABSTAIN, 0.5, "Abstained", ["insufficient_context"]),
            VerifierVote(3, QuorumVoteDecision.ABSTAIN, 0.4, "Abstained", ["insufficient_context"]),
        ]
    else:
        raise ValueError(f"Unknown scenario: {scenario}")

    return engine.evaluate_votes(votes)