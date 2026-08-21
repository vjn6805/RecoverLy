from enum import Enum


class EventType(str, Enum):
    CASE_CREATED = "case_created"
    CASE_INGESTED = "case_ingested"
    DIAGNOSIS_STARTED = "diagnosis_started"
    AGENT_ANALYSIS_COMPLETED = "agent_analysis_completed"
    AGENT_ANALYSIS_FAILED = "agent_analysis_failed"
    DIAGNOSIS_COMMITTED = "diagnosis_committed"
    DIAGNOSIS_NEEDS_REVIEW = "diagnosis_needs_review"
    POLICY_EVALUATED = "policy_evaluated"
    POLICY_APPROVED = "policy_approved"
    POLICY_REJECTED = "policy_rejected"
    POLICY_STOPPED = "policy_stopped"
    POLICY_ESCALATED = "policy_escalated"
    QUORUM_STARTED = "quorum_started"
    QUORUM_VOTE_CAST = "quorum_vote_cast"
    QUORUM_APPROVED = "quorum_approved"
    QUORUM_REJECTED = "quorum_rejected"
    QUORUM_ESCALATED = "quorum_escalated"
    SAGA_STARTED = "saga_started"
    SAGA_STATE_CHANGED = "saga_state_changed"
    SAGA_STEP_STARTED = "saga_step_started"
    SAGA_STEP_COMPLETED = "saga_step_completed"
    SAGA_STEP_FAILED = "saga_step_failed"
    SAGA_COMPENSATION = "saga_compensation"
    SAGA_COMPLETED = "saga_completed"
    SAGA_STOPPED = "saga_stopped"
    SAGA_ESCALATED = "saga_escalated"
    OUTCOME_SIMULATED = "outcome_simulated"
    RECOVERY_SUCCEEDED = "recovery_succeeded"
    RECOVERY_FAILED = "recovery_failed"
    HUMAN_REVIEW_REQUESTED = "human_review_requested"
    HUMAN_REVIEW_RESOLVED = "human_review_resolved"
    ERROR_OCCURRED = "error_occurred"
    BATCH_STARTED = "batch_started"
    BATCH_COMPLETED = "batch_completed"
    CASE_PROCESSING_STARTED = "case_processing_started"
    CASE_PROCESSING_COMPLETED = "case_processing_completed"
    CASE_PROCESSING_FAILED = "case_processing_failed"


class EventActor(str, Enum):
    SYSTEM = "system"
    BANK_NETWORK_AGENT = "bank_network_agent"
    CUSTOMER_BEHAVIOR_AGENT = "customer_behavior_agent"
    UX_FUNNEL_AGENT = "ux_funnel_agent"
    CONTROLLER = "controller"
    POLICY_ENGINE = "policy_engine"
    QUORUM_VERIFIER = "quorum_verifier"
    SAGA_EXECUTOR = "saga_executor"
    SIMULATION_ENGINE = "simulation_engine"
    HUMAN_OPERATOR = "human_operator"
    BATCH_RUNNER = "batch_runner"


EVENT_TYPE_DESCRIPTIONS = {
    EventType.CASE_CREATED: "A new payment failure case was created",
    EventType.CASE_INGESTED: "Case was ingested into the system",
    EventType.DIAGNOSIS_STARTED: "Diagnosis process started for the case",
    EventType.AGENT_ANALYSIS_COMPLETED: "Agent completed analysis",
    EventType.AGENT_ANALYSIS_FAILED: "Agent analysis failed",
    EventType.DIAGNOSIS_COMMITTED: "Controller committed final diagnosis",
    EventType.DIAGNOSIS_NEEDS_REVIEW: "Diagnosis needs human review",
    EventType.POLICY_EVALUATED: "Policy engine evaluated diagnosis",
    EventType.POLICY_APPROVED: "Policy approved recovery actions",
    EventType.POLICY_REJECTED: "Policy rejected recovery actions",
    EventType.POLICY_STOPPED: "Policy stopped recovery due to rules",
    EventType.POLICY_ESCALATED: "Policy escalated to human",
    EventType.QUORUM_STARTED: "Quorum verification started",
    EventType.QUORUM_VOTE_CAST: "Quorum verifier cast vote",
    EventType.QUORUM_APPROVED: "Quorum approved action",
    EventType.QUORUM_REJECTED: "Quorum rejected action",
    EventType.QUORUM_ESCALATED: "Quorum escalated to human",
    EventType.SAGA_STARTED: "Saga execution started",
    EventType.SAGA_STATE_CHANGED: "Saga state transition occurred",
    EventType.SAGA_STEP_STARTED: "Saga step started",
    EventType.SAGA_STEP_COMPLETED: "Saga step completed successfully",
    EventType.SAGA_STEP_FAILED: "Saga step failed",
    EventType.SAGA_COMPENSATION: "Saga compensation executed",
    EventType.SAGA_COMPLETED: "Saga completed successfully",
    EventType.SAGA_STOPPED: "Saga stopped",
    EventType.SAGA_ESCALATED: "Saga escalated to human",
    EventType.OUTCOME_SIMULATED: "Outcome simulated",
    EventType.RECOVERY_SUCCEEDED: "Recovery succeeded",
    EventType.RECOVERY_FAILED: "Recovery failed",
    EventType.HUMAN_REVIEW_REQUESTED: "Human review requested",
    EventType.HUMAN_REVIEW_RESOLVED: "Human review resolved",
    EventType.ERROR_OCCURRED: "Error occurred during processing",
    EventType.BATCH_STARTED: "Batch processing started",
    EventType.BATCH_COMPLETED: "Batch processing completed",
    EventType.CASE_PROCESSING_STARTED: "Case processing started",
    EventType.CASE_PROCESSING_COMPLETED: "Case processing completed",
    EventType.CASE_PROCESSING_FAILED: "Case processing failed",
}


def get_event_description(event_type: EventType) -> str:
    return EVENT_TYPE_DESCRIPTIONS.get(event_type, "Unknown event")