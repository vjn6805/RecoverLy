from typing import List, Optional
from backend.app.models import Case, DiagnosisCategory, PolicyActionType
from backend.app.schemas.policy import StoppingRuleEvaluation


class StoppingRule:
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description

    def evaluate(self, case: Case, rule: "PolicyRule") -> StoppingRuleEvaluation:
        raise NotImplementedError


class MaxRetriesExceededRule(StoppingRule):
    def __init__(self):
        super().__init__("max_retries_exceeded", "Maximum retry attempts exceeded")

    def evaluate(self, case: Case, rule: "PolicyRule") -> StoppingRuleEvaluation:
        triggered = case.retry_count_so_far >= rule.max_retries
        reason = None
        if triggered:
            reason = f"Case has {case.retry_count_so_far} retries, max allowed: {rule.max_retries}"
        return StoppingRuleEvaluation(
            rule_name=self.name,
            triggered=triggered,
            reason=reason,
        )


class DoNotContactRule(StoppingRule):
    def __init__(self):
        super().__init__("do_not_contact", "Customer has opted out of contact")

    def evaluate(self, case: Case, rule: "PolicyRule") -> StoppingRuleEvaluation:
        payment_history = case.customer_payment_history or {}
        do_not_contact = payment_history.get("do_not_contact", False)
        triggered = do_not_contact and rule.max_contacts > 0
        reason = "Customer has do-not-contact flag set" if triggered else None
        return StoppingRuleEvaluation(
            rule_name=self.name,
            triggered=triggered,
            reason=reason,
        )


class RiskBlockRetryRule(StoppingRule):
    def __init__(self):
        super().__init__("risk_block_retry", "Risk-blocked cases cannot be retried")

    def evaluate(self, case: Case, rule: "PolicyRule") -> StoppingRuleEvaluation:
        is_risk_block = case.failure_code.value in ["risk_block", "fraud_suspected"]
        triggered = is_risk_block and case.retry_count_so_far > 0
        reason = "Risk-blocked cases cannot be retried after initial attempt" if triggered else None
        return StoppingRuleEvaluation(
            rule_name=self.name,
            triggered=triggered,
            reason=reason,
        )


class AmountThresholdQuorumRule(StoppingRule):
    def __init__(self):
        super().__init__("amount_threshold_quorum", "High-value actions require quorum approval")

    def evaluate(self, case: Case, rule: "PolicyRule") -> StoppingRuleEvaluation:
        if rule.amount_threshold is None:
            return StoppingRuleEvaluation(rule_name=self.name, triggered=False)

        triggered = case.amount > rule.amount_threshold and rule.requires_quorum
        reason = None
        if triggered:
            reason = f"Amount ₹{case.amount:,.2f} exceeds threshold ₹{rule.amount_threshold:,.2f}, quorum required"
        return StoppingRuleEvaluation(
            rule_name=self.name,
            triggered=triggered,
            reason=reason,
        )


class ContactLimitRule(StoppingRule):
    def __init__(self):
        super().__init__("contact_limit", "Maximum customer contact attempts exceeded")

    def evaluate(self, case: Case, rule: "PolicyRule") -> StoppingRuleEvaluation:
        contacts_made = case.customer_payment_history.get("contacts_made", 0) if case.customer_payment_history else 0
        triggered = contacts_made >= rule.max_contacts and rule.max_contacts > 0
        reason = None
        if triggered:
            reason = f"Customer contacted {contacts_made} times, max allowed: {rule.max_contacts}"
        return StoppingRuleEvaluation(
            rule_name=self.name,
            triggered=triggered,
            reason=reason,
        )


class CooldownWindowRule(StoppingRule):
    def __init__(self):
        super().__init__("cooldown_window", "Cooldown period not yet elapsed")

    def evaluate(self, case: Case, rule: "PolicyRule") -> StoppingRuleEvaluation:
        # In a real implementation, this would check the last action timestamp
        # For now, we'll assume cooldown is respected by the scheduler
        return StoppingRuleEvaluation(
            rule_name=self.name,
            triggered=False,
            reason=None,
        )


STOPPING_RULES: List[StoppingRule] = [
    MaxRetriesExceededRule(),
    DoNotContactRule(),
    RiskBlockRetryRule(),
    AmountThresholdQuorumRule(),
    ContactLimitRule(),
    CooldownWindowRule(),
]


def evaluate_all_stopping_rules(case: Case, rule: "PolicyRule") -> List[StoppingRuleEvaluation]:
    return [sr.evaluate(case, rule) for sr in STOPPING_RULES]


def get_triggered_rules(evaluations: List[StoppingRuleEvaluation]) -> List[str]:
    return [e.rule_name for e in evaluations if e.triggered]