from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
from uuid import UUID
from datetime import datetime

from app.db.session import get_db
from app.services.reallocation_service import run_reallocation

router = APIRouter()

class ReallocationRequest(BaseModel):
    roster_version_id: UUID = Field(..., description="The current roster version to modify")
    event_type: str = Field(..., description="Type of disruption: STUDENT, INSTRUCTOR, ASSET, WEATHER")
    entity_id: UUID = Field(..., description="ID of the affected entity")
    start_time: datetime = Field(..., description="Start of unavailable window")
    end_time: datetime = Field(..., description="End of unavailable window")

class ReallocationResponse(BaseModel):
    status: str
    old_roster_version_id: UUID
    new_roster_version_id: UUID
    changes_detected: int

@router.post("/reallocate", response_model=ReallocationResponse, status_code=status.HTTP_200_OK)
async def trigger_reallocation(
    request: ReallocationRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Triggers the Reallocation Engine to handle a disruption.
    Minimizes churn by locking unaffected assignments.
    """
    try:
        result = await run_reallocation(
            request.roster_version_id,
            request.event_type,
            request.entity_id,
            request.start_time,
            request.end_time,
            db
        )
        return ReallocationResponse(**result)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Reallocation failed: {str(e)}"
        )
