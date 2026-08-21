import enum
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, Text, Enum, ForeignKey, JSON, Index
from sqlalchemy.orm import relationship

from backend.app.database import Base
from backend.app.utils.ids import generate_agent_analysis_id


class AgentType(str, enum.Enum):
    BANK_NETWORK = "bank_network"
    CUSTOMER_BEHAVIOR = "customer_behavior"
    UX_FUNNEL = "ux_funnel"


class AgentAnalysis(Base):
    __tablename__ = "agent_analyses"

    id = Column(String(32), primary_key=True, default=generate_agent_analysis_id)
    case_id = Column(String(32), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_type = Column(Enum(AgentType), nullable=False, index=True)
    hypothesis = Column(String(64), nullable=False)
    confidence = Column(Float, nullable=False)
    reasoning = Column(Text, nullable=True)
    evidence_summary = Column(JSON, nullable=True)
    raw_response = Column(JSON, nullable=True)
    processing_time_ms = Column(Integer, nullable=True)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    case = relationship("Case", back_populates="agent_analyses")

    __table_args__ = (
        Index("ix_agent_analyses_case_agent", "case_id", "agent_type", unique=True),
    )