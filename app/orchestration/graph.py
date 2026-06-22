from langgraph.graph import StateGraph, END
from app.orchestration.state import OrchestrationState
from app.orchestration.nodes import (
    run_ingestion_node,
    generate_roster_node,
    run_dispatch_node,
    run_reallocation_node,
    finalize_node
)

def route_workflow(state: OrchestrationState) -> str:
    """Deterministic routing based on workflow type."""
    if state["status"] == "FAILED":
        return "finalize"
        
    wf_type = state["workflow_type"]
    if wf_type == "INGEST":
        return "run_ingestion"
    elif wf_type == "ROSTER":
        return "generate_roster"
    elif wf_type == "REALLOCATION":
        return "run_reallocation"
    return "finalize"

def route_post_roster(state: OrchestrationState) -> str:
    if state["status"] == "FAILED": return "finalize"
    return "run_dispatch"

def route_post_realloc(state: OrchestrationState) -> str:
    if state["status"] == "FAILED": return "finalize"
    return "run_dispatch"

# Graph Construction
workflow = StateGraph(OrchestrationState)

# Add Nodes
workflow.add_node("run_ingestion", run_ingestion_node)
workflow.add_node("generate_roster", generate_roster_node)
workflow.add_node("run_reallocation", run_reallocation_node)
workflow.add_node("run_dispatch", run_dispatch_node)
workflow.add_node("finalize", finalize_node)

# Entry Point Router
workflow.set_conditional_entry_point(
    route_workflow,
    {
        "run_ingestion": "run_ingestion",
        "generate_roster": "generate_roster",
        "run_reallocation": "run_reallocation",
        "finalize": "finalize"
    }
)

# Ingestion Flow
workflow.add_edge("run_ingestion", "finalize")

# Roster Flow (Roster -> Dispatch -> Finalize)
workflow.add_conditional_edges(
    "generate_roster",
    route_post_roster,
    {
        "run_dispatch": "run_dispatch",
        "finalize": "finalize"
    }
)

# Reallocation Flow (Realloc -> Dispatch -> Finalize)
workflow.add_conditional_edges(
    "run_reallocation",
    route_post_realloc,
    {
        "run_dispatch": "run_dispatch",
        "finalize": "finalize"
    }
)

# Dispatch -> Finalize
workflow.add_edge("run_dispatch", "finalize")

# Finalize -> END
workflow.add_edge("finalize", END)

# Compile
app_graph = workflow.compile()
