import random
import hashlib
from typing import Dict, Any, Tuple
from datetime import datetime

from backend.app.models import Case, Outcome, OutcomeStatus


def _deterministic_random(case_id: str, action: str, seed: str) -> random.Random:
    combined = f"{case_id}:{action}:{seed}"
    hash_val = int(hashlib.md5(combined.encode()).hexdigest()[:8], 16)
    return random.Random(hash_val)


def simulate_action(case: Case, action: str) -> Dict[str, Any]:
    rng = _deterministic_random(case.id, action, "action_sim")

    failure_code = case.failure_code.value
    amount = case.amount
    risk_attrs = case.synthetic_risk_attributes or {}
    payment_history = case.customer_payment_history or {}

    base_success_prob = _get_base_success_probability(failure_code, action)

    if failure_code == "insufficient_funds":
        if action in ["retry_with_delay", "retry_payment"]:
            if payment_history.get("late_payments", 0) > 3:
                base_success_prob *= 0.7
            if payment_history.get("has_alt_method", False) and action == "offer_alternative_method":
                base_success_prob = max(base_success_prob, 0.6)

    elif failure_code == "issuer_down":
        if action == "retry_payment":
            base_success_prob = 0.95

    elif failure_code == "risk_block":
        if action == "escalate_to_human":
            return {"success": True, "action": action, "note": "Escalated to human for review"}

    elif failure_code == "user_abandoned":
        if action == "send_reminder":
            if payment_history.get("do_not_contact", False):
                return {"success": False, "action": action, "error": "Customer opted out of contact"}
            base_success_prob = 0.6

    elif failure_code in ["card_expired", "invalid_card"]:
        if action == "offer_alternative_method":
            base_success_prob = 0.7
        if action == "send_reminder":
            base_success_prob = 0.4

    elif failure_code in ["processing_error", "network_timeout"]:
        if action == "retry_payment":
            base_success_prob = 0.9

    elif failure_code == "fraud_suspected":
        if action == "escalate_to_human":
            return {"success": True, "action": action, "note": "Escalated to human for fraud review"}

    elif failure_code == "do_not_honor":
        if action == "offer_alternative_method":
            base_success_prob = 0.5
        if action == "escalate_to_human":
            return {"success": True, "action": action, "note": "Escalated to human"}

    elif failure_code == "limit_exceeded":
        if action == "offer_alternative_method":
            base_success_prob = 0.6
        if action == "send_reminder":
            base_success_prob = 0.4

    success = rng.random() < base_success_prob

    result = {
        "success": success,
        "action": action,
        "probability_used": round(base_success_prob, 3),
    }

    if not success:
        result["error"] = f"Action {action} failed for {failure_code}"

    return result


def _get_base_success_probability(failure_code: str, action: str) -> float:
    probs = {
        "insufficient_funds": {
            "retry_with_delay": 0.65,
            "retry_payment": 0.45,
            "offer_alternative_method": 0.55,
            "send_reminder": 0.35,
        },
        "issuer_down": {
            "retry_payment": 0.9,
        },
        "risk_block": {
            "escalate_to_human": 1.0,
        },
        "user_abandoned": {
            "send_reminder": 0.55,
            "send_nudge": 0.45,
        },
        "card_expired": {
            "offer_alternative_method": 0.7,
            "send_reminder": 0.4,
        },
        "invalid_card": {
            "offer_alternative_method": 0.7,
            "send_reminder": 0.4,
        },
        "do_not_honor": {
            "offer_alternative_method": 0.5,
            "escalate_to_human": 1.0,
        },
        "processing_error": {
            "retry_payment": 0.85,
        },
        "network_timeout": {
            "retry_payment": 0.85,
        },
        "fraud_suspected": {
            "escalate_to_human": 1.0,
        },
        "limit_exceeded": {
            "offer_alternative_method": 0.6,
            "send_reminder": 0.4,
        },
    }
    return probs.get(failure_code, {}).get(action, 0.3)


def simulate_final_outcome(case: Case, status: OutcomeStatus, seed: str) -> Outcome:
    rng = _deterministic_random(case.id, "final_outcome", seed)

    if status == OutcomeStatus.RECOVERED:
        return Outcome(
            case_id=case.id,
            status=status,
            recovered_amount=case.amount,
            recovery_probability_used=case.ground_truth_recovery_probability,
            simulation_seed=seed,
            simulation_details={"source": "simulation", "full_recovery": True},
        )

    elif status == OutcomeStatus.PARTIALLY_RECOVERED:
        partial_amount = round(case.amount * rng.uniform(0.3, 0.8), 2)
        return Outcome(
            case_id=case.id,
            status=status,
            recovered_amount=partial_amount,
            recovery_probability_used=case.ground_truth_recovery_probability,
            simulation_seed=seed,
            simulation_details={"source": "simulation", "partial_recovery": True},
        )

    elif status == OutcomeStatus.ESCALATED:
        return Outcome(
            case_id=case.id,
            status=status,
            recovered_amount=0.0,
            recovery_probability_used=case.ground_truth_recovery_probability,
            simulation_seed=seed,
            simulation_details={"source": "simulation", "escalated": True},
            final_failure_reason="Escalated to human review",
        )

    else:
        return Outcome(
            case_id=case.id,
            status=status,
            recovered_amount=0.0,
            recovery_probability_used=case.ground_truth_recovery_probability,
            simulation_seed=seed,
            simulation_details={"source": "simulation"},
            final_failure_reason=status.value,
        )


def simulate_batch_outcomes(cases: list, seed: int = 42) -> Dict[str, Any]:
    random.seed(seed)
    results = {
        "total_cases": len(cases),
        "recovered": 0,
        "partially_recovered": 0,
        "failed": 0,
        "stopped": 0,
        "escalated": 0,
        "total_recovered_amount": 0.0,
    }

    for case in cases:
        gt_outcome = case.ground_truth_outcome
        gt_amount = case.ground_truth_recoverable_amount or 0

        if gt_outcome == "recovered":
            results["recovered"] += 1
            results["total_recovered_amount"] += gt_amount
        elif gt_outcome == "partially_recovered":
            results["partially_recovered"] += 1
            results["total_recovered_amount"] += gt_amount
        elif gt_outcome == "failed":
            results["failed"] += 1
        elif gt_outcome == "stopped":
            results["stopped"] += 1
        elif gt_outcome == "escalated":
            results["escalated"] += 1

    return results