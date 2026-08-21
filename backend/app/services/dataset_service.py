import json
import os
import random
from datetime import datetime
from typing import Dict, List, Any, Optional
from faker import Faker

from backend.app.config import settings
from backend.app.utils.ids import generate_case_id

fake = Faker()
fake.seed_instance(settings.dataset_seed)

CASE_TYPES = [
    "payment_failure",
    "subscription_failure",
    "checkout_abandonment",
    "overdue_receivable",
]

FAILURE_CODES = [
    "insufficient_funds",
    "issuer_down",
    "risk_block",
    "user_abandoned",
    "card_expired",
    "invalid_card",
    "do_not_honor",
    "processing_error",
    "network_timeout",
    "fraud_suspected",
    "limit_exceeded",
    "invalid_merchant",
    "currency_mismatch",
]

PAYMENT_METHODS = [
    "credit_card",
    "debit_card",
    "upi",
    "net_banking",
    "wallet",
    "bank_transfer",
]

ISSUER_BANKS = [
    "HDFC Bank",
    "ICICI Bank",
    "SBI",
    "Axis Bank",
    "Kotak Mahindra Bank",
    "Yes Bank",
    "IndusInd Bank",
    "RBL Bank",
    "Federal Bank",
    "IDFC First Bank",
]

CHECKOUT_STEPS = [
    "payment_method_selection",
    "card_details_entry",
    "otp_verification",
    "review_order",
    "confirm_payment",
]

DIAGNOSIS_CATEGORIES = [
    "insufficient_funds",
    "issuer_down",
    "risk_block",
    "user_abandoned",
    "card_expired",
    "invalid_card",
    "do_not_honor",
    "processing_error",
    "network_timeout",
    "fraud_suspected",
    "limit_exceeded",
    "invalid_merchant",
    "currency_mismatch",
    "unknown",
]

OUTCOMES = [
    "recovered",
    "partially_recovered",
    "failed",
    "stopped",
    "escalated",
]


def generate_customer_payment_history() -> Dict[str, Any]:
    total_payments = random.randint(1, 50)
    failed_payments = random.randint(0, min(10, total_payments))
    late_payments = random.randint(0, min(15, total_payments))
    avg_days_late = round(random.uniform(0, 10), 1) if late_payments > 0 else 0
    preferred_method = random.choice(PAYMENT_METHODS)
    return {
        "total_payments": total_payments,
        "failed_payments": failed_payments,
        "late_payments": late_payments,
        "avg_days_late": avg_days_late,
        "preferred_payment_method": preferred_method,
        "has_alt_method": random.choice([True, False]),
        "alt_methods": random.sample([m for m in PAYMENT_METHODS if m != preferred_method], k=random.randint(0, 2)),
    }


def generate_synthetic_risk_attributes() -> Dict[str, Any]:
    return {
        "velocity_check": random.choice(["pass", "fail", "review"]),
        "geo_mismatch": random.choice([True, False]),
        "device_fingerprint_match": random.choice([True, False]),
        "ip_reputation_score": round(random.uniform(0, 1), 2),
        "email_domain_risk": random.choice(["low", "medium", "high"]),
        "phone_verification_status": random.choice(["verified", "unverified", "voip"]),
    }


