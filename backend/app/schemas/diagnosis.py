from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List
from backend.app.models import DiagnosisCategory, ConvergenceStatus


class DiagnosisSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    category: DiagnosisCategory
    confidence: float
    convergence_status: ConvergenceStatus
    agreeing_agents: Optional[List[str]]
    disagreeing_agents: Optional[List[str]]
    controller_reasoning: Optional[str]
    requires_quorum: bool
    escalated_to_human: bool
    created_at: str
    updated_at: str


class DiagnosisCreate(BaseModel):
    case_id: str
    category: DiagnosisCategory
    confidence: float = Field(ge=0.0, le=1.0)
    convergence_status: ConvergenceStatus
    agreeing_agents: Optional[List[str]] = None
    disagreeing_agents: Optional[List[str]] = None
    controller_reasoning: Optional[str] = None
    requires_quorum: bool = False
    escalated_to_human: bool = False