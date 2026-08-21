import enum
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Text, Enum, ForeignKey, JSON, Integer, Index, Boolean
from sqlalchemy.orm import relationship

from backend.app.database import Base
from backend.app.utils.ids import generate_saga_execution_id, generate_saga_step_id


class SagaState(str, enum.Enum):
    CREATED = "created"
    INGESTED = "ingested"
    DIAGNOSING = "diagnosing"
    DIAGNOSED = "diagnosed"
    NEEDS_REVIEW = "needs_review"
    POLICY_APPROVED = "policy_approved"
    QUORUM_PENDING = "quorum_pending"
    QUORUM_APPROVED = "quorum_approved"
    QUORUM_REJECTED = "quorum_rejected"
    EXECUTING = "executing"
    WAITING_RETRY = "waiting_retry"
    CONTACTING_CUSTOMER = "contacting_customer"
    COMPLETED = "completed"
    STOPPED = "stopped"
    ESCALATED = "escalated"
    FAILED = "failed"


class SagaStepType(str, enum.Enum):
    DIAGNOSIS = "diagnosis"
    POLICY_EVALUATION = "policy_evaluation"
    QUORUM_VERIFICATION = "quorum_verification"
    RETRY_PAYMENT = "retry_payment"
    ALTERNATIVE_METHOD = "alternative_method"
    SEND_REMINDER = "send_reminder"
    SEND_NUDGE = "send_nudge"
    CONTACT_CUSTOMER = "contact_customer"
    ESCALATE_TO_HUMAN = "escalate_to_human"
    STOP_RECOVERY = "stop_recovery"
    COMPENSATION = "compensation"


class SagaStepStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    COMPENSATED = "compensated"


class SagaExecution(Base):
    __tablename__ = "saga_executions"

    id = Column(String(32), primary_key=True, default=generate_saga_execution_id)
    case_id = Column(String(32), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    current_state = Column(Enum(SagaState), default=SagaState.CREATED, nullable=False, index=True)
    previous_state = Column(Enum(SagaState), nullable=True)
    total_steps = Column(Integer, default=0)
    completed_steps = Column(Integer, default=0)
    failed_steps = Column(Integer, default=0)
    compensation_steps = Column(Integer, default=0)
    is_terminal = Column(Boolean, default=False, nullable=False)
    terminal_reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    case = relationship("Case", back_populates="saga_execution")
    steps = relationship("SagaStep", back_populates="saga_execution", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_saga_executions_state_terminal", "current_state", "is_terminal"),
    )


class SagaStep(Base):
    __tablename__ = "saga_steps"

    id = Column(String(32), primary_key=True, default=generate_saga_step_id)
    saga_execution_id = Column(String(32), ForeignKey("saga_executions.id", ondelete="CASCADE"), nullable=False, index=True)
    step_number = Column(Integer, nullable=False)
    step_type = Column(Enum(SagaStepType), nullable=False)
    status = Column(Enum(SagaStepStatus), default=SagaStepStatus.PENDING, nullable=False, index=True)
    action_details = Column(JSON, nullable=True)
    result_details = Column(JSON, nullable=True)
    error = Column(Text, nullable=True)
    compensation_action = Column(JSON, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    saga_execution = relationship("SagaExecution", back_populates="steps")

    __table_args__ = (
        Index("ix_saga_steps_execution_number", "saga_execution_id", "step_number", unique=True),
    )