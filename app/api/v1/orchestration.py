from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional
from uuid import UUID

from app.db.session import get_db
from app.services.orchestration_service import run_workflow

router = APIRouter()

class WorkflowRequest(BaseModel):
    workflow_type: str = Field(..., description="INGEST, ROSTER, or REALLOCATION")
    payload: Dict[str, Any] = Field(..., description="Parameters required for the specific workflow")

class WorkflowResponse(BaseModel):
    correlation_id: UUID
    status: str
    error: Optional[str] = None
    roster_version_id: Optional[UUID] = None
    new_roster_version_id: Optional[UUID] = None
    ingest_summary: Optional[Dict[str, Any]] = None
    dispatch_summary: Optional[Dict[str, Any]] = None

@router.post("/run", response_model=WorkflowResponse, status_code=status.HTTP_200_OK)
async def trigger_workflow(
    request: WorkflowRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Triggers a multi-step orchestration workflow.
    Coordinates Ingestion, Roster Generation, Dispatch, and Reallocation.
    """
    # Basic input validation
    valid_types = ["INGEST", "ROSTER", "REALLOCATION"]
    if request.workflow_type not in valid_types:
        raise HTTPException(status_code=400, detail=f"Invalid workflow type. Must be one of {valid_types}")

    try:
        result = await run_workflow(request.workflow_type, request.payload, db)
        return WorkflowResponse(**result)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Workflow failed: {str(e)}"
        )