def determine_ground_truth(case_data: Dict[str, Any]) -> Dict[str, Any]:
    failure_code = case_data["failure_code"]
    case_type = case_data["case_type"]
    risk_attrs = case_data.get("synthetic_risk_attributes", {})

    if failure_code == "insufficient_funds":
        diagnosis = "insufficient_funds"
        outcome = random.choices(
            ["recovered", "partially_recovered", "failed"],
            weights=[0.65, 0.20, 0.15],
            k=1
        )[0]
        recoverable_prob = random.uniform(0.6, 0.85)
    elif failure_code == "issuer_down":
        diagnosis = "issuer_down"
        outcome = random.choices(
            ["recovered", "partially_recovered", "failed"],
            weights=[0.85, 0.10, 0.05],
            k=1
        )[0]
        recoverable_prob = random.uniform(0.8, 0.95)
    elif failure_code == "risk_block":
        diagnosis = "risk_block"
        if risk_attrs.get("velocity_check") == "fail" or risk_attrs.get("ip_reputation_score", 0) > 0.7:
            outcome = "escalated"
            recoverable_prob = random.uniform(0.1, 0.3)
        else:
            outcome = random.choices(
                ["recovered", "escalated", "failed"],
                weights=[0.4, 0.4, 0.2],
                k=1
            )[0]
            recoverable_prob = random.uniform(0.3, 0.6)
    elif failure_code == "user_abandoned":
        diagnosis = "user_abandoned"
        outcome = random.choices(
            ["recovered", "partially_recovered", "failed"],
            weights=[0.55, 0.25, 0.20],
            k=1
        )[0]
        recoverable_prob = random.uniform(0.5, 0.75)
    elif failure_code in ["card_expired", "invalid_card"]:
        diagnosis = failure_code
        outcome = random.choices(
            ["recovered", "partially_recovered", "failed"],
            weights=[0.7, 0.15, 0.15],
            k=1
        )[0]
        recoverable_prob = random.uniform(0.65, 0.85)
    elif failure_code == "do_not_honor":
        diagnosis = "do_not_honor"
        outcome = random.choices(
            ["recovered", "partially_recovered", "failed", "escalated"],
            weights=[0.4, 0.2, 0.25, 0.15],
            k=1
        )[0]
        recoverable_prob = random.uniform(0.35, 0.6)
    elif failure_code in ["processing_error", "network_timeout"]:
        diagnosis = failure_code
        outcome = random.choices(
            ["recovered", "partially_recovered", "failed"],
            weights=[0.75, 0.15, 0.10],
            k=1
        )[0]
        recoverable_prob = random.uniform(0.7, 0.9)
    elif failure_code == "fraud_suspected":
        diagnosis = "fraud_suspected"
        outcome = "escalated"
        recoverable_prob = random.uniform(0.05, 0.2)
    elif failure_code == "limit_exceeded":
        diagnosis = "limit_exceeded"
        outcome = random.choices(
            ["recovered", "partially_recovered", "failed"],
            weights=[0.5, 0.3, 0.2],
            k=1
        )[0]
        recoverable_prob = random.uniform(0.45, 0.7)
    else:
        diagnosis = "unknown"
        outcome = random.choices(
            ["recovered", "partially_recovered", "failed", "escalated"],
            weights=[0.3, 0.2, 0.3, 0.2],
            k=1
        )[0]
        recoverable_prob = random.uniform(0.25, 0.5)

    amount = case_data["amount"]
    if outcome == "recovered":
        recoverable_amount = amount
    elif outcome == "partially_recovered":
        recoverable_amount = round(amount * random.uniform(0.3, 0.8), 2)
    else:
        recoverable_amount = 0.0

    return {
        "ground_truth_diagnosis": diagnosis,
        "ground_truth_outcome": outcome,
        "ground_truth_recoverable_amount": recoverable_amount,
        "ground_truth_recovery_probability": round(recoverable_prob, 3),
    }


def generate_single_record() -> Dict[str, Any]:
    case_type = random.choice(CASE_TYPES)
    failure_code = random.choice(FAILURE_CODES)

    if case_type == "checkout_abandonment":
        failure_code = "user_abandoned"
    elif case_type == "overdue_receivable":
        failure_code = random.choice(["insufficient_funds", "do_not_honor", "limit_exceeded"])

    amount = round(random.uniform(100, 50000), 2)
    timestamp = fake.date_time_between(start_date="-90d", end_date="now")
    retry_count = random.randint(0, 5)

    record = {
        "transaction_id": f"txn_{fake.uuid4()[:16]}",
        "merchant_id": f"merch_{fake.uuid4()[:10]}",
        "customer_id": f"cust_{fake.uuid4()[:10]}",
        "amount": amount,
        "currency": "INR",
        "payment_method": random.choice(PAYMENT_METHODS),
        "failure_code": failure_code,
        "case_type": case_type,
        "timestamp": timestamp.isoformat(),
        "retry_count_so_far": retry_count,
        "customer_payment_history": generate_customer_payment_history(),
        "issuer_bank": random.choice(ISSUER_BANKS),
        "checkout_step_where_it_failed": random.choice(CHECKOUT_STEPS) if case_type == "checkout_abandonment" else None,
        "synthetic_risk_attributes": generate_synthetic_risk_attributes(),
    }

    ground_truth = determine_ground_truth(record)
    record.update(ground_truth)

    return record


