from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
import uuid

from backend.app.database import get_db
from backend.app.orchestration.batch_runner import run_batch_recovery, get_batch_status

router = APIRouter()


class RunBatchRequest(BaseModel):
    case_ids: Optional[List[str]] = Field(default=None)
    limit: Optional[int] = Field(default=None, ge=1, le=500)
    run_id: Optional[str] = Field(default=None)


class RunBatchResponse(BaseModel):
    success: bool
    run_id: str
    message: str
    cases_queued: int


class BatchStatusResponse(BaseModel):
    run_id: str
    status: str
    total_cases: int
    processed_cases: int
    succeeded_cases: int
    failed_cases: int
    escalated_cases: int
    total_recovered: float
    started_at: datetime
    completed_at: Optional[datetime]
    current_case_id: Optional[str]


@router.post("/batch/run", response_model=RunBatchResponse)
async def run_batch(request: RunBatchRequest):
    run_id = request.run_id or str(uuid.uuid4())
    try:
        # Run synchronously to avoid session conflicts with background tasks
        run_batch_recovery(run_id, request.case_ids, request.limit)
        status = get_batch_status(run_id)
        cases_queued = status.get("total_cases", 0) if status else 0
        return RunBatchResponse(
            success=True,
            run_id=run_id,
            message="Batch recovery completed",
            cases_queued=cases_queued,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/batch/{run_id}", response_model=BatchStatusResponse)
async def get_batch(run_id: str):
    status = get_batch_status(run_id)
    if not status:
        raise HTTPException(status_code=404, detail="Batch run not found")
    return status


@router.get("/batch/{run_id}/cases")
async def get_batch_cases(run_id: str, skip: int = 0, limit: int = 50):
    from backend.app.orchestration.batch_runner import get_batch_cases
    cases = get_batch_cases(run_id, skip, limit)
    if cases is None:
        raise HTTPException(status_code=404, detail="Batch run not found")
    return {"run_id": run_id, "cases": cases}