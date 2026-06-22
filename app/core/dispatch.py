import logging
from uuid import UUID
from datetime import datetime
from typing import List, Dict, Tuple

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, and_
from sqlalchemy.orm import selectinload, joinedload

from app.db.models import (
    Assignment, RosterVersion, Student, Asset, Instructor, AuditLog,
    InstructorAvailability, AssetAvailability
)
from app.core.weather import get_weather
from app.core.weather_minima import get_minima, evaluate_weather_against_minima
from app.rag.retrieval import retrieve_citations

logger = logging.getLogger(__name__)

class DispatchEngine:
    def __init__(self, db_session: AsyncSession):
        self.db = db_session
        self.assignments: List[Assignment] = []
        self.decision_log: List[Dict] = []
        
    async def load_roster_assignments(self, roster_version_id: UUID):
        """Loads all assignments for the given roster version."""
        stmt = select(Assignment).where(
            Assignment.roster_version_id == roster_version_id
        ).options(
            selectinload(Assignment.student),
            selectinload(Assignment.asset),
            selectinload(Assignment.instructor)
        )
        
        result = await self.db.execute(stmt)
        self.assignments = result.scalars().all()
        logger.info(f"Loaded {len(self.assignments)} assignments for roster {roster_version_id}")

    async def _find_sim_substitute(self, original_assignment: Assignment) -> Tuple[bool, str, UUID, UUID]:
        """
        Attempts to find a simulator substitution.
        Returns: (Success, Reason, NewAssetID, NewInstructorID)
        """
        # 1. Find Available Simulator
        # Query for Sims that are available during the slot
        sim_stmt = select(Asset).where(
            Asset.type == 'SIMULATOR',
            Asset.status == 'AVAILABLE'
        )
        sim_result = await self.db.execute(sim_stmt)
        simulators = sim_result.scalars().all()
        
        # Filter for availability (naive check against Assignment table overlaps)
        # In robust impl, check AssetAvailability and other Assignments
        candidate_sim = None
        for sim in simulators:
            # Check for conflict in this time slot
            conflict = await self.db.execute(
                select(Assignment).where(
                    Assignment.asset_id == sim.id,
                    Assignment.start_time < original_assignment.end_time,
                    Assignment.end_time > original_assignment.start_time
                )
            )
            if not conflict.scalar_one_or_none():
                candidate_sim = sim
                break
        
        if not candidate_sim:
            return False, "No SIM available", None, None

        # 2. Check Instructor Sim Quals
        instructor = await self.db.get(Instructor, original_assignment.instructor_id)
        if instructor.simulator_qualified:
            return True, "Instructor Sim Qualified", candidate_sim.id, instructor.id
        
        # 3. If original instr not qualified, try find another? 
        # For this logic, we'll strict to keeping instructor if possible or failing.
        # Let's say we only swap asset for now to keep it simple and deterministic.
        return False, "Instructor not Sim Qualified", None, None

    async def evaluate_assignment(self, assignment: Assignment):
        """
        Evaluates a single assignment.
        1. Get Weather
        2. Get Minima
        3. Determine Go/No-Go
        4. If No-Go, Try Sim Substitution
        """
        if assignment.asset.type == 'SIMULATOR':
            # Sim is always GO unless maintenance (handled in scheduler)
            assignment.weather_decision = 'GO'
            return

        # 1. Get Weather (Assume ICAO from... Asset location? Or Base default? Using 'KFOO' for generic base)
        weather = await get_weather('KFOO', assignment.start_time, assignment.end_time, self.db)
        
        if not weather:
            assignment.weather_decision = 'NEEDS_REVIEW'
            self.decision_log.append({
                "assignment_id": assignment.id, 
                "reason": "Missing weather data"
            })
            return

        # 2. Get Minima
        minima = get_minima(assignment.student.phase, assignment.sortie_type)
        
        # 3. Evaluate
        decision = evaluate_weather_against_minima(weather, minima)
        
        new_decision = decision
        changes = {}
        
        # 4. Substitution Logic
        if decision == 'NO_GO':
            success, reason, new_asset_id, new_instr_id = await self._find_sim_substitute(assignment)
            if success:
                new_decision = 'SIM'
                # STAGE CHANGES - DO NOT COMMIT YET
                changes['old_asset_id'] = assignment.asset_id
                changes['new_asset_id'] = new_asset_id
                assignment.asset_id = new_asset_id
                # assignment.weather_decision set later
                self.decision_log.append({
                    "assignment_id": assignment.id,
                    "action": "SUBSTITUTION",
                    "reason": reason
                })
        
        assignment.weather_decision = new_decision
        
        # Audit Log
        if changes or decision != 'GO': # Log significant events
             self.db.add(AuditLog(
                id=UUID(int=0), # Placeholder, uuid4() in default
                entity_type="assignment", 
                entity_id=assignment.id, 
                action="UPDATE", 
                changes={
                    "weather_decision": new_decision, 
                    "weather_data": weather, 
                    "minima": str(minima),
                    **changes
                }, 
                performed_by="DISPATCH_ENGINE"
            ))

    async def apply_dispatch(self, roster_version_id: UUID):
        """Executes full dispatch run on a roster."""
        await self.load_roster_assignments(roster_version_id)
        
        for assignment in self.assignments:
            await self.evaluate_assignment(assignment)
            
        await self.db.flush() 
        # Commit handled by service
