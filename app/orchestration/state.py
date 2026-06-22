from typing import TypedDict, Optional, Dict, Any
from uuid import UUID
from datetime import datetime

class OrchestrationState(TypedDict):
    """
    State context for LangGraph execution.
    Persists data across node transitions.
    """
    correlation_id: UUID
    workflow_type: str # INGEST, ROSTER, REALLOCATION
    status: str # RUNNING, COMPLETED, FAILED
    
    # Input Payloads
    ingest_payload: Optional[Dict[str, Any]]
    roster_params: Optional[Dict[str, Any]] # start_date, end_date
    realloc_params: Optional[Dict[str, Any]] # event_type, entity_id, start, end
    
    # Execution Artifacts
    roster_version_id: Optional[UUID]
    new_roster_version_id: Optional[UUID]
    
    # Result Summaries
    ingest_summary: Optional[Dict[str, Any]]
    dispatch_summary: Optional[Dict[str, Any]]
    
    error: Optional[str]
    
    # DB Session is injected via valid dependency injection pattern in 
    # the node runner context, not stored in serializable state directly if possible,
    # OR we pass session in config. For LangGraph in FastAPI, usually we bind 
    # session to the graph run config or valid context var.
    # To keep state pure TypedDict, we won't store session here.
