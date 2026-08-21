from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from backend.app.models import DiagnosisCategory


@dataclass
class ActionProbability:
    action: str
    base_probability: float
    modifiers: Dict[str, float] = field(default_factory=dict)


@dataclass
class FailureCategoryProbabilities:
    category: str
    actions: Dict[str, ActionProbability] = field(default_factory=dict)

    def get_probability(self, action: str, context: Dict[str, Any] = None) -> float:
        if action not in self.actions:
            return 0.1

        prob = self.actions[action].base_probability
        context = context or {}

        for modifier_key, modifier_value in self.actions[action].modifiers.items():
            if modifier_key in context:
                prob *= context[modifier_key]

        return max(0.0, min(1.0, prob))


DEFAULT_PROBABILITIES = {
    DiagnosisCategory.INSUFFICIENT_FUNDS: FailureCategoryProbabilities(
        category="insufficient_funds",
        actions={
            "retry_with_delay": ActionProbability("retry_with_delay", 0.65, {
                "late_payments_gt_3": 0.7,
                "has_alt_method": 1.2,
            }),
            "retry_payment": ActionProbability("retry_payment", 0.45, {
                "late_payments_gt_3": 0.7,
            }),
            "offer_alternative_method": ActionProbability("offer_alternative_method", 0.55, {
                "has_alt_method": 1.1,
            }),
            "send_reminder": ActionProbability("send_reminder", 0.35, {
                "do_not_contact": 0.0,
            }),
        }
    ),
    DiagnosisCategory.ISSUER_DOWN: FailureCategoryProbabilities(
        category="issuer_down",
        actions={
            "retry_payment": ActionProbability("retry_payment", 0.95),
        }
    ),
    DiagnosisCategory.RISK_BLOCK: FailureCategoryProbabilities(
        category="risk_block",
        actions={
            "escalate_to_human": ActionProbability("escalate_to_human", 1.0),
        }
    ),
    DiagnosisCategory.USER_ABANDONED: FailureCategoryProbabilities(
        category="user_abandoned",
        actions={
            "send_reminder": ActionProbability("send_reminder", 0.6, {
                "do_not_contact": 0.0,
            }),
            "send_nudge": ActionProbability("send_nudge", 0.45, {
                "do_not_contact": 0.0,
            }),
        }
    ),
    DiagnosisCategory.CARD_EXPIRED: FailureCategoryProbabilities(
        category="card_expired",
        actions={
            "offer_alternative_method": ActionProbability("offer_alternative_method", 0.7),
            "send_reminder": ActionProbability("send_reminder", 0.4),
        }
    ),
    DiagnosisCategory.INVALID_CARD: FailureCategoryProbabilities(
        category="invalid_card",
        actions={
            "offer_alternative_method": ActionProbability("offer_alternative_method", 0.7),
            "send_reminder": ActionProbability("send_reminder", 0.4),
        }
    ),
    DiagnosisCategory.DO_NOT_HONOR: FailureCategoryProbabilities(
        category="do_not_honor",
        actions={
            "offer_alternative_method": ActionProbability("offer_alternative_method", 0.5),
            "escalate_to_human": ActionProbability("escalate_to_human", 1.0),
        }
    ),
    DiagnosisCategory.PROCESSING_ERROR: FailureCategoryProbabilities(
        category="processing_error",
        actions={
            "retry_payment": ActionProbability("retry_payment", 0.85),
        }
    ),
    DiagnosisCategory.NETWORK_TIMEOUT: FailureCategoryProbabilities(
        category="network_timeout",
        actions={
            "retry_payment": ActionProbability("retry_payment", 0.85),
        }
    ),
    DiagnosisCategory.FRAUD_SUSPECTED: FailureCategoryProbabilities(
        category="fraud_suspected",
        actions={
            "escalate_to_human": ActionProbability("escalate_to_human", 1.0),
        }
    ),
    DiagnosisCategory.LIMIT_EXCEEDED: FailureCategoryProbabilities(
        category="limit_exceeded",
        actions={
            "offer_alternative_method": ActionProbability("offer_alternative_method", 0.6),
            "send_reminder": ActionProbability("send_reminder", 0.4),
        }
    ),
}


def get_failure_probabilities(category: DiagnosisCategory) -> FailureCategoryProbabilities:
    return DEFAULT_PROBABILITIES.get(category, FailureCategoryProbabilities(category=category.value))


def build_context(case: Any) -> Dict[str, Any]:
    payment_history = case.customer_payment_history or {}
    risk_attrs = case.synthetic_risk_attributes or {}

    return {
        "late_payments_gt_3": 1.0 if payment_history.get("late_payments", 0) > 3 else 1.0,
        "has_alt_method": 1.0 if payment_history.get("has_alt_method", False) else 1.0,
        "do_not_contact": 0.0 if payment_history.get("do_not_contact", False) else 1.0,
        "amount": case.amount,
        "retry_count": case.retry_count_so_far,
        "risk_score": risk_attrs.get("ip_reputation_score", 0.5),
    }


def calculate_action_success_probability(
    case: Any,
    action: str,
    category: DiagnosisCategory
) -> float:
    probs = get_failure_probabilities(category)
    context = build_context(case)
    return probs.get_probability(action, context)