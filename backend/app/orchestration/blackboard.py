from typing import List
from sqlalchemy.orm import Session

from backend.app.models import Case, AgentType, AgentAnalysis
from backend.app.agents.base import get_agent
from backend.app.utils.logging import get_logger

logger = get_logger(__name__)


class Blackboard:
    def __init__(self, max_concurrency: int = 3):
        self.max_concurrency = max_concurrency
        self.agent_types = [
            AgentType.BANK_NETWORK,
            AgentType.CUSTOMER_BEHAVIOR,
            AgentType.UX_FUNNEL,
        ]

    def run_diagnosis_sync(self, case: Case, db: Session, correlation_id: str = None) -> List[AgentAnalysis]:
        """Synchronous version for use in non-async contexts."""
        results = []

        for agent_type in self.agent_types:
            try:
                agent = get_agent(agent_type)
                # Agent returns analysis without committing (db=None)
                analysis = agent.analyze(case, None, correlation_id)
                results.append(analysis)
            except Exception as e:
                logger.error(f"Agent {agent_type.value} failed", extra={"error": str(e)})
                analysis = AgentAnalysis(
                    case_id=case.id,
                    agent_type=agent_type,
                    hypothesis="unknown",
                    confidence=0.0,
                    reasoning=f"Agent execution failed: {e}",
                    evidence_summary={},
                    error=str(e),
                )
                results.append(analysis)

        # Now persist all analyses in a single transaction
        for analysis in results:
            db.add(analysis)
        db.commit()

        return results


def run_blackboard_diagnosis_sync(case: Case, db: Session, correlation_id: str = None) -> List[AgentAnalysis]:
    """Synchronous wrapper for blackboard diagnosis."""
    blackboard = Blackboard()
    return blackboard.run_diagnosis_sync(case, db, correlation_id)