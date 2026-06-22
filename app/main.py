import logging
import time
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.db.session import engine
# Import Routers
from app.api.v1 import ingest, roster, dispatch, reallocation, orchestration

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("skynet_api")

app = FastAPI(
    title="Skynet Dynamic Roster Dispatch API",
    description="Deterministic AI Agent System for Aviation Scheduling and Dispatch",
    version="1.0.0",
)

# Middleware: CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Middleware: Request Logging
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    
    logger.info(
        f"Path: {request.url.path} Method: {request.method} Status: {response.status_code} Duration: {process_time:.4f}s"
    )
    return response

# Global Exception Handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global Exception: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"status": "error", "message": "Internal Server Error"},
    )

# Lifecycle Events
@app.on_event("startup")
async def startup_event():
    logger.info("Application starting up...")
    # Verify DB connectivity
    async with engine.begin() as conn:
        logger.info("Database connection verify: SUCCESS")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Application shutting down...")
    await engine.dispose()
    logger.info("Database connection closed.")

# Health Check
@app.get("/health", status_code=status.HTTP_200_OK)
async def health_check():
    return {"status": "healthy"}

# Register Routers
app.include_router(ingest.router, prefix="/api/v1/ingest", tags=["Ingestion"])
app.include_router(roster.router, prefix="/api/v1/roster", tags=["Roster"])
app.include_router(dispatch.router, prefix="/api/v1/dispatch", tags=["Dispatch"])
app.include_router(reallocation.router, prefix="/api/v1/reallocation", tags=["Reallocation"])
app.include_router(orchestration.router, prefix="/api/v1/workflow", tags=["Orchestration"])

from app.api.v1 import eval as eval_router
app.include_router(eval_router.router, prefix="/api/v1/eval", tags=["Evaluation"])

logger.info("All routers registered successfully.")
