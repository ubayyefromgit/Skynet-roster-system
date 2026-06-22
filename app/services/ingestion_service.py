from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.ingestion import (
    compute_run_hash, detect_changes, store_ingestion_run,
    ingest_students, ingest_instructors, ingest_assets, ingest_availability
)
import logging

logger = logging.getLogger(__name__)

async def run_ingestion(
    payload: Dict[str, Any], 
    source: str, 
    db_session: AsyncSession
) -> Dict[str, Any]:
    """
    Orchestrates the ingestion process.
    1. Compute Hash
    2. Check for existence (Idempotency)
    3. If new, execute ingestion of all entities
    4. Commit and Log
    """
    run_hash = compute_run_hash(payload)
    
    # Check for existing run (Idempotency)
    if not await detect_changes(run_hash, db_session):
        logger.info(f"Ingestion run {run_hash} skipped: No changes detected.")
        return {
            "status": "NO_CHANGE",
            "run_hash": run_hash,
            "items_processed": 0
        }

    items_processed = 0
    diff_log = {}

    try:
        # Ingest Students
        if 'students' in payload:
            count = await ingest_students(payload['students'], db_session)
            items_processed += count
            diff_log['students_count'] = count

        # Ingest Instructors
        if 'instructors' in payload:
            count = await ingest_instructors(payload['instructors'], db_session)
            items_processed += count
            diff_log['instructors_count'] = count

        # Ingest Assets
        if 'assets' in payload:
            count = await ingest_assets(payload['assets'], db_session)
            items_processed += count
            diff_log['assets_count'] = count
            
        # Ingest Availability
        if 'availability' in payload:
            count = await ingest_availability(payload['availability'], db_session)
            items_processed += count
            diff_log['availability_count'] = count

        # Record Run
        await store_ingestion_run(
            run_hash=run_hash,
            source=source,
            status="SUCCESS",
            items_processed=items_processed,
            diff_json=diff_log,
            session=db_session
        )

        await db_session.commit()
        logger.info(f"Ingestion run {run_hash} completed successfully. {items_processed} items processed.")
        
        return {
            "status": "SUCCESS",
            "run_hash": run_hash,
            "items_processed": items_processed
        }

    except Exception as e:
        await db_session.rollback()
        logger.error(f"Ingestion run {run_hash} failed: {str(e)}")
        # Optionally record failed run if needed, but here we rollback to keep clean state
        # In a real system, we might want to insert a FAILED record in a separate transaction.
        raise e
