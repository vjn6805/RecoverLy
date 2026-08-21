import enum
from datetime import datetime
from sqlalchemy import Column, String, Float, DateTime, Enum, ForeignKey, JSON, Index
from sqlalchemy.orm import relationship

from backend.app.database import Base
from backend.app.utils.ids import generate_outcome_id


class OutcomeStatus(str, enum.Enum):
    RECOVERED = "recovered"
    PARTIALLY_RECOVERED = "partially_recovered"
    FAILED = "failed"
    STOPPED = "stopped"
    ESCALATED = "escalated"
    PENDING = "pending"


class Outcome(Base):
    __tablename__ = "outcomes"

    id = Column(String(32), primary_key=True, default=generate_outcome_id)
    case_id = Column(String(32), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    status = Column(Enum(OutcomeStatus), nullable=False, index=True)
    recovered_amount = Column(Float, default=0.0, nullable=False)
    recovery_probability_used = Column(Float, nullable=True)
    simulation_seed = Column(String(64), nullable=True)
    simulation_details = Column(JSON, nullable=True)
    attempts_made = Column(JSON, nullable=True)
    final_failure_reason = Column(String(256), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    case = relationship("Case", back_populates="outcome")

    __table_args__ = ()