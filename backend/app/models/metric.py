import enum
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, Enum, JSON, Index
from sqlalchemy.orm import relationship

from backend.app.database import Base
from backend.app.utils.ids import generate_metric_snapshot_id


class MetricPeriod(str, enum.Enum):
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    BATCH = "batch"


class MetricSnapshot(Base):
    __tablename__ = "metrics_snapshots"

    id = Column(String(32), primary_key=True, default=generate_metric_snapshot_id)
    period = Column(Enum(MetricPeriod), nullable=False, index=True)
    period_start = Column(DateTime, nullable=False, index=True)
    period_end = Column(DateTime, nullable=False)
    batch_run_id = Column(String(36), nullable=True, index=True)

    total_cases = Column(Integer, default=0)
    total_failed_amount = Column(Float, default=0.0)
    total_recovered_amount = Column(Float, default=0.0)
    recovery_rate = Column(Float, default=0.0)
    diagnosis_accuracy = Column(Float, default=0.0)
    auto_resolved_count = Column(Integer, default=0)
    human_escalation_count = Column(Integer, default=0)
    policy_stopped_count = Column(Integer, default=0)
    quorum_approval_rate = Column(Float, default=0.0)
    quorum_rejection_count = Column(Integer, default=0)
    disagreement_count = Column(Integer, default=0)
    human_review_count = Column(Integer, default=0)
    average_recovery_amount = Column(Float, default=0.0)

    recovery_by_diagnosis = Column(JSON, nullable=True)
    recovery_by_payment_method = Column(JSON, nullable=True)
    failure_distribution = Column(JSON, nullable=True)
    ai_agreement_distribution = Column(JSON, nullable=True)
    outcome_distribution = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index("ix_metrics_period_batch", "period", "batch_run_id"),
    )