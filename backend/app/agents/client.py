import json
import os
from typing import Tuple, Optional, List, Dict, Any
from openai import OpenAI, APITimeoutError, APIError, RateLimitError

from backend.app.config import settings
from backend.app.models import Case, AgentType
from backend.app.utils.logging import get_logger

logger = get_logger(__name__)

_groq_client: Optional[OpenAI] = None
_gemini_client: Optional[OpenAI] = None


def _get_groq_client() -> Optional[OpenAI]:
    global _groq_client
    if _groq_client is None and settings.groq_api_key:
        _groq_client = OpenAI(
            api_key=settings.groq_api_key,
            base_url=settings.groq_base_url,
            timeout=settings.groq_timeout_seconds,
            max_retries=settings.groq_max_retries,
        )
    return _groq_client


def _get_gemini_client() -> Optional[OpenAI]:
    global _gemini_client
    if _gemini_client is None and settings.gemini_api_key:
        _gemini_client = OpenAI(
            api_key=settings.gemini_api_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            timeout=settings.gemini_timeout_seconds,
            max_retries=settings.gemini_max_retries,
        )
    return _gemini_client


def _get_client() -> Optional[OpenAI]:
    if settings.ai_provider == "groq":
        return _get_groq_client()
    elif settings.ai_provider == "gemini":
        return _get_gemini_client()
    return None


BANK_NETWORK_PROMPT = """You are a Bank/Network Signal Specialist Agent for payment recovery diagnosis.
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

Diagnosis categories: insufficient_funds, issuer_down, risk_block, user_abandoned, card_expired, invalid_card, do_not_honor, processing_error, network_timeout, fraud_suspected, limit_exceeded, invalid_merchant, currency_mismatch, unknown"""


CUSTOMER_BEHAVIOR_PROMPT = """You are a Customer Behavior Specialist Agent for payment recovery diagnosis.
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

Diagnosis categories: insufficient_funds, issuer_down, risk_block, user_abandoned, card_expired, invalid_card, do_not_honor, processing_error, network_timeout, fraud_suspected, limit_exceeded, invalid_merchant, currency_mismatch, unknown"""


UX_FUNNEL_PROMPT = """You are a UX/Funnel Specialist Agent for payment recovery diagnosis.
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

Diagnosis categories: insufficient_funds, issuer_down, risk_block, user_abandoned, card_expired, invalid_card, do_not_honor, processing_error, network_timeout, fraud_suspected, limit_exceeded, invalid_merchant, currency_mismatch, unknown"""


QUORUM_VERIFIER_PROMPT = """You are a Quorum Safety Verifier for payment recovery actions.
Evaluate whether a proposed recovery action is SAFE to execute automatically.

Consider:
- Risk level of the action (retry, contact customer, escalate, etc.)
- Compliance and regulatory constraints
- Customer protection (do-not-contact, opt-out)
- Fraud/aml implications
- Financial exposure

Return structured JSON only:
{
  "decision": "safe|unsafe|abstain",
  "confidence": 0.0-1.0,
  "reasoning": "detailed explanation",
  "concerns": ["concern1", "concern2"]
}"""


def _build_case_context(case: Case) -> str:
    return f"""
Case Details:
- Transaction ID: {case.transaction_id}
- Amount: {case.currency} {case.amount}
- Payment Method: {case.payment_method}
- Failure Code: {case.failure_code.value}
- Case Type: {case.case_type.value}
- Retry Count: {case.retry_count_so_far}
- Issuer Bank: {case.issuer_bank or 'Unknown'}
- Checkout Step: {case.checkout_step_where_it_failed or 'N/A'}
- Customer Payment History: {json.dumps(case.customer_payment_history or {})}
- Risk Attributes: {json.dumps(case.synthetic_risk_attributes or {})}
"""


def _get_model() -> str:
    if settings.ai_provider == "groq":
        return settings.groq_model
    elif settings.ai_provider == "gemini":
        return settings.gemini_model
    return ""


def call_claude_agent(case: Case, agent_type: AgentType) -> Tuple[str, float, str, Dict[str, Any], Optional[str]]:
    client = _get_client()
    if not client:
        return "unknown", 0.0, "No API key configured", {}, "No API key"

    prompts = {
        AgentType.BANK_NETWORK: BANK_NETWORK_PROMPT,
        AgentType.CUSTOMER_BEHAVIOR: CUSTOMER_BEHAVIOR_PROMPT,
        AgentType.UX_FUNNEL: UX_FUNNEL_PROMPT,
    }

    prompt = prompts[agent_type]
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

        hypothesis = parsed.get("hypothesis", "unknown")
        confidence = float(parsed.get("confidence", 0.0))
        reasoning = parsed.get("reasoning", "")
        evidence = parsed.get("evidence_summary", {})

        return hypothesis, confidence, reasoning, evidence, None

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse agent response", extra={"error": str(e), "content": content})
        return "unknown", 0.0, "Malformed JSON response", {}, f"JSON decode error: {e}"
    except APITimeoutError:
        return "unknown", 0.0, "API timeout", {}, "Timeout"
    except RateLimitError:
        return "unknown", 0.0, "Rate limit exceeded", {}, "Rate limited"
    except APIError as e:
        return "unknown", 0.0, f"API error: {e}", {}, f"API error: {e}"
    except Exception as e:
        logger.error(f"Unexpected error calling AI agent", extra={"error": str(e)})
        return "unknown", 0.0, f"Unexpected error: {e}", {}, f"Error: {e}"


def call_claude_quorum(case: Case, actions: List[str], verifier_id: int) -> Tuple[str, float, str, List[str]]:
    client = _get_client()
    if not client:
        return "abstain", 0.0, "No API key configured", ["No API key"]

    context = f"""
Case Details:
- Transaction ID: {case.transaction_id}
- Amount: {case.currency} {case.amount}
- Payment Method: {case.payment_method}
- Failure Code: {case.failure_code.value}
- Case Type: {case.case_type.value}
- Retry Count: {case.retry_count_so_far}
- Customer Payment History: {json.dumps(case.customer_payment_history or {})}
- Risk Attributes: {json.dumps(case.synthetic_risk_attributes or {})}

Proposed Actions: {', '.join(actions)}
Verifier ID: {verifier_id}
"""

    model = _get_model()

    try:
        response = client.chat.completions.create(
            model=model,
            max_tokens=1000,
            temperature=0.1,
            messages=[
                {"role": "system", "content": QUORUM_VERIFIER_PROMPT},
                {"role": "user", "content": context}
            ],
        )

        content = response.choices[0].message.content
        parsed = json.loads(content)

        decision = parsed.get("decision", "abstain")
        confidence = float(parsed.get("confidence", 0.0))
        reasoning = parsed.get("reasoning", "")
        concerns = parsed.get("concerns", [])

        return decision, confidence, reasoning, concerns

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse quorum response", extra={"error": str(e), "content": content})
        return "abstain", 0.0, "Malformed JSON response", [f"JSON decode error: {e}"]
    except APITimeoutError:
        return "abstain", 0.0, "API timeout", ["Timeout"]
    except RateLimitError:
        return "abstain", 0.0, "Rate limit exceeded", ["Rate limited"]
    except APIError as e:
        return "abstain", 0.0, f"API error: {e}", [f"API error: {e}"]
    except Exception as e:
        logger.error(f"Unexpected error calling AI quorum", extra={"error": str(e)})
        return "abstain", 0.0, f"Unexpected error: {e}", [f"Error: {e}"]