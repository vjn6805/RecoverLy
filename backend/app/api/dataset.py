from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from pydantic import BaseModel, Field
from typing import Optional, List
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.services.dataset_service import (
    generate_synthetic_dataset,
    load_dataset_to_database,
    reset_database,
    get_dataset_stats,
)

router = APIRouter()


class GenerateDatasetRequest(BaseModel):
    size: int = Field(default=300, ge=1, le=1000)
    seed: Optional[int] = Field(default=None)


class GenerateDatasetResponse(BaseModel):
    success: bool
    message: str
    records_generated: int
    file_path: Optional[str] = None


class LoadDatasetResponse(BaseModel):
    success: bool
    message: str
    records_loaded: int


class ResetResponse(BaseModel):
    success: bool
    message: str


class DatasetStatsResponse(BaseModel):
    total_cases: int
    by_case_type: dict
    by_failure_code: dict
    total_amount: float


@router.post("/dataset/generate", response_model=GenerateDatasetResponse)
async def generate_dataset(request: GenerateDatasetRequest):
    try:
        result = generate_synthetic_dataset(size=request.size, seed=request.seed)
        return GenerateDatasetResponse(
            success=True,
            message=f"Generated {result['records_generated']} synthetic records",
            records_generated=result["records_generated"],
            file_path=result["file_path"],
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/dataset/load", response_model=LoadDatasetResponse)
async def load_dataset(background_tasks: BackgroundTasks):
    try:
        result = load_dataset_to_database()
        return LoadDatasetResponse(
            success=True,
            message=f"Loaded {result['records_loaded']} records into database",
            records_loaded=result["records_loaded"],
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/dataset/reset", response_model=ResetResponse)
async def reset_db():
    try:
        reset_database()
        return ResetResponse(success=True, message="Database reset successfully")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/dataset/stats", response_model=DatasetStatsResponse)
async def dataset_stats(db: Session = Depends(get_db)):
    try:
        stats = get_dataset_stats(db)
        return DatasetStatsResponse(**stats)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))