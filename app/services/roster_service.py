from datetime import date, datetime
from uuid import UUID, uuid4
import logging

from sqlalchemy.ext.asyncio import AsyncSession
from app.core.solver import RosterSolver
from app.db.models import RosterVersion, Assignment
from app.core.validator import validate_roster_constraints

logger = logging.getLogger(__name__)

async def generate_roster(
    start_date: date,
    end_date: date,
    db_session: AsyncSession
) -> UUID:
    """
    Orchestrates the deterministic roster generation process.
    1. Initialize Solver
    2. Load Inputs
    3. Build & Solve Model
    4. Validate & Save
    """
    try:
        solver = RosterSolver(db_session, start_date, end_date)
        
        # 1. Load Inputs
        await solver.load_inputs()
        
        # 2. Build Model
        solver.build_variables()
        solver.build_constraints()
        solver.build_objective()
        
        # 3. Solve
        solver.solve()
        
        # 4. Extract
        solution_data = solver.extract_solution()
        
        # 5. Save (Inlined to ensure FK linking and Service Layer Commit)
        # Create Roster Version
        roster_id = uuid4()
        roster = RosterVersion(
            id=roster_id,
            start_date=start_date,
            end_date=end_date,
            version_number=1, 
            correlation_id=uuid4(),
            change_reason="Initial Generation",
            is_published=False,
            created_at=datetime.utcnow()
        )
        db_session.add(roster)
        await db_session.flush()
        
        # Create Assignments
        assignments = []
        for d in solution_data:
            a = Assignment(
                id=uuid4(),
                roster_version_id=roster.id,
                student_id=d['student_id'],
                instructor_id=d['instructor_id'],
                asset_id=d['asset_id'],
                start_time=d['start_time'],
                end_time=d['end_time'],
                sortie_type=d['sortie_type'],
                status="SCHEDULED"
            )
            assignments.append(a)
            
        db_session.add_all(assignments)
        await db_session.flush() # Ensure persistence
        
        # Validate
        validate_roster_constraints(assignments)
        
        # Commit Transaction (Service Layer Responsibility)
        await db_session.commit()
        
        logger.info(f"Roster {roster_id} generated successfully with {len(solution_data)} assignments.")
        return roster_id

    except Exception as e:
        # Caller handles rollback
        logger.error(f"Roster generation failed: {str(e)}")
        raise e
