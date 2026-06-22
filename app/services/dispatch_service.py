from uuid import UUID
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.dispatch import DispatchEngine

logger = logging.getLogger(__name__)

async def run_dispatch(roster_version_id: UUID, db_session: AsyncSession) -> dict:
    """
    Orchestrates the dispatch decision process.
    """
    engine = DispatchEngine(db_session)
    
    try:
        await engine.apply_dispatch(roster_version_id)
        
        # Determine if we should commit here or let caller handle it.
        # For evaluation harness (nested transaction), we must NOT commit.
        # UPDATE: User requires commit in service layer. Evaluation harness must handle it.
        # Checking with user requirements: "Service layer must own transaction control... await db_session.commit()"
        await db_session.commit()
        
        logger.info(f"Dispatch decisions committed for {len(engine.assignments)} assignments")
        
        # Summarize results
        summary = {
            "roster_version_id": roster_version_id,
            "total_assignments": len(engine.assignments),
            "go_count": 0,
            "no_go_count": 0,
            "sim_count": 0,
            "needs_review_count": 0
        }
        
        for a in engine.assignments:
            if a.weather_decision == 'GO': summary['go_count'] += 1
            elif a.weather_decision == 'NO_GO': summary['no_go_count'] += 1
            elif a.weather_decision == 'SIM': summary['sim_count'] += 1
            elif a.weather_decision == 'NEEDS_REVIEW': summary['needs_review_count'] += 1
            
        return summary
        
    except Exception as e:
        # Caller handles rollback
        logger.error(f"Dispatch run failed: {str(e)}")
        raise e
