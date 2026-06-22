from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
from typing import Dict, Any

from app.db.session import get_db
from app.services.ingestion_service import run_ingestion

router = APIRouter()

class IngestionRequest(BaseModel):
    source: str = Field(..., description="Source identifier for the data (e.g., 's3-bucket-daily')")
    payload: Dict[str, Any] = Field(..., description="The complete data payload including students, instructors, assets")

class IngestionResponse(BaseModel):
    status: str
    run_hash: str
    items_processed: int

@router.post("/run", response_model=IngestionResponse, status_code=status.HTTP_200_OK)
async def trigger_ingestion(
    request: IngestionRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Triggers a data ingestion run. 
    Computed hash ensures idempotency.
    """
    try:
        result = await run_ingestion(request.payload, request.source, db)
        return IngestionResponse(**result)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ingestion failed: {str(e)}"
        )
