# Postmortem & Lessons Learned

## Challenges

### 1. Constraint Solver Complexity
Mapping the "Disruption" logic to the CP-SAT model was the most complex engineering challenge. Initially, we considered re-solving the entire schedule, but this caused 100% churn (a completely new schedule). Implementing the "Locking" mechanism required carefully mapping existing `Assignment` UUIDs back to the solver's `(student, instructor, asset, slot)` tuple indices to enforce continuity.

### 2. Database Session Management in Async
Integrating `asyncpg` with `alembic` (migrations) and `FastAPI` dependency injection required strict session lifecycle management. Early iterations had "Task attached to a different loop" errors, which were resolved by using proper `async generator` dependencies and ensuring robust cleanup in `app/db/session.py`.

### 3. Circular Dependencies
The Orchestration layer imports services, which import core logic, which import models. We had to carefully structure the project (separating `core/`, `services/`, `orchestration/`, `db/`) to avoid circular imports, particularly with the Validator module.

## Key Decisions

*   **Deterministic Evaluation Harness**: Building the harness to run *inside* a nested transaction was a key win. It allows us to run the full integration test suite (Scheduler + Dispatch + Realloc) effectively "dry run" against the DB, ensuring high confidence in strict constraint handling without managing a separate test database infrastructure.
*   **LangGraph for Workflows**: Using LangGraph allowed us to decouple the "Process" (Step A -> Step B) from the "Logic". This makes adding a human-in-the-loop step (e.g., "Manager Approval" for a roster) trivial in the future.

## Future Improvements

1.  **Rule RAG**: Implement the actual embedding pipeline to allow the system to ingest PDF flight manuals and cite specific paragraphs when making dispatch decisions.
2.  **Performance Optimization**: The solver currently runs in a single process. For larger fleets (100+ aircraft), we would need to shard the problem space or increase the solver timeout.
3.  **Authentication**: Use logic for Role-Based Access Control (RBAC) to ensure only Dispatchers can trigger Reallocation.
