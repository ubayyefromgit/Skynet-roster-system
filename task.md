# Skynet Dynamic Roster & Dispatch System

## Overview
The Skynet Dynamic Roster and Dispatch System is a next-generation resource management platform designed for high-consequence environments (e.g., aviation training). It leverages constraint programming (CP-SAT), RAG-enhanced ingestion, and autonomous agents to manage complex scheduling, real-time dispatch decisions, and disruption handling.

## Architecture

The system is built on a modular, event-driven architecture powered by **LangGraph** orchestration.

### Core Modules

1.  **Ingestion Engine**: Parses unstructured inputs (PDF/CSV) using RAG principles to build structured entities (Students, Instructors, Assets).
2.  **OR-Tools Solver**: A high-performance constraint solver (Google OR-Tools CP-SAT) that generates optimal training rosters based on availability, qualifications, and resource constraints.
3.  **Dispatch Engine**: Evaluates "Go/No-Go" decisions for scheduled sorties in real-time. It checks weather minima, crew currency, and asset serviceability against live data.
4.  **Reallocation Engine**: Handles disruptions (e.g., "Student Sick", "Jet Broken") by running a localized replanning solver. It minimizes churn by locking unaffected assignments and only modifying impacted ones.
5.  **LangGraph Orchestration**: A directed cyclic graph (DAG) that manages the workflow lifecycle (Ingest -> Roster -> Dispatch -> Reallocation). It handles state persistence and error recovery.
6.  **FastAPI Layer**: Provides a RESTful interface for external systems to trigger workflows, query status, and retrieve schedules.
7.  **PostgreSQL + pgvector**: Relational storage for schedules and vector storage for RAG context.
8.  **Evaluation Harness**: A dedicated simulation framework (`evaluations/drive.py`) that tests the system against synthetic scenarios (e.g., "Basic Week", "Sickness Wave") to verify constraint satisfaction, dispatch accuracy, and reallocation efficiency.
9.  **Docker Deployment**: Containerized environment ensuring consistent execution across development and production.
10. **CI/CD Pipeline**: GitHub Actions workflow that automatically runs migrations, unit tests, and the evaluation harness on every push to ensure stability.

## Setup Instructions

### Docker Setup (Recommended)

To run the entire stack (App + DB) in containers:

```bash
cd docker
docker compose up --build
```

The API will be available at `http://localhost:8000`.

### Local Development Setup

Prerequisites: Python 3.11+, PostgreSQL running locally or via Docker.

1.  **Create Virtual Environment**:
    ```bash
    python -m venv venv
    venv\Scripts\activate  # Windows
    # source venv/bin/activate # Linux/Mac
    ```

2.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

3.  **Apply Database Migrations**:
    ```bash
    alembic upgrade head
    ```

4.  **Run Application**:
    ```bash
    uvicorn app.main:app --reload
    ```

## API Access

Interactive API documentation (Swagger UI) is available at:

```
http://127.0.0.1:8000/docs
```

### Key Endpoints:
-   `POST /api/v1/workflow/run`: Trigger a workflow (ROSTER, DISPATCH, REALLOCATION).
-   `POST /api/v1/ingest/`: Upload training documents.
-   `GET /api/v1/roster/{id}`: Retrieve a specific roster version.

## Evaluation

To verify system logic and performance, run the built-in evaluation harness:

```bash
python -m evaluations.drive basic_week
```

This runs a simulated week scenario and outputs metrics:
-   **Constraint Violations**: Should be 0.
-   **Dispatch Accuracy**: Measures correct Go/No-Go decisions.
-   **Churn Rate**: Measures stability during reallocation.

## CI/CD Pipeline

The project uses **GitHub Actions** for continuous integration. The pipeline (`.github/workflows/ci_cd.yaml`) performs the following checks on every push to `main`:

1.  **Linting**: Ensures code quality.
2.  **Migrations**: Verifies database schema upgrades run without error.
3.  **Unit Tests**: Runs `pytest` suite.
4.  **Evaluation Harness**: Executes `evaluations.drive` to functionally verify the solver and engines.
5.  **Docker Build**: Confirms the container image builds successfully.
