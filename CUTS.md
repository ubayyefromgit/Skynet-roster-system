# Cut Features & Trade-offs

Due to time constraints and the prioritization of a robust core architecture, the following features were simplified or omitted:

## 1. Advanced Optimization Heuristics
*   **Cut**: Multi-objective optimization (e.g., balancing instructor workload vs. student progress perfectly).
*   **Current State**: The solver maximizes the total number of sorties, weighted slightly by student phase. It does not perform complex load balancing.

## 2. Real-Time Weather Streaming
*   **Cut**: Integration with live NOAA/METAR APIs.
*   **Current State**: Weather is retrieved from a deterministic `WeatherCache` table. In a real deployment, a background worker would populate this cache. We assume the cache is pre-populated for the evaluation.

## 3. RAG-Based Rule Explanation
*   **Cut**: The full Vector DB (pgvector) implementation for retrieving rule citations.
*   **Current State**: A stubbed `retrieve_citations` function returns static reference strings. The architecture for RAG (LangGraph orchestration) is in place, but the embedding pipeline was not fully implemented.

## 4. Multi-Base Support
*   **Cut**: Handling time zones and asset transfer between multiple operating bases.
*   **Current State**: The system assumes a single operating base with a unified time zone.

## 5. UI Dashboard
*   **Cut**: A frontend React/Next.js interface.
*   **Current State**: Interaction is entirely via the FastAPI Swagger UI (`/docs`) and API endpoints.
