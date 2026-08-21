from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict, Any
from backend.app.models import PolicyDecisionStatus, PolicyActionType, DiagnosisCategory


class PolicyRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    diagnosis_category: DiagnosisCategory
    allowed_actions: List[PolicyActionType]
    blocked_actions: List[PolicyActionType] = Field(default_factory=list)
    max_retries: int = Field(ge=0, default=0)
    max_contacts: int = Field(ge=0, default=0)
    cooldown_hours: int = Field(ge=0, default=0)
    requires_quorum: bool = False
    amount_threshold: Optional[float] = None
    escalation_reason: Optional[str] = None


class PolicyDecisionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str
    diagnosis_category: DiagnosisCategory
    status: PolicyDecisionStatus
    allowed_actions: List[PolicyActionType]
    blocked_actions: Optional[List[PolicyActionType]] = None
    stopping_rules_triggered: Optional[List[str]] = None
    requires_quorum: bool = False
    escalation_reason: Optional[str] = None
    max_retries: Optional[int] = None
    max_contacts: Optional[int] = None
    cooldown_hours: Optional[int] = None
    amount_threshold: Optional[str] = None


class PolicyDecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    diagnosis_category: str
    status: str
    allowed_actions: List[str]
    blocked_actions: Optional[List[str]]
    stopping_rules_triggered: Optional[List[str]]
    requires_quorum: bool
    escalation_reason: Optional[str]
    max_retries: Optional[int]
    max_contacts: Optional[int]
    cooldown_hours: Optional[int]
    amount_threshold: Optional[str]
    created_at: str
    updated_at: str


class StoppingRuleEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule_name: str
    triggered: bool
    reason: Optional[str] = None


class PolicyEvaluationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: PolicyDecisionStatus
    allowed_actions: List[PolicyActionType]
    blocked_actions: List[PolicyActionType]
    stopping_rules_triggered: List[str]
    requires_quorum: bool
    escalation_reason: Optional[str]
    max_retries: Optional[int]
    max_contacts: Optional[int]
    cooldown_hours: Optional[int]
    amount_threshold: Optional[str]
    rule_evaluations: List[StoppingRuleEvaluation]