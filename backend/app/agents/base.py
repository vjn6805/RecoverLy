import time
import json
import asyncio
from abc import ABC, abstractmethod
from typing import Tuple, Dict, Any, Optional
from sqlalchemy.orm import Session

from backend.app.models import Case, AgentType, AgentAnalysis, DiagnosisCategory
from backend.app.schemas.agent import AgentResponse, SpecialistPromptConfig
from backend.app.agents.client import _get_client, _build_case_context, _get_model
from backend.app.config import settings
from backend.app.utils.logging import get_logger

logger = get_logger(__name__)


class BaseAgent(ABC):
    def __init__(self, agent_type: AgentType):
        self.agent_type = agent_type
        self.config = self._get_prompt_config()

    @abstractmethod
    def _get_prompt_config(self) -> SpecialistPromptConfig:
        pass

    def analyze(self, case: Case, db: Optional[Session] = None, correlation_id: Optional[str] = None) -> AgentAnalysis:
        start_time = time.time()
        error = None

        if settings.ai_mode == "mock":
            hypothesis, confidence, reasoning, evidence = self._mock_analyze(case)
        else:
            hypothesis, confidence, reasoning, evidence, error = self._live_analyze(case)

        processing_time = int((time.time() - start_time) * 1000)

        analysis = AgentAnalysis(
            case_id=case.id,
            agent_type=self.agent_type,
            hypothesis=hypothesis,
            confidence=confidence,
            reasoning=reasoning,
            evidence_summary=evidence,
            processing_time_ms=processing_time,
            error=error,
        )

        # Don't commit here - let the caller handle persistence
        # This avoids issues with concurrent async execution sharing the same session

        return analysis

    async def analyze_async(self, case: Case, db: Optional[Session] = None, correlation_id: Optional[str] = None) -> AgentAnalysis:
        return await asyncio.to_thread(self.analyze, case, db, correlation_id)

    @abstractmethod
    def _mock_analyze(self, case: Case) -> Tuple[DiagnosisCategory, float, str, Dict[str, Any]]:
        pass

    def _live_analyze(self, case: Case) -> Tuple[DiagnosisCategory, float, str, Dict[str, Any], Optional[str]]:
        client = _get_client()
        if not client:
            return DiagnosisCategory.UNKNOWN, 0.0, "No API key configured", {}, "No API key"

        prompt = self.config.system_prompt
        context = _build_case_context(case)
        model = _get_model()

        try:
            response = client.chat.completions.create(
                model=model,
                max_tokens=1000,
                temperature=0.1,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": context}
                ],
            )

            content = response.choices[0].message.content
            parsed = json.loads(content)

            hypothesis = DiagnosisCategory(parsed.get("hypothesis", "unknown"))
            confidence = float(parsed.get("confidence", 0.0))
            confidence = max(0.0, min(1.0, confidence))
            reasoning = parsed.get("reasoning", "")
            evidence = parsed.get("evidence_summary", {})

            return hypothesis, confidence, reasoning, evidence, None

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse agent response", extra={"error": str(e), "agent_type": self.agent_type.value})
            return DiagnosisCategory.UNKNOWN, 0.0, "Malformed JSON response", {}, f"JSON decode error: {e}"
        except Exception as e:
            logger.error(f"Unexpected error calling AI agent", extra={"error": str(e), "agent_type": self.agent_type.value})
            return DiagnosisCategory.UNKNOWN, 0.0, f"Unexpected error: {e}", {}, f"Error: {e}"


