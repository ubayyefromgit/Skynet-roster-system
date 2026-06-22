# Skynet Dynamic Roster + Dispatch System

A production-grade, deterministic AI agent system for aviation scheduling and dispatch.

## Overview

Skynet is a deterministic scheduling and dispatch engine designed to manage complex aviation training rosters. It uses **OR-Tools CP-SAT** for constraint solving, **FastAPI** for service orchestration, and **PostgreSQL** for persistent state. The system is fully containerized and includes a comprehensive evaluation harness to ensure safety and correctness.

### Key Features

*   **Deterministic Scheduling**: Uses Google OR-Tools CP-SAT to generate optimal rosters that strictly adhere to improved constraints (no double-bookings, instructor qualifications, asset availability).
*   **Weather-Aware Dispatch**: Deterministic rule engine evaluates weather minima against student phases to issue GO/NO_GO decisions.
*   **Dynamic Reallocation**: Handles disruptions (e.g., aircraft maintenance, sick instructor) by re-optimizing the schedule with minimal churn, locking unaffected flights.
*   **Auditability**: Full history of every roster change, dispatch decision, and ingestion event is logged with correlation IDs.
*   **Evaluation Harness**: Integrated testing suite that quantitatively validates constraint safety, dispatch accuracy, and reallocation stability.

## Architecture

The system follows a modular, event-driven architecture:

1.  **Ingestion Service**: Deterministically loads and hashes input data (Students, Instructors, Assets) to ensure idempotency.
2.  **Roster Service**: Orchestrates the CP-SAT solver to produce valid assignment sets.
3.  **Dispatch Service**: Applies weather rules to assignments and performs simulator substitution.
4.  **Reallocation Service**: Handles disruptions by locking safe assignments and re-solving only the affected slots.
5.  **Agent Orchestration**: A `LangGraph` workflow layer coordinates these services into high-level workflows.
6.  **Database**: PostgreSQL 15 stores all state, including versioned rosters and audit logs.
7.  **Cache**: Redis 7 stores weather data for high-speed, deterministic retrieval.

## Setup & Deployment

The entire system is containerized.

### Prerequisites

*   Docker & Docker Compose

### Running the System

```bash
cd docker
docker compose up --build
```

This will start:
*   PostgreSQL (Port 5432)
*   Redis (Port 6379)
*   FastAPI Application (Port 8000)

Database migrations (`alembic upgrade head`) run automatically on startup.

## API Documentation

Interactive docs available at: `http://localhost:8000/docs`

### 1. Ingestion
**POST** `/api/v1/ingest/run`
Loads raw data into the system.
```json
{
  "source": "manual_upload",
  "payload": {
    "students": [...],
    "instructors": [...]
  }
}
```

### 2. Roster Generation
**POST** `/api/v1/roster/generate`
Triggers the constraint solver.
```json
{
  "start_date": "2023-10-23",
  "end_date": "2023-10-29"
}
```

### 3. Dispatch
**POST** `/api/v1/dispatch/run`
Evaluates weather rules for a roster.
```json
{
  "roster_version_id": "uuid-..."
}
```

### 4. Reallocation
**POST** `/api/v1/reallocation/reallocate`
Handles a disruption event.
```json
{
  "roster_version_id": "uuid-...",
  "event_type": "AIRCRAFT",
  "entity_id": "uuid-...",
  "start_time": "2023-10-23T08:00:00",
  "end_time": "2023-10-23T12:00:00"
}
```

### 5. Orchestration Workflow
**POST** `/api/v1/workflow/run`
Runs a multi-step process (e.g., Generate -> Dispatch).
```json
{
  "workflow_type": "ROSTER",
  "payload": { "start_date": "...", "end_date": "..." }
}
```

### 6. Evaluation
**POST** `/api/v1/eval/run`
Runs the evaluation harness on a test scenario.
```json
{
  "scenario": "basic_week"
}
```

## Development

Local testing using `pytest`:

```bash
pip install -r requirements.txt
pytest tests/
```

Run the deterministic evaluation harness manually:

```bash
python -m evaluations.drive basic_week
```
