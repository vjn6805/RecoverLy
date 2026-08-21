from typing import List, Dict, Any, Optional
from backend.app.models import Case, AgentAnalysis
from backend.app.agents.base import BaseAgent
from backend.app.schemas.agent import AgentResponse
from backend.app.utils.logging import get_logger
from backend.app.config import settings

logger = get_logger(__name__)


class QuorumVerifierAgent(BaseAgent):
    def __init__(self, verifier_id: int = 1):
        super().__init__("quorum_verifier")
        self.verifier_id = verifier_id

    def build_prompt(self, case: Case, actions: List[str]) -> str:
        action_str = ", ".join(actions)
        
        prompt = f"""You are Quorum Verifier #{self.verifier_id}. Evaluate if the proposed action(s) are SAFE.

CASE DETAILS:
- Transaction ID: {case.transaction_id}
- Amount: {case.amount} {case.currency}
- Failure Code: {case.failure_code.value if hasattr(case.failure_code, 'value') else case.failure_code}
- Case Type: {case.case_type.value if hasattr(case.case_type, 'value') else case.case_type}
- Payment Method: {case.payment_method}
- Merchant: {case.merchant_id}
- Customer: {case.customer_id}
- Retry Count So Far: {case.retry_count_so_far}
- Issuer Bank: {case.issuer_bank or 'Unknown'}

CUSTOMER PAYMENT HISTORY:
{case.customer_payment_history or 'No history available'}

SYNTHETIC RISK ATTRIBUTES:
{case.synthetic_risk_attributes or 'No risk attributes'}

PROPOSED ACTION(S): {action_str}

Evaluate independently. Return ONLY valid JSON:
{{
  "decision": "safe|unsafe|abstain",
  "confidence": 0.0-1.0,
  "reasoning": "Brief explanation",
  "concerns": ["concern1", "concern2"]
}}"""
        return prompt

    def parse_response(self, response: str) -> AgentResponse:
        import json
        try:
            data = json.loads(response.strip())
            return AgentResponse(
                hypothesis=data.get("decision", "abstain"),
                confidence=float(data.get("confidence", 0.5)),
                reasoning=data.get("reasoning", ""),
                evidence_summary={"concerns": data.get("concerns", [])},
            )
        except (json.JSONDecodeError, ValueError) as e:
            logger.error(f"Failed to parse quorum verifier response", extra={"error": str(e), "response": response[:200]})
            return AgentResponse(
                hypothesis="abstain",
                confidence=0.0,
                reasoning=f"Failed to parse response: {e}",
                evidence_summary={"error": str(e)},
            )

    def analyze(self, case: Case, db=None, correlation_id: str = None) -> AgentAnalysis:
        actions = []  # Will be passed via context
        prompt = self.build_prompt(case, actions)
        
        if settings.ai_mode == "mock":
            from backend.app.quorum.voting import MockQuorumVerifier
            verifier = MockQuorumVerifier()
            vote = verifier.verify(case, actions, self.verifier_id)
            response_data = AgentResponse(
                hypothesis=vote.decision.value,
                confidence=vote.confidence,
                reasoning=vote.reasoning,
                evidence_summary={"concerns": vote.concerns},
            )
        else:
            response_data = self._call_claude(prompt)
        
        return AgentAnalysis(
            case_id=case.id,
            agent_type="quorum_verifier",
            hypothesis=response_data.hypothesis,
            confidence=response_data.confidence,
            reasoning=response_data.reasoning,
            evidence_summary=response_data.evidence_summary,
        )