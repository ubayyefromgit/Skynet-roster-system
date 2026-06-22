from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
from typing import Dict, Any

from app.db.session import get_db
from evaluations.drive import run_evaluation_scenario

router = APIRouter()

class EvalRequest(BaseModel):
    scenario: str = Field(..., description="Name of the scenario to run")

class EvalResponse(BaseModel):
    scenario: str
    constraint_violations: int
    dispatch_accuracy: float
    churn_rate: float
    coverage_rate: float
    status: str
    details: Dict[str, Any]

@router.post("/run", response_model=EvalResponse, status_code=status.HTTP_200_OK)
async def trigger_evaluation(
    request: EvalRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Runs a deterministic evaluation scenario in an isolated transaction.
    Returns quantitative metrics on system performance.
    """
    try:
        result = await run_evaluation_scenario(request.scenario, db)
        return EvalResponse(**result)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Evaluation failed: {str(e)}"
        )
