from typing import Optional
from sqlalchemy.orm import Session

from backend.app.models import (
    Case, PolicyDecision, PolicyDecisionStatus, PolicyActionType, DiagnosisCategory
)
from backend.app.schemas.policy import (
    PolicyRule,
    PolicyEvaluationResult,
    StoppingRuleEvaluation,
)
from backend.app.policies.rules import get_policy_rule
from backend.app.policies.stopping_rules import evaluate_all_stopping_rules, get_triggered_rules
from backend.app.utils.logging import get_logger

logger = get_logger(__name__)


class PolicyEvaluator:
    def __init__(self):
        pass

    def evaluate(
        self,
        db: Session,
        case: Case,
        diagnosis_category: DiagnosisCategory,
    ) -> PolicyEvaluationResult:
        rule = get_policy_rule(diagnosis_category)

        evaluations = evaluate_all_stopping_rules(case, rule)
        triggered_rules = get_triggered_rules(evaluations)

        if triggered_rules:
            status = PolicyDecisionStatus.STOPPED
            allowed_actions = []
            blocked_actions = [a for a in rule.allowed_actions]
            escalation_reason = "; ".join(
                [e.reason for e in evaluations if e.triggered and e.reason]
            )
            requires_quorum = False
        else:
            status = PolicyDecisionStatus.APPROVED
            allowed_actions = rule.allowed_actions
            blocked_actions = []
            escalation_reason = None

            if rule.requires_quorum and rule.amount_threshold and case.amount > rule.amount_threshold:
                requires_quorum = True
            else:
                requires_quorum = rule.requires_quorum

        result = PolicyEvaluationResult(
            status=status,
            allowed_actions=allowed_actions,
            blocked_actions=blocked_actions,
            stopping_rules_triggered=triggered_rules,
            requires_quorum=requires_quorum,
            escalation_reason=escalation_reason,
            max_retries=rule.max_retries if not triggered_rules else None,
            max_contacts=rule.max_contacts if not triggered_rules else None,
            cooldown_hours=rule.cooldown_hours if not triggered_rules else None,
            amount_threshold=str(case.amount) if requires_quorum else None,
            rule_evaluations=evaluations,
        )

        logger.info(
            f"Policy evaluated",
            extra={
                "case_id": case.id,
                "diagnosis": diagnosis_category.value,
                "status": status.value,
                "allowed_actions": [a.value for a in allowed_actions],
                "triggered_rules": triggered_rules,
                "requires_quorum": requires_quorum,
            }
        )

        return result

    def create_policy_decision(
        self,
        db: Session,
        case: Case,
        diagnosis_category: DiagnosisCategory,
        evaluation: PolicyEvaluationResult,
    ) -> PolicyDecision:
        policy_decision = PolicyDecision(
            case_id=case.id,
            diagnosis_category=diagnosis_category.value,
            status=evaluation.status,
            allowed_actions=[a.value for a in evaluation.allowed_actions],
            blocked_actions=[a.value for a in evaluation.blocked_actions] if evaluation.blocked_actions else [],
            stopping_rules_triggered=evaluation.stopping_rules_triggered,
            requires_quorum=evaluation.requires_quorum,
            escalation_reason=evaluation.escalation_reason,
            max_retries=evaluation.max_retries,
            max_contacts=evaluation.max_contacts,
            cooldown_hours=evaluation.cooldown_hours,
            amount_threshold=evaluation.amount_threshold,
        )
        db.add(policy_decision)
        db.commit()
        db.refresh(policy_decision)
        return policy_decision


def evaluate_policy(
    db: Session,
    case: Case,
    diagnosis_category: DiagnosisCategory,
) -> PolicyEvaluationResult:
    evaluator = PolicyEvaluator()
    return evaluator.evaluate(db, case, diagnosis_category)


def create_policy_decision(
    db: Session,
    case: Case,
    diagnosis_category: DiagnosisCategory,
    evaluation: PolicyEvaluationResult,
) -> PolicyDecision:
    evaluator = PolicyEvaluator()
    return evaluator.create_policy_decision(db, case, diagnosis_category, evaluation)