from uuid import UUID
from datetime import datetime, timezone
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import update

from app.core.reallocation import ReallocationEngine
from app.db.models import RosterVersion, AuditLog as DBAuditLog

logger = logging.getLogger(__name__)

async def run_reallocation(
    roster_version_id: UUID,
    event_type: str,
    entity_id: UUID,
    start_time: datetime,
    end_time: datetime,
    db_session: AsyncSession
) -> dict:
    """
    Orchestrates disruption handling and replanning.
    """
    # Fix: Ensure timestamps are timezone-aware (UTC)
    if start_time.tzinfo is None:
        start_time = start_time.replace(tzinfo=timezone.utc)
    
    if end_time.tzinfo is None:
        end_time = end_time.replace(tzinfo=timezone.utc)

    engine = ReallocationEngine(db_session)
    try:
        # 1. Load context
        await engine.load_existing_roster(roster_version_id)
        
        # 2. Identify affected
        affected, unaffected = engine.identify_affected_assignments(
            event_type, entity_id, start_time, end_time
        )
        logger.info(f"Reallocation: {len(affected)} affected, {len(unaffected)} preserved.")
        
        if not affected:
            logger.info("No assignments affected by disruption. No changes needed.")
            return {
                "status": "NO_CHANGE",
                "old_roster_version_id": roster_version_id,
                "new_roster_version_id": roster_version_id,
                "changes_detected": 0
            }

        # 3. Run Solver with Locks
        # Need dates from roster version
        r_start = engine.roster_version.start_date.date()
        r_end = engine.roster_version.end_date.date()
        
        new_roster_id = await engine.run_reallocation_solver(unaffected, r_start, r_end)
        
        # 4. Update Metadata keys
        # Set parent_version_id and reason
        stmt = update(RosterVersion).where(RosterVersion.id == new_roster_id).values(
            parent_version_id=roster_version_id,
            change_reason=f"Reallocation: {event_type} on {entity_id}",
            correlation_id=engine.roster_version.correlation_id # Maintain trace
        )
        await db_session.execute(stmt)
        
        # 5. Commit
        await db_session.commit()
        
        return {
            "status": "SUCCESS",
            "old_roster_version_id": roster_version_id,
            "new_roster_version_id": new_roster_id,
            "changes_detected": len(affected) # Simplified metric
        }

    except Exception as e:
        await db_session.rollback()
        logger.error(f"Reallocation failed: {str(e)}")
        raise e
