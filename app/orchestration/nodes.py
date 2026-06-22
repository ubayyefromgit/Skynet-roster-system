import logging
from uuid import UUID
from typing import Any, Dict, cast

from langchain_core.runnables import RunnableConfig

# Service Imports
from app.services.ingestion_service import run_ingestion
from app.services.roster_service import generate_roster
from app.services.dispatch_service import run_dispatch
from app.services.reallocation_service import run_reallocation
from app.orchestration.state import OrchestrationState

logger = logging.getLogger(__name__)

# Node functions must accept State and Config (containing valid DB session)

async def run_ingestion_node(state: OrchestrationState, config: RunnableConfig) -> OrchestrationState:
    try:
        logger.info("Node: Ingestion started")
        db_session = config["configurable"]["db_session"]
        payload = state.get("ingest_payload", {})
        source = payload.get("source", "orchestrator")
        data = payload.get("payload", {})
        
        result = await run_ingestion(data, source, db_session)
        
        return {**state, "ingest_summary": result}
    except Exception as e:
        logger.error(f"Node: Ingestion failed - {str(e)}")
        return {**state, "status": "FAILED", "error": str(e)}

from datetime import date, datetime

async def generate_roster_node(state: OrchestrationState, config: RunnableConfig) -> OrchestrationState:
    try:
        logger.info("Node: Roster Generation started")
        db_session = config["configurable"]["db_session"]
        params = state.get("roster_params", {})
        
        roster_id = await generate_roster(
            date.fromisoformat(str(params["start_date"])), 
            date.fromisoformat(str(params["end_date"])), 
            db_session
        )
        
        return {**state, "roster_version_id": roster_id}
    except Exception as e:
        logger.error(f"Node: Roster Gen failed - {str(e)}")
        return {**state, "status": "FAILED", "error": str(e)}

async def run_dispatch_node(state: OrchestrationState, config: RunnableConfig) -> OrchestrationState:
    try:
        logger.info("Node: Dispatch started")
        db_session = config["configurable"]["db_session"]
        
        # Determine which roster to dispatch
        # If reallocation ran, use new one. Else use original.
        target_roster_id = state.get("new_roster_version_id") or state.get("roster_version_id")
        
        if not target_roster_id:
            raise ValueError("No roster version ID available for dispatch")
            
        summary = await run_dispatch(target_roster_id, db_session)
        
        return {**state, "dispatch_summary": summary}
    except Exception as e:
        logger.error(f"Node: Dispatch failed - {str(e)}")
        return {**state, "status": "FAILED", "error": str(e)}

async def run_reallocation_node(state: OrchestrationState, config: RunnableConfig) -> OrchestrationState:
    try:
        logger.info("Node: Reallocation started")
        db_session = config["configurable"]["db_session"]
        params = state.get("realloc_params", {})
        
        # Explicit arguments required by service
        result = await run_reallocation(
            params["roster_version_id"],
            params["event_type"],
            params["entity_id"],
            datetime.fromisoformat(str(params["start_time"])),
            datetime.fromisoformat(str(params["end_time"])),
            db_session
        )
        
        return {**state, "new_roster_version_id": result["new_roster_version_id"]}
    except Exception as e:
        logger.error(f"Node: Reallocation failed - {str(e)}")
        return {**state, "status": "FAILED", "error": str(e)}

async def finalize_node(state: OrchestrationState, config: RunnableConfig) -> OrchestrationState:
    logger.info(f"Node: Finalizing workflow {state['workflow_type']}")
    if state["status"] != "FAILED":
         return {**state, "status": "COMPLETED"}
    return state