def generate_synthetic_dataset(size: int = 300, seed: Optional[int] = None) -> Dict[str, Any]:
    if seed is not None:
        random.seed(seed)
        fake.seed_instance(seed)

    records = [generate_single_record() for _ in range(size)]

    os.makedirs("data/generated", exist_ok=True)
    file_path = f"data/generated/synthetic_dataset_{size}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

    with open(file_path, "w") as f:
        json.dump(records, f, indent=2, default=str)

    return {
        "records_generated": len(records),
        "file_path": file_path,
    }


def load_dataset_to_database() -> Dict[str, Any]:
    from backend.app.database import SessionLocal
    from backend.app.models import Case

    data_dir = "data/generated"
    json_files = [f for f in os.listdir(data_dir) if f.endswith(".json")]

    if not json_files:
        raise FileNotFoundError("No dataset files found. Generate dataset first.")

    latest_file = max(json_files, key=lambda f: os.path.getmtime(os.path.join(data_dir, f)))
    file_path = os.path.join(data_dir, latest_file)

    with open(file_path, "r") as f:
        records = json.load(f)

    db = SessionLocal()
    try:
        loaded = 0
        for record in records:
            case = Case(
                transaction_id=record["transaction_id"],
                merchant_id=record["merchant_id"],
                customer_id=record["customer_id"],
                amount=record["amount"],
                currency=record["currency"],
                payment_method=record["payment_method"],
                failure_code=record["failure_code"],
                case_type=record["case_type"],
                timestamp=datetime.fromisoformat(record["timestamp"]),
                retry_count_so_far=record["retry_count_so_far"],
                customer_payment_history=record["customer_payment_history"],
                issuer_bank=record.get("issuer_bank"),
                checkout_step_where_it_failed=record.get("checkout_step_where_it_failed"),
                ground_truth_diagnosis=record.get("ground_truth_diagnosis"),
                ground_truth_outcome=record.get("ground_truth_outcome"),
                ground_truth_recoverable_amount=record.get("ground_truth_recoverable_amount"),
                ground_truth_recovery_probability=record.get("ground_truth_recovery_probability"),
                synthetic_risk_attributes=record.get("synthetic_risk_attributes"),
                status="ingested",
            )
            db.add(case)
            loaded += 1
        db.commit()
        return {"records_loaded": loaded}
    finally:
        db.close()


def reset_database() -> None:
    from backend.app.database import reset_db
    reset_db()


def get_dataset_stats(db) -> Dict[str, Any]:
    from backend.app.models import Case
    from sqlalchemy import func

    total = db.query(func.count(Case.id)).scalar()

    by_type = dict(
        db.query(Case.case_type, func.count(Case.id))
        .group_by(Case.case_type)
        .all()
    )

    by_failure = dict(
        db.query(Case.failure_code, func.count(Case.id))
        .group_by(Case.failure_code)
        .all()
    )

    total_amount = db.query(func.sum(Case.amount)).scalar() or 0.0

    return {
        "total_cases": total,
        "by_case_type": {k.value if hasattr(k, "value") else k: v for k, v in by_type.items()},
        "by_failure_code": {k.value if hasattr(k, "value") else k: v for k, v in by_failure.items()},
        "total_amount": round(float(total_amount), 2),
    }