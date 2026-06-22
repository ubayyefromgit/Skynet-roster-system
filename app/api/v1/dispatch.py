from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
from uuid import UUID

from app.db.session import get_db
from app.services.dispatch_service import run_dispatch

router = APIRouter()

class DispatchRequest(BaseModel):
    roster_version_id: UUID = Field(..., description="ID of the roster to evaluate")

class DispatchResponse(BaseModel):
    roster_version_id: UUID
    total_assignments: int
    go_count: int
    no_go_count: int
    sim_count: int
    needs_review_count: int

@router.post("/run", response_model=DispatchResponse, status_code=status.HTTP_200_OK)
async def trigger_dispatch(
    request: DispatchRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Triggers the dispatch decision engine for a given roster.
    Evaluates weather constraints and applies Go/No-Go/Sim decisions.
    """
    try:
        result = await run_dispatch(request.roster_version_id, db)
        return DispatchResponse(**result)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Dispatch failed: {str(e)}"
        )
