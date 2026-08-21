from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Dict, Any
from backend.app.models import AgentType, DiagnosisCategory


class AgentResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hypothesis: DiagnosisCategory = Field(description="The diagnosed failure category")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence score 0.0-1.0")
    reasoning: str = Field(min_length=10, description="Detailed explanation of the diagnosis")
    evidence_summary: Dict[str, Any] = Field(default_factory=dict, description="Key evidence supporting the hypothesis")


class AgentAnalysisSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    agent_type: AgentType
    hypothesis: DiagnosisCategory
    confidence: float
    reasoning: Optional[str]
    evidence_summary: Optional[Dict[str, Any]]
    processing_time_ms: Optional[int]
    error: Optional[str]
    created_at: str


class SpecialistPromptConfig(BaseModel):
    agent_type: AgentType
    system_prompt: str
    focus_areas: list[str]
    diagnosis_categories: list[DiagnosisCategory]