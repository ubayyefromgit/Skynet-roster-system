from uuid import uuid4, UUID
from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.orchestration.graph import app_graph
from app.orchestration.state import OrchestrationState

async def run_workflow(
    workflow_type: str, 
    payload: Dict[str, Any], 
    db_session: AsyncSession
) -> Dict[str, Any]:
    """
    Executes the orchestration graph for a specific workflow.
    """
    correlation_id = uuid4()
    
    # Initialize State
    initial_state: OrchestrationState = {
        "correlation_id": correlation_id,
        "workflow_type": workflow_type,
        "status": "RUNNING",
        "ingest_payload": payload if workflow_type == "INGEST" else None,
        "roster_params": payload if workflow_type == "ROSTER" else None,
        "realloc_params": payload if workflow_type == "REALLOCATION" else None,
        "roster_version_id": None,
        "new_roster_version_id": None,
        "ingest_summary": None,
        "dispatch_summary": None,
        "error": None
    }
    
    # Run Graph
    # Pass db_session in 'configurable' dict which LangChain/Graph often uses for runtime context
    config = {"configurable": {"db_session": db_session}}
    
    final_state = await app_graph.ainvoke(initial_state, config=config)
    
    return {
        "correlation_id": final_state["correlation_id"],
        "status": final_state["status"],
        "error": final_state.get("error"),
        "roster_version_id": final_state.get("roster_version_id"),
        "new_roster_version_id": final_state.get("new_roster_version_id"),
        "ingest_summary": final_state.get("ingest_summary"),
        "dispatch_summary": final_state.get("dispatch_summary")
    }
