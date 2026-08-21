import enum
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Text, Enum, ForeignKey, JSON, Boolean, Index, Integer
from sqlalchemy.orm import relationship

from backend.app.database import Base
from backend.app.utils.ids import generate_policy_decision_id


class PolicyActionType(str, enum.Enum):
    RETRY_PAYMENT = "retry_payment"
    RETRY_WITH_DELAY = "retry_with_delay"
    OFFER_ALTERNATIVE_METHOD = "offer_alternative_method"
    SEND_REMINDER = "send_reminder"
    SEND_NUDGE = "send_nudge"
    ESCALATE_TO_HUMAN = "escalate_to_human"
    START_PROMISE_TO_PAY = "start_promise_to_pay"
    CONTACT_CUSTOMER = "contact_customer"
    NO_AUTO_ACTION = "no_auto_action"
    STOP_RECOVERY = "stop_recovery"


class PolicyDecisionStatus(str, enum.Enum):
    APPROVED = "approved"
    REJECTED = "rejected"
    ESCALATED = "escalated"
    STOPPED = "stopped"


class PolicyDecision(Base):
    __tablename__ = "policy_decisions"

    id = Column(String(32), primary_key=True, default=generate_policy_decision_id)
    case_id = Column(String(32), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    diagnosis_category = Column(String(64), nullable=False, index=True)
    status = Column(Enum(PolicyDecisionStatus), nullable=False, index=True)
    allowed_actions = Column(JSON, nullable=False)
    blocked_actions = Column(JSON, nullable=True)
    stopping_rules_triggered = Column(JSON, nullable=True)
    requires_quorum = Column(Boolean, default=False, nullable=False)
    escalation_reason = Column(Text, nullable=True)
    max_retries = Column(Integer, nullable=True)
    max_contacts = Column(Integer, nullable=True)
    cooldown_hours = Column(Integer, nullable=True)
    amount_threshold = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    case = relationship("Case", back_populates="policy_decision")

    __table_args__ = (
        Index("ix_policy_decisions_status_category", "status", "diagnosis_category"),
    )