class BankNetworkAgent(BaseAgent):
    def _get_prompt_config(self) -> SpecialistPromptConfig:
        return SpecialistPromptConfig(
            agent_type=AgentType.BANK_NETWORK,
            system_prompt="""You are a Bank/Network Signal Specialist Agent for payment recovery diagnosis.
Analyze the failed payment from the perspective of bank signals, issuer responses, and network conditions.

Focus on:
- Issuer decline codes and their meanings
- Network availability and timeout patterns
- Bank-side risk/fraud signals
- Card validation issues (expired, invalid, limit exceeded)
- Do not honor and similar bank-initiated declines

Return structured JSON only:
{
  "hypothesis": "diagnosis_category",
  "confidence": 0.0-1.0,
  "reasoning": "detailed explanation",
  "evidence_summary": {"key": "value"}
}

Diagnosis categories: insufficient_funds, issuer_down, risk_block, user_abandoned, card_expired, invalid_card, do_not_honor, processing_error, network_timeout, fraud_suspected, limit_exceeded, invalid_merchant, currency_mismatch, unknown""",
            focus_areas=["issuer_decline_codes", "network_conditions", "bank_risk_signals", "card_validation"],
            diagnosis_categories=[
                DiagnosisCategory.INSUFFICIENT_FUNDS,
                DiagnosisCategory.ISSUER_DOWN,
                DiagnosisCategory.RISK_BLOCK,
                DiagnosisCategory.CARD_EXPIRED,
                DiagnosisCategory.INVALID_CARD,
                DiagnosisCategory.DO_NOT_HONOR,
                DiagnosisCategory.PROCESSING_ERROR,
                DiagnosisCategory.NETWORK_TIMEOUT,
                DiagnosisCategory.FRAUD_SUSPECTED,
                DiagnosisCategory.LIMIT_EXCEEDED,
                DiagnosisCategory.INVALID_MERCHANT,
                DiagnosisCategory.CURRENCY_MISMATCH,
            ],
        )

    def _mock_analyze(self, case: Case) -> Tuple[DiagnosisCategory, float, str, Dict[str, Any]]:
        failure_code = case.failure_code.value
        risk_attrs = case.synthetic_risk_attributes or {}

        if failure_code in ["insufficient_funds", "do_not_honor", "limit_exceeded"]:
            return DiagnosisCategory.INSUFFICIENT_FUNDS, 0.85, "Bank signals indicate insufficient funds or limit exceeded", {"failure_code": failure_code}
        elif failure_code in ["issuer_down", "network_timeout", "processing_error"]:
            return DiagnosisCategory.ISSUER_DOWN, 0.9, "Issuer/network issues detected", {"failure_code": failure_code}
        elif failure_code in ["risk_block", "fraud_suspected"]:
            return DiagnosisCategory.RISK_BLOCK, 0.8, "Risk system blocked transaction", {"velocity": risk_attrs.get("velocity_check")}
        elif failure_code in ["card_expired", "invalid_card"]:
            return DiagnosisCategory(failure_code), 0.95, "Card validation failed", {"failure_code": failure_code}
        else:
            return DiagnosisCategory.UNKNOWN, 0.4, "Unclear bank signal", {"failure_code": failure_code}


