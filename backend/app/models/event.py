import enum
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Text, Enum, ForeignKey, JSON, Index
from sqlalchemy.orm import relationship

from backend.app.database import Base
from backend.app.utils.ids import generate_event_id


class EventType(str, enum.Enum):
    CASE_CREATED = "case_created"
    CASE_INGESTED = "case_ingested"
    DIAGNOSIS_STARTED = "diagnosis_started"
    AGENT_ANALYSIS_COMPLETED = "agent_analysis_completed"
    AGENT_ANALYSIS_FAILED = "agent_analysis_failed"
    DIAGNOSIS_COMMITTED = "diagnosis_committed"
    DIAGNOSIS_NEEDS_REVIEW = "diagnosis_needs_review"
    POLICY_EVALUATED = "policy_evaluated"
    POLICY_APPROVED = "policy_approved"
    POLICY_REJECTED = "policy_rejected"
    POLICY_STOPPED = "policy_stopped"
    POLICY_ESCALATED = "policy_escalated"
    QUORUM_STARTED = "quorum_started"
    QUORUM_VOTE_CAST = "quorum_vote_cast"
    QUORUM_APPROVED = "quorum_approved"
    QUORUM_REJECTED = "quorum_rejected"
    QUORUM_ESCALATED = "quorum_escalated"
    SAGA_STARTED = "saga_started"
    SAGA_STATE_CHANGED = "saga_state_changed"
    SAGA_STEP_STARTED = "saga_step_started"
    SAGA_STEP_COMPLETED = "saga_step_completed"
    SAGA_STEP_FAILED = "saga_step_failed"
    SAGA_COMPENSATION = "saga_compensation"
    SAGA_COMPLETED = "saga_completed"
    SAGA_STOPPED = "saga_stopped"
    SAGA_ESCALATED = "saga_escalated"
    OUTCOME_SIMULATED = "outcome_simulated"
    RECOVERY_SUCCEEDED = "recovery_succeeded"
    RECOVERY_FAILED = "recovery_failed"
    HUMAN_REVIEW_REQUESTED = "human_review_requested"
    HUMAN_REVIEW_RESOLVED = "human_review_resolved"
    ERROR_OCCURRED = "error_occurred"
    BATCH_STARTED = "batch_started"
    BATCH_COMPLETED = "batch_completed"
    CASE_PROCESSING_STARTED = "case_processing_started"
    CASE_PROCESSING_COMPLETED = "case_processing_completed"
    CASE_PROCESSING_FAILED = "case_processing_failed"


class EventActor(str, enum.Enum):
    SYSTEM = "system"
    BANK_NETWORK_AGENT = "bank_network_agent"
    CUSTOMER_BEHAVIOR_AGENT = "customer_behavior_agent"
    UX_FUNNEL_AGENT = "ux_funnel_agent"
    CONTROLLER = "controller"
    POLICY_ENGINE = "policy_engine"
    QUORUM_VERIFIER = "quorum_verifier"
    SAGA_EXECUTOR = "saga_executor"
    SIMULATION_ENGINE = "simulation_engine"
    HUMAN_OPERATOR = "human_operator"
    BATCH_RUNNER = "batch_runner"


class Event(Base):
    __tablename__ = "events"

    id = Column(String(32), primary_key=True, default=generate_event_id)
    case_id = Column(String(32), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = Column(Enum(EventType), nullable=False, index=True)
    actor = Column(Enum(EventActor), nullable=False)
    payload = Column(JSON, nullable=True)
    correlation_id = Column(String(36), nullable=True, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    case = relationship("Case", back_populates="events")

    __table_args__ = (
        Index("ix_events_case_type_time", "case_id", "event_type", "timestamp"),
        Index("ix_events_correlation", "correlation_id"),
    )