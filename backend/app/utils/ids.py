import uuid
from typing import Optional


def generate_id(prefix: str = "") -> str:
    uid = uuid.uuid4().hex[:12]
    return f"{prefix}{uid}" if prefix else uid


def generate_case_id() -> str:
    return generate_id("case_")


def generate_event_id() -> str:
    return generate_id("evt_")


def generate_agent_analysis_id() -> str:
    return generate_id("ana_")


def generate_diagnosis_id() -> str:
    return generate_id("diag_")


def generate_policy_decision_id() -> str:
    return generate_id("pol_")


def generate_quorum_vote_id() -> str:
    return generate_id("qrm_")


def generate_quorum_gate_id() -> str:
    return generate_id("gate_")


def generate_saga_execution_id() -> str:
    return generate_id("saga_")


def generate_saga_step_id() -> str:
    return generate_id("step_")


def generate_outcome_id() -> str:
    return generate_id("out_")


def generate_metric_snapshot_id() -> str:
    return generate_id("met_")


def generate_batch_run_id() -> str:
    return generate_id("batch_")


class IDGenerator:
    def __init__(self, prefix: str = ""):
        self.prefix = prefix

    def __call__(self) -> str:
        return generate_id(self.prefix)


case_id_gen = IDGenerator("case_")
event_id_gen = IDGenerator("evt_")
analysis_id_gen = IDGenerator("ana_")
diagnosis_id_gen = IDGenerator("diag_")
policy_id_gen = IDGenerator("pol_")
quorum_id_gen = IDGenerator("qrm_")
saga_id_gen = IDGenerator("saga_")
step_id_gen = IDGenerator("step_")
outcome_id_gen = IDGenerator("out_")
metric_id_gen = IDGenerator("met_")
batch_id_gen = IDGenerator("batch_")