class CustomerBehaviorAgent(BaseAgent):
    def _get_prompt_config(self) -> SpecialistPromptConfig:
        return SpecialistPromptConfig(
            agent_type=AgentType.CUSTOMER_BEHAVIOR,
            system_prompt="""You are a Customer Behavior Specialist Agent for payment recovery diagnosis.
Analyze the failed payment from the perspective of customer payment history, patterns, and behavior.

Focus on:
- Customer's historical payment success/failure patterns
- Late payment frequency and average days late
- Preferred payment methods and alternatives
- Customer communication preferences (do-not-contact flags)
- Behavioral risk indicators

Return structured JSON only:
{
  "hypothesis": "diagnosis_category",
  "confidence": 0.0-1.0,
  "reasoning": "detailed explanation",
  "evidence_summary": {"key": "value"}
}

Diagnosis categories: insufficient_funds, issuer_down, risk_block, user_abandoned, card_expired, invalid_card, do_not_honor, processing_error, network_timeout, fraud_suspected, limit_exceeded, invalid_merchant, currency_mismatch, unknown""",
            focus_areas=["payment_history", "late_payment_patterns", "preferred_methods", "communication_preferences"],
            diagnosis_categories=[
                DiagnosisCategory.INSUFFICIENT_FUNDS,
                DiagnosisCategory.USER_ABANDONED,
                DiagnosisCategory.RISK_BLOCK,
                DiagnosisCategory.DO_NOT_HONOR,
                DiagnosisCategory.LIMIT_EXCEEDED,
            ],
        )

    def _mock_analyze(self, case: Case) -> Tuple[DiagnosisCategory, float, str, Dict[str, Any]]:
        failure_code = case.failure_code.value
        payment_history = case.customer_payment_history or {}
        risk_attrs = case.synthetic_risk_attributes or {}

        if failure_code == "user_abandoned" or case.case_type.value == "checkout_abandonment":
            return DiagnosisCategory.USER_ABANDONED, 0.9, "Customer abandoned checkout", {"step": case.checkout_step_where_it_failed}
        elif failure_code in ["insufficient_funds", "do_not_honor"]:
            late_payments = payment_history.get("late_payments", 0)
            if late_payments > 3:
                return DiagnosisCategory.INSUFFICIENT_FUNDS, 0.8, "Customer has history of late payments", {"late_payments": late_payments}
            return DiagnosisCategory.INSUFFICIENT_FUNDS, 0.7, "Likely temporary insufficient funds", {"late_payments": late_payments}
        elif failure_code in ["risk_block", "fraud_suspected"]:
            return DiagnosisCategory.RISK_BLOCK, 0.75, "Customer behavior flags risk", {"risk_attrs": risk_attrs}
        else:
            return DiagnosisCategory.UNKNOWN, 0.35, "Insufficient behavioral signals", {}


class UXFunnelAgent(BaseAgent):
    def _get_prompt_config(self) -> SpecialistPromptConfig:
        return SpecialistPromptConfig(
            agent_type=AgentType.UX_FUNNEL,
            system_prompt="""You are a UX/Funnel Specialist Agent for payment recovery diagnosis.
Analyze the failed payment from the perspective of checkout flow, user experience, and abandonment patterns.

Focus on:
- Checkout step where failure occurred
- User journey friction points
- Abandonment vs. decline differentiation
- Form validation and UX issues
- Mobile vs desktop patterns

Return structured JSON only:
{
  "hypothesis": "diagnosis_category",
  "confidence": 0.0-1.0,
  "reasoning": "detailed explanation",
  "evidence_summary": {"key": "value"}
}

Diagnosis categories: insufficient_funds, issuer_down, risk_block, user_abandoned, card_expired, invalid_card, do_not_honor, processing_error, network_timeout, fraud_suspected, limit_exceeded, invalid_merchant, currency_mismatch, unknown""",
            focus_areas=["checkout_step", "ux_friction", "abandonment_patterns", "form_validation"],
            diagnosis_categories=[
                DiagnosisCategory.USER_ABANDONED,
                DiagnosisCategory.PROCESSING_ERROR,
                DiagnosisCategory.NETWORK_TIMEOUT,
            ],
        )

    def _mock_analyze(self, case: Case) -> Tuple[DiagnosisCategory, float, str, Dict[str, Any]]:
        failure_code = case.failure_code.value

        if case.case_type.value == "checkout_abandonment" or failure_code == "user_abandoned":
            step = case.checkout_step_where_it_failed or "unknown"
            return DiagnosisCategory.USER_ABANDONED, 0.88, f"Abandonment at {step}", {"checkout_step": step}
        elif failure_code in ["processing_error", "network_timeout"]:
            return DiagnosisCategory.PROCESSING_ERROR, 0.7, "UX friction detected during payment", {"failure_code": failure_code}
        else:
            return DiagnosisCategory.UNKNOWN, 0.3, "No UX signals", {}


def get_agent(agent_type: AgentType) -> BaseAgent:
    agents = {
        AgentType.BANK_NETWORK: BankNetworkAgent,
        AgentType.CUSTOMER_BEHAVIOR: CustomerBehaviorAgent,
        AgentType.UX_FUNNEL: UXFunnelAgent,
    }
    agent_class = agents.get(agent_type)
    if not agent_class:
        raise ValueError(f"Unknown agent type: {agent_type}")
    return agent_class(agent_type)