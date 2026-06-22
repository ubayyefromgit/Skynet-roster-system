import logging
from typing import List, Dict, Tuple, Optional
from uuid import UUID, uuid4
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_

from app.db.models import (
    RosterVersion, Assignment, AuditLog,
    StudentAvailability, InstructorAvailability, AssetAvailability
)
from app.core.solver import RosterSolver
# from app.core.validator import validate_roster_constraints # Circular import risk, handle in service or use local import

logger = logging.getLogger(__name__)

class ReallocationEngine:
    def __init__(self, db_session: AsyncSession):
        self.db = db_session
        self.existing_assignments: List[Assignment] = []
        self.roster_version: Optional[RosterVersion] = None

    async def load_existing_roster(self, roster_version_id: UUID):
        """Loads the base roster context."""
        self.roster_version = await self.db.get(RosterVersion, roster_version_id)
        if not self.roster_version:
            raise ValueError(f"Roster version {roster_version_id} not found.")
            
        stmt = select(Assignment).where(Assignment.roster_version_id == roster_version_id)
        result = await self.db.execute(stmt)
        self.existing_assignments = result.scalars().all()
        logger.info(f"Loaded {len(self.existing_assignments)} assignments for reallocation.")

    def identify_affected_assignments(
        self, 
        entity_type: str, # STUDENT, INSTRUCTOR, ASSET, WEATHER
        entity_id: Optional[UUID], 
        start_time: datetime, 
        end_time: datetime
    ) -> Tuple[List[Assignment], List[Assignment]]:
        """
        Splits assignments into Affected and Unaffected based on the disruption.
        """
        # Timezone Normalization (Mandatory)
        from datetime import timezone
        if start_time.tzinfo is None:
            start_time = start_time.replace(tzinfo=timezone.utc)
        if end_time.tzinfo is None:
            end_time = end_time.replace(tzinfo=timezone.utc)
            
        # Normalize entity type
        entity_type = entity_type.upper()
        
        # Mapping Event Type to Entity Type
        event_to_entity_map = {
            "ASSET_UNSERVICEABLE": "ASSET",
            "INSTRUCTOR_UNAVAILABLE": "INSTRUCTOR",
            "STUDENT_UNAVAILABLE": "STUDENT", # or SICK
            "STUDENT_SICK": "STUDENT", 
            "WEATHER_EVENT": "WEATHER"
        }
        # If key exists, map it; else assume it's already the entity type (e.g. "STUDENT")
        entity_type = event_to_entity_map.get(entity_type, entity_type)
        
        affected = []
        unaffected = []
        
        for a in self.existing_assignments:
            # Normalize assignment times if naive (though DB should provide aware)
            a_start = a.start_time
            if a_start.tzinfo is None: a_start = a_start.replace(tzinfo=timezone.utc)
            
            a_end = a.end_time
            if a_end.tzinfo is None: a_end = a_end.replace(tzinfo=timezone.utc)
            
            # Strict Interval Overlap Logic
            # (StartA < EndB) and (EndA > StartB)
            overlap = (a_start < end_time) and (a_end > start_time)
            
            is_affected = False
            
            if overlap:
                if entity_type == 'STUDENT' and a.student_id == entity_id:
                    is_affected = True
                elif entity_type == 'INSTRUCTOR' and a.instructor_id == entity_id:
                    is_affected = True
                elif entity_type == 'ASSET' and a.asset_id == entity_id:
                    is_affected = True
                elif entity_type == 'WEATHER':
                    # Global weather disruption logic
                    is_affected = True 
                    # If granular, check location/base matching here

            if is_affected:
                affected.append(a)
            else:
                unaffected.append(a)
        
        logger.info(f"Affected assignments detected: {len(affected)}")
        return affected, unaffected

    async def run_reallocation_solver(
        self, 
        unaffected_assignments: List[Assignment], 
        start_date: datetime.date, 
        end_date: datetime.date
    ) -> UUID:
        """
        Runs the solver with locked constraints for unaffected assignments.
        Returns ID of new roster version.
        """
        # Initialize Solver
        solver = RosterSolver(self.db, start_date, end_date)
        await solver.load_inputs()
        
        solver.build_variables()
        
        # LOCK UNAFFECTED ASSIGNMENTS
        locked_count = 0
        for a in unaffected_assignments:
            # We must map Assignment object to (s, i, a, slot) tuple
            # Problem: Slot ID is needed. We need to find the matching TimeSlot object or ID.
            # Solver loads TimeSlots. We need to find the one matching a.start_time.
            # Optimization: Map solver.time_slots by start_time
            
            # Simple linear search for prototype (Optimize later)
            matched_slot = None
            for slot in solver.time_slots:
                # Assuming exact match or close enough? Slot ID logic usually derived from time.
                # Assignments store start_time.
                if slot.start_time == a.start_time and slot.end_time == a.end_time:
                    matched_slot = slot
                    break
            
            if matched_slot:
                solver.lock_assignment(a.student_id, a.instructor_id, a.asset_id, matched_slot.id)
                locked_count += 1
            else:
                logger.warning(f"Could not find matching slot for assignment {a.id} during locking.")
        
        logger.info(f"Locked {locked_count} assignments.")
        
        solver.build_constraints()
        solver.build_objective() # Objective stays same (maximize sorties), essentially tries to fill gaps
        
        solver.solve()
        solution_data = solver.extract_solution()
        
        # Save new roster (Solver generic save logic creates new version)
        # Note: We might want to link parent_version_id and change_reason here.
        # RosterSolver.save_roster creates a fresh one. We need to patch it or extend solver to accept metadata.
        # For constraint strictness, we'll let solver save, then update the metadata record.
        
        new_roster_id = await solver.save_roster(solution_data)
        
        return new_roster_id

    def compute_diff(self, old_asgns: List[Assignment], new_asgns_data: List[Dict]) -> Dict:
        """Computes logical diff between old and new roster."""
        # TODO: Implement granular diff. For now return counts.
        return {
            "total_old": len(old_asgns),
            "total_new": len(new_asgns_data)
        }
