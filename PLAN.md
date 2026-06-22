# Implementation Plan & Architecture Decisions

## Design Goals

1.  **Determinism**: The system must produce identical outputs for identical inputs. This ruled out using LLMs for core scheduling logic.
2.  **Auditability**: Every decision (schedule creation, weather Go/No-Go, change due to disruption) must be traceable.
3.  **Constraint Safety**: Hard constraints (safety, qualifications) must never be violated.
4.  **Resilience**: The system must maximize sortie generation even under disruption (Minimum Churn).

## Technology Selection

*   **FastAPI**: Selected for robust, async performance and automatic OpenAPI documentation. Strict typing with Pydantic ensures data integrity at the ingress.
*   **Google OR-Tools (CP-SAT)**: Chosen as the solver engine. It is the industry standard for constraint programming. Unlike heuristics or LLMs, it guarantees constraint satisfaction if a solution exists.
*   **PostgreSQL**: relational integrity was critical for the complex relationships between Students, Instructors, Assets, and Assignments.
*   **LangGraph**: Used for the orchestration layer to define stateful, fault-tolerant workflows (Ingestion -> Roster -> Dispatch) without hardcoding monolithic controller logic.

## Architecture Decisions

### Deterministic Solver
We implemented a strict separation between "Decisioning" (OR-Tools) and "Orchestration" (FastAPI). The solver is pure logic; it reads state from the DB and outputs a solution. It does not make external API calls or use random seeds (fixed seed 42).

### Weather Dispatch
Dispatch logic is rule-based, not AI-based. We compare cached weather data against defined minima tables. This ensures that safety-critical decisions are explainable and reproducible.

### Reallocation Strategy
To minimize churn, the Reallocation Engine uses a "locking" strategy. When a disruption occurs, we identify all *unaffected* assignments and apply them as hard constraints (`model.Add(variable == 1)`) in the solver. The solver then only optimizes the remaining search space.

### Evaluation Strategy
We built a standalone harness that runs in an isolated transaction. It seeds mock data, runs the actual service logic, computes metrics (Constraint Violations, Accuracy, Churn), and then rolls back the transaction. This allows us to run safe, destructive tests against the production codebase logic without polluting the database.
