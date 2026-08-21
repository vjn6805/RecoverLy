import enum
from datetime import datetime
from sqlalchemy import Column, String, Float, DateTime, Text, Enum, ForeignKey, JSON, Boolean, Index, Integer
from sqlalchemy.orm import relationship

from backend.app.database import Base
from backend.app.utils.ids import generate_quorum_vote_id


class QuorumVoteDecision(str, enum.Enum):
    SAFE = "safe"
    UNSAFE = "unsafe"
    ABSTAIN = "abstain"


class QuorumResult(str, enum.Enum):
    APPROVED = "approved"
    REJECTED = "rejected"
    PENDING = "pending"


class QuorumVote(Base):
    __tablename__ = "quorum_votes"

    id = Column(String(32), primary_key=True, default=generate_quorum_vote_id)
    case_id = Column(String(32), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    verifier_id = Column(Integer, nullable=False)
    action_being_verified = Column(String(64), nullable=False)
    decision = Column(Enum(QuorumVoteDecision), nullable=False)
    confidence = Column(Float, nullable=False)
    reasoning = Column(Text, nullable=True)
    concerns = Column(JSON, nullable=True)
    raw_response = Column(JSON, nullable=True)
    processing_time_ms = Column(Integer, nullable=True)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    case = relationship("Case", back_populates="quorum_votes")

    __table_args__ = (
        Index("ix_quorum_votes_case_verifier", "case_id", "verifier_id", unique=True),
    )


class QuorumGate(Base):
    __tablename__ = "quorum_gates"

    id = Column(String(32), primary_key=True, default=generate_quorum_vote_id)
    case_id = Column(String(32), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    action_being_verified = Column(String(64), nullable=False)
    required_votes = Column(Integer, nullable=False)
    total_verifiers = Column(Integer, nullable=False)
    safe_votes = Column(Integer, default=0)
    unsafe_votes = Column(Integer, default=0)
    abstain_votes = Column(Integer, default=0)
    result = Column(Enum(QuorumResult), default=QuorumResult.PENDING, nullable=False, index=True)
    final_reasoning = Column(Text, nullable=True)
    escalated_to_human = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    case = relationship("Case", foreign_keys=[case_id])