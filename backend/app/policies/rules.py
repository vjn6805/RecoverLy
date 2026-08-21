from typing import Dict, List, Optional
from backend.app.models import DiagnosisCategory, PolicyActionType
from backend.app.schemas.policy import PolicyRule


POLICY_REGISTRY: Dict[DiagnosisCategory, PolicyRule] = {
    DiagnosisCategory.INSUFFICIENT_FUNDS: PolicyRule(
        diagnosis_category=DiagnosisCategory.INSUFFICIENT_FUNDS,
        allowed_actions=[
            PolicyActionType.RETRY_WITH_DELAY,
            PolicyActionType.OFFER_ALTERNATIVE_METHOD,
        ],
        blocked_actions=[],
        max_retries=3,
        max_contacts=2,
        cooldown_hours=72,
        requires_quorum=False,
        amount_threshold=10000.0,
    ),
    DiagnosisCategory.ISSUER_DOWN: PolicyRule(
        diagnosis_category=DiagnosisCategory.ISSUER_DOWN,
        allowed_actions=[
            PolicyActionType.RETRY_PAYMENT,
        ],
        blocked_actions=[],
        max_retries=2,
        max_contacts=0,
        cooldown_hours=2,
        requires_quorum=False,
    ),
    DiagnosisCategory.RISK_BLOCK: PolicyRule(
        diagnosis_category=DiagnosisCategory.RISK_BLOCK,
        allowed_actions=[
            PolicyActionType.ESCALATE_TO_HUMAN,
        ],
        blocked_actions=[
            PolicyActionType.RETRY_PAYMENT,
            PolicyActionType.RETRY_WITH_DELAY,
            PolicyActionType.OFFER_ALTERNATIVE_METHOD,
            PolicyActionType.SEND_REMINDER,
            PolicyActionType.SEND_NUDGE,
        ],
        max_retries=0,
        max_contacts=0,
        cooldown_hours=0,
        requires_quorum=True,
        escalation_reason="Risk-blocked transactions require human review",
    ),
    DiagnosisCategory.USER_ABANDONED: PolicyRule(
        diagnosis_category=DiagnosisCategory.USER_ABANDONED,
        allowed_actions=[
            PolicyActionType.SEND_REMINDER,
            PolicyActionType.SEND_NUDGE,
        ],
        blocked_actions=[],
        max_retries=0,
        max_contacts=2,
        cooldown_hours=24,
        requires_quorum=False,
        amount_threshold=5000.0,
    ),
    DiagnosisCategory.CARD_EXPIRED: PolicyRule(
        diagnosis_category=DiagnosisCategory.CARD_EXPIRED,
        allowed_actions=[
            PolicyActionType.OFFER_ALTERNATIVE_METHOD,
            PolicyActionType.SEND_REMINDER,
        ],
        blocked_actions=[],
        max_retries=1,
        max_contacts=1,
        cooldown_hours=24,
        requires_quorum=False,
    ),
    DiagnosisCategory.INVALID_CARD: PolicyRule(
        diagnosis_category=DiagnosisCategory.INVALID_CARD,
        allowed_actions=[
            PolicyActionType.OFFER_ALTERNATIVE_METHOD,
            PolicyActionType.SEND_REMINDER,
        ],
        blocked_actions=[],
        max_retries=1,
        max_contacts=1,
        cooldown_hours=24,
        requires_quorum=False,
    ),
    DiagnosisCategory.DO_NOT_HONOR: PolicyRule(
        diagnosis_category=DiagnosisCategory.DO_NOT_HONOR,
        allowed_actions=[
            PolicyActionType.OFFER_ALTERNATIVE_METHOD,
            PolicyActionType.ESCALATE_TO_HUMAN,
        ],
        blocked_actions=[
            PolicyActionType.RETRY_PAYMENT,
            PolicyActionType.RETRY_WITH_DELAY,
        ],
        max_retries=0,
        max_contacts=1,
        cooldown_hours=48,
        requires_quorum=True,
        escalation_reason="Do not honor requires human review for high-value cases",
    ),
    DiagnosisCategory.PROCESSING_ERROR: PolicyRule(
        diagnosis_category=DiagnosisCategory.PROCESSING_ERROR,
        allowed_actions=[
            PolicyActionType.RETRY_PAYMENT,
        ],
        blocked_actions=[],
        max_retries=2,
        max_contacts=0,
        cooldown_hours=1,
        requires_quorum=False,
    ),
    DiagnosisCategory.NETWORK_TIMEOUT: PolicyRule(
        diagnosis_category=DiagnosisCategory.NETWORK_TIMEOUT,
        allowed_actions=[
            PolicyActionType.RETRY_PAYMENT,
        ],
        blocked_actions=[],
        max_retries=2,
        max_contacts=0,
        cooldown_hours=1,
        requires_quorum=False,
    ),
    DiagnosisCategory.FRAUD_SUSPECTED: PolicyRule(
        diagnosis_category=DiagnosisCategory.FRAUD_SUSPECTED,
        allowed_actions=[
            PolicyActionType.ESCALATE_TO_HUMAN,
        ],
        blocked_actions=[
            PolicyActionType.RETRY_PAYMENT,
            PolicyActionType.RETRY_WITH_DELAY,
            PolicyActionType.OFFER_ALTERNATIVE_METHOD,
            PolicyActionType.SEND_REMINDER,
            PolicyActionType.SEND_NUDGE,
        ],
        max_retries=0,
        max_contacts=0,
        cooldown_hours=0,
        requires_quorum=True,
        escalation_reason="Fraud-suspected transactions require human review",
    ),
    DiagnosisCategory.LIMIT_EXCEEDED: PolicyRule(
        diagnosis_category=DiagnosisCategory.LIMIT_EXCEEDED,
        allowed_actions=[
            PolicyActionType.OFFER_ALTERNATIVE_METHOD,
            PolicyActionType.SEND_REMINDER,
        ],
        blocked_actions=[],
        max_retries=1,
        max_contacts=1,
        cooldown_hours=24,
        requires_quorum=False,
        amount_threshold=10000.0,
    ),
    DiagnosisCategory.INVALID_MERCHANT: PolicyRule(
        diagnosis_category=DiagnosisCategory.INVALID_MERCHANT,
        allowed_actions=[
            PolicyActionType.ESCALATE_TO_HUMAN,
        ],
        blocked_actions=[],
        max_retries=0,
        max_contacts=0,
        cooldown_hours=0,
        requires_quorum=False,
        escalation_reason="Invalid merchant configuration requires manual intervention",
    ),
    DiagnosisCategory.CURRENCY_MISMATCH: PolicyRule(
        diagnosis_category=DiagnosisCategory.CURRENCY_MISMATCH,
        allowed_actions=[
            PolicyActionType.ESCALATE_TO_HUMAN,
        ],
        blocked_actions=[],
        max_retries=0,
        max_contacts=0,
        cooldown_hours=0,
        requires_quorum=False,
        escalation_reason="Currency mismatch requires manual intervention",
    ),
    DiagnosisCategory.UNKNOWN: PolicyRule(
        diagnosis_category=DiagnosisCategory.UNKNOWN,
        allowed_actions=[
            PolicyActionType.ESCALATE_TO_HUMAN,
        ],
        blocked_actions=[],
        max_retries=0,
        max_contacts=0,
        cooldown_hours=0,
        requires_quorum=False,
        escalation_reason="Unknown failure category requires human review",
    ),
    DiagnosisCategory.NEEDS_REVIEW: PolicyRule(
        diagnosis_category=DiagnosisCategory.NEEDS_REVIEW,
        allowed_actions=[
            PolicyActionType.ESCALATE_TO_HUMAN,
        ],
        blocked_actions=[],
        max_retries=0,
        max_contacts=0,
        cooldown_hours=0,
        requires_quorum=False,
        escalation_reason="Case marked for human review by controller",
    ),
}


def get_policy_rule(category: DiagnosisCategory) -> PolicyRule:
    return POLICY_REGISTRY.get(category, POLICY_REGISTRY[DiagnosisCategory.UNKNOWN])


def get_all_categories() -> List[DiagnosisCategory]:
    return list(POLICY_REGISTRY.keys())


def validate_policy_rule(rule: PolicyRule) -> List[str]:
    errors = []
    if rule.max_retries < 0:
        errors.append("max_retries cannot be negative")
    if rule.max_contacts < 0:
        errors.append("max_contacts cannot be negative")
    if rule.cooldown_hours < 0:
        errors.append("cooldown_hours cannot be negative")
    if not rule.allowed_actions and rule.status != "stopped":
        errors.append("At least one action must be allowed or status must be stopped")
    return errors