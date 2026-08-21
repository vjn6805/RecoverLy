import enum
from datetime import datetime
from sqlalchemy import Column, String, Float, DateTime, Text, Enum, ForeignKey, JSON, Index, Boolean
from sqlalchemy.orm import relationship

from backend.app.database import Base
from backend.app.utils.ids import generate_diagnosis_id


class DiagnosisCategory(str, enum.Enum):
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
    NEEDS_REVIEW = "needs_review"


class ConvergenceStatus(str, enum.Enum):
    AGREED = "agreed"
    PARTIAL_AGREEMENT = "partial_agreement"
    DISAGREED = "disagreed"
    INSUFFICIENT_CONFIDENCE = "insufficient_confidence"
    AGENT_ERROR = "agent_error"


class Diagnosis(Base):
    __tablename__ = "diagnoses"

    id = Column(String(32), primary_key=True, default=generate_diagnosis_id)
    case_id = Column(String(32), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    category = Column(Enum(DiagnosisCategory), nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    convergence_status = Column(Enum(ConvergenceStatus), nullable=False, index=True)
    agreeing_agents = Column(JSON, nullable=True)
    disagreeing_agents = Column(JSON, nullable=True)
    controller_reasoning = Column(Text, nullable=True)
    requires_quorum = Column(Boolean, default=False, nullable=False)
    escalated_to_human = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    case = relationship("Case", back_populates="diagnosis")

    __table_args__ = (
        Index("ix_diagnoses_category_status", "category", "convergence_status"),
    )