import enum
from datetime import datetime
from sqlalchemy import (
    Column, String, Integer, Float, DateTime, Text, Enum, Index, ForeignKey, Boolean, JSON
)
from sqlalchemy.orm import relationship

from backend.app.database import Base
from backend.app.utils.ids import generate_case_id


class CaseType(str, enum.Enum):
    PAYMENT_FAILURE = "payment_failure"
    SUBSCRIPTION_FAILURE = "subscription_failure"
    CHECKOUT_ABANDONMENT = "checkout_abandonment"
    OVERDUE_RECEIVABLE = "overdue_receivable"


class FailureCode(str, enum.Enum):
    INSUFFICIENT_FUNDS = "insufficient_funds"
    ISSUER_DOWN = "issuer_down"
    RISK_BLOCK = "risk_block"
    USER_ABANDONED = "user_abandoned"
    CARD_EXPIRED = "card_expired"
    INVALID_CARD = "invalid_card"
    DO_NOT_HONOR = "do_not_honor"
    PROCESSING_ERROR = "processing_error"
    NETWORK_TIMEOUT = "network_timeout"
    FRAUD_SUSPECTED = "fraud_suspected"
    LIMIT_EXCEEDED = "limit_exceeded"
    INVALID_MERCHANT = "invalid_merchant"
    CURRENCY_MISMATCH = "currency_mismatch"
    UNKNOWN = "unknown"


class CaseStatus(str, enum.Enum):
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


class Case(Base):
    __tablename__ = "cases"

    id = Column(String(32), primary_key=True, default=generate_case_id)
    transaction_id = Column(String(64), unique=True, nullable=False, index=True)
    merchant_id = Column(String(64), nullable=False, index=True)
    customer_id = Column(String(64), nullable=False, index=True)
    amount = Column(Float, nullable=False)
    currency = Column(String(3), default="INR", nullable=False)
    payment_method = Column(String(32), nullable=False)
    failure_code = Column(Enum(FailureCode), nullable=False, index=True)
    case_type = Column(Enum(CaseType), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    retry_count_so_far = Column(Integer, default=0)
    customer_payment_history = Column(JSON, nullable=True)
    issuer_bank = Column(String(64), nullable=True)
    checkout_step_where_it_failed = Column(String(32), nullable=True)
    status = Column(Enum(CaseStatus), default=CaseStatus.CREATED, nullable=False, index=True)

    ground_truth_diagnosis = Column(String(64), nullable=True)
    ground_truth_outcome = Column(String(64), nullable=True)
    ground_truth_recoverable_amount = Column(Float, nullable=True)
    ground_truth_recovery_probability = Column(Float, nullable=True)
    synthetic_risk_attributes = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    agent_analyses = relationship("AgentAnalysis", back_populates="case", cascade="all, delete-orphan")
    diagnosis = relationship("Diagnosis", back_populates="case", uselist=False, cascade="all, delete-orphan")
    policy_decision = relationship("PolicyDecision", back_populates="case", uselist=False, cascade="all, delete-orphan")
    quorum_votes = relationship("QuorumVote", back_populates="case", cascade="all, delete-orphan")
    saga_execution = relationship("SagaExecution", back_populates="case", uselist=False, cascade="all, delete-orphan")
    events = relationship("Event", back_populates="case", cascade="all, delete-orphan")
    outcome = relationship("Outcome", back_populates="case", uselist=False, cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_cases_merchant_customer", "merchant_id", "customer_id"),
        Index("ix_cases_status_type", "status", "case_type"),
    )