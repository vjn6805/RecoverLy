import asyncio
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

    async def run_diagnosis(self, case: Case, db: Session, correlation_id: str = None) -> List[AgentAnalysis]:
        semaphore = asyncio.Semaphore(self.max_concurrency)

        async def run_agent(agent_type: AgentType) -> AgentAnalysis:
            async with semaphore:
                agent = get_agent(agent_type)
                return await agent.analyze_async(case, db, correlation_id)

        tasks = [run_agent(at) for at in self.agent_types]
        analyses = await asyncio.gather(*tasks, return_exceptions=True)

        results = []
        for i, result in enumerate(analyses):
            if isinstance(result, Exception):
                logger.error(f"Agent {self.agent_types[i].value} failed", extra={"error": str(result)})
                analysis = AgentAnalysis(
                    case_id=case.id,
                    agent_type=self.agent_types[i],
                    hypothesis="unknown",
                    confidence=0.0,
                    reasoning=f"Agent execution failed: {result}",
                    evidence_summary={},
                    error=str(result),
                )
                db.add(analysis)
                results.append(analysis)
            else:
                results.append(result)

        db.commit()
        return results


async def run_blackboard_diagnosis(case: Case, db: Session, correlation_id: str = None) -> List[AgentAnalysis]:
    blackboard = Blackboard()
    return await blackboard.run_diagnosis(case, db, correlation_id)