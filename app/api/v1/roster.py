from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
from datetime import date
from uuid import UUID

from app.db.session import get_db
from app.services.roster_service import generate_roster

router = APIRouter()

class RosterRequest(BaseModel):
    start_date: date = Field(..., description="Start date of the roster period")
    end_date: date = Field(..., description="End date of the roster period")

class RosterResponse(BaseModel):
    roster_version_id: UUID
    status: str = "CREATED"

@router.post("/generate", response_model=RosterResponse, status_code=status.HTTP_201_CREATED)
async def generate_roster_endpoint(
    request: RosterRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Triggers the constrained database solver to generate a new roster.
    """
    try:
        roster_id = await generate_roster(request.start_date, request.end_date, db)
        return RosterResponse(roster_version_id=roster_id)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Roster generation failed: {str(e)}"
        )
