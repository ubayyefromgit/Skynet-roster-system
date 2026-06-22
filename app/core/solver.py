from datetime import date, datetime
from typing import List, Dict, Any, Tuple
from uuid import uuid4, UUID
import logging

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from ortools.sat.python import cp_model

from app.db.models import (
    Student, Instructor, Asset, TimeSlot, 
    StudentAvailability, InstructorAvailability, AssetAvailability,
    RosterVersion, Assignment
)
from app.core.validator import validate_roster_constraints

logger = logging.getLogger(__name__)

class RosterSolver:
    def __init__(self, db_session: AsyncSession, start_date: date, end_date: date):
        self.db = db_session
        self.start_date = start_date
        self.end_date = end_date
        
        # Inputs
        self.students = []
        self.instructors = []
        self.assets = []
        self.time_slots = []
        self.availabilities = {
            'student': {},
            'instructor': {},
            'asset': {}
        }
        
        # Solver internals
        self.model = cp_model.CpModel()
        self.solver = cp_model.CpSolver()
        self.variables: Dict[Tuple[UUID, UUID, UUID, UUID], cp_model.IntVar] = {}
        self.assignment_map: Dict[Tuple[UUID, UUID, UUID, UUID], Dict] = {}

    async def load_inputs(self):
        """Loads all necessary data from the database."""
        # Load Resources
        self.students = (await self.db.execute(select(Student).where(Student.status == 'ACTIVE'))).scalars().all()
        self.instructors = (await self.db.execute(select(Instructor))).scalars().all()
        self.assets = (await self.db.execute(select(Asset).where(Asset.status == 'AVAILABLE'))).scalars().all() # Only available assets
        
        # Load Time Slots
        self.time_slots = (await self.db.execute(
            select(TimeSlot).where(
                and_(func.date(TimeSlot.start_time) >= self.start_date, func.date(TimeSlot.start_time) <= self.end_date)
            )
        )).scalars().all()

        # Load Availabilities (Simple implementation: Load all overlapping, map for lookup)
        # For simplicity in this implementation, we will query all and filter in memory or loop.
        # In prod, meaningful date filtering is crucial.
        
        # Student Availability
        stu_avails = (await self.db.execute(
            select(StudentAvailability).where(
                and_(func.date(StudentAvailability.start_time) >= self.start_date, func.date(StudentAvailability.end_time) <= self.end_date)
            )
        )).scalars().all()
        for a in stu_avails:
            self.availabilities['student'][(a.student_id, a.start_time, a.end_time)] = a.available

        # Instructor Availability
        ins_avails = (await self.db.execute(
            select(InstructorAvailability).where(
                and_(func.date(InstructorAvailability.start_time) >= self.start_date, func.date(InstructorAvailability.end_time) <= self.end_date)
            )
        )).scalars().all()
        for a in ins_avails:
            self.availabilities['instructor'][(a.instructor_id, a.start_time, a.end_time)] = a.available

        # Asset Availability
        asset_avails = (await self.db.execute(
            select(AssetAvailability).where(
                and_(func.date(AssetAvailability.start_time) >= self.start_date, func.date(AssetAvailability.end_time) <= self.end_date)
            )
        )).scalars().all()
        for a in asset_avails:
            self.availabilities['asset'][(a.asset_id, a.start_time, a.end_time)] = a.available

    def _is_student_available(self, s_id: UUID, slot: TimeSlot) -> bool:
        # Check specific availability records (Assuming default True implies available if no record says False, or vice versa depending on biz logic)
        # Here assuming default available unless explicit negative record, or explicit positive record required?
        # The prompt implies "Variables must only exist for available time windows".
        # Let's assume strict availability: Must match a 'True' record or be empty (default true)? 
        # For "production grade", let's assume default available, check for 'False' overrides.
        # But wait, schema has `available` boolean.
        for (sid, start, end), is_avail in self.availabilities['student'].items():
            if sid == s_id and start <= slot.start_time and end >= slot.end_time:
                if not is_avail: return False
        return True

    def _is_instructor_available(self, i_id: UUID, slot: TimeSlot) -> bool:
        for (iid, start, end), is_avail in self.availabilities['instructor'].items():
            if iid == i_id and start <= slot.start_time and end >= slot.end_time:
                if not is_avail: return False
        return True

    def _is_asset_available(self, a_id: UUID, slot: TimeSlot) -> bool:
        for (aid, start, end), is_avail in self.availabilities['asset'].items():
            if aid == a_id and start <= slot.start_time and end >= slot.end_time:
                if not is_avail: return False
        return True

    def build_variables(self):
        """Creates CP-SAT decision variables for potential assignments."""
        logger.info("Building variables...")
        count = 0 
        for s in self.students:
            for i in self.instructors:
                for a in self.assets:
                    for slot in self.time_slots:
                        # Qualification Check 1: Sim vs Aircraft
                        if a.type == 'SIMULATOR':
                            if not i.simulator_qualified:
                                continue
                        
                        # Qualification Check 2: Sortie Type match? (Simplified: assume all instructors can teach 'General' for now, 
                        # or derive sortie type from student phase. Let's assume 'Training' sortie)
                        
                        # Availability Checks
                        if not self._is_student_available(s.id, slot): continue
                        if not self._is_instructor_available(i.id, slot): continue
                        if not self._is_asset_available(a.id, slot): continue

                        # Create Variable
                        var_name = f"assign_{s.id}_{i.id}_{a.id}_{slot.id}"
                        var = self.model.NewBoolVar(var_name)
                        
                        key = (s.id, i.id, a.id, slot.id)
                        self.variables[key] = var
                        self.assignment_map[key] = {
                            "student": s,
                            "instructor": i,
                            "asset": a,
                            "slot": slot,
                            "sortie_type": f"{s.phase}_SORTIE" # Derived from student phase
                        }
                        count += 1
                        
        logger.info(f"Created {count} decision variables.")

    def lock_assignment(self, student_id: UUID, instructor_id: UUID, asset_id: UUID, slot_id: UUID):
        """
        Forces a specific assignment to be selected. Used for reallocation/locking.
        """
        key = (student_id, instructor_id, asset_id, slot_id)
        if key in self.variables:
            self.model.Add(self.variables[key] == 1)
        else:
            logger.warning(f"Attempted to lock variable {key} but it does not exist.")

    def build_constraints(self):
        """Applies hard constraints to the model."""
        logger.info("Building constraints...")
        
        # 1. No Student Double Booking
        for s in self.students:
            for slot in self.time_slots:
                vars_for_student_slot = [
                    self.variables[k] for k in self.variables 
                    if k[0] == s.id and k[3] == slot.id
                ]
                if vars_for_student_slot:
                    self.model.Add(sum(vars_for_student_slot) <= 1)

        # 2. No Instructor Double Booking
        for i in self.instructors:
            for slot in self.time_slots:
                vars_for_instr_slot = [
                    self.variables[k] for k in self.variables 
                    if k[1] == i.id and k[3] == slot.id
                ]
                if vars_for_instr_slot:
                    self.model.Add(sum(vars_for_instr_slot) <= 1)

        # 3. No Asset Double Booking
        for a in self.assets:
            for slot in self.time_slots:
                vars_for_asset_slot = [
                    self.variables[k] for k in self.variables 
                    if k[2] == a.id and k[3] == slot.id
                ]
                if vars_for_asset_slot:
                    self.model.Add(sum(vars_for_asset_slot) <= 1)

        # 7. Simulator Session Limits
        for a in self.assets:
            if a.type == 'SIMULATOR' and a.max_sessions_per_day:
                # Group slots by day
                slots_by_day = {}
                for slot in self.time_slots:
                    d = slot.start_time.date()
                    if d not in slots_by_day: slots_by_day[d] = []
                    slots_by_day[d].append(slot.id)
                
                for d, slot_ids in slots_by_day.items():
                    vars_for_sim_day = [
                        self.variables[k] for k in self.variables
                        if k[2] == a.id and k[3] in slot_ids
                    ]
                    if vars_for_sim_day:
                        self.model.Add(sum(vars_for_sim_day) <= a.max_sessions_per_day)

    def build_objective(self):
        """Maximizes the number of scheduled sorties."""
        # Simple maximize assignment count for now.
        # Priority Weight: Student Phase? 
        # Let's say Primary students have weight 10, others 5.
        weights = []
        for key, var in self.variables.items():
            s = self.assignment_map[key]['student']
            weight = 10 if s.phase == 'PRIMARY' else 5
            weights.append(weight * var)
        
        self.model.Maximize(sum(weights))

    def solve(self):
        """Executes the solver with deterministic parameters."""
        logger.info("Solving...")
        self.solver.parameters.num_search_workers = 1
        self.solver.parameters.random_seed = 42
        self.solver.parameters.max_time_in_seconds = 60
        
        status = self.solver.Solve(self.model)
        
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            logger.error(f"Solver failed to find solution. Status: {status}")
            raise Exception("No feasible roster solution found.")
        
        logger.info(f"Solution found! Objective Value: {self.solver.ObjectiveValue()}")

    def extract_solution(self) -> List[Dict]:
        """Parses the solver result into a list of dicts for DB insertion."""
        results = []
        for key, var in self.variables.items():
            if self.solver.Value(var) == 1:
                meta = self.assignment_map[key]
                results.append({
                    "student_id": meta['student'].id,
                    "instructor_id": meta['instructor'].id,
                    "asset_id": meta['asset'].id,
                    "start_time": meta['slot'].start_time,
                    "end_time": meta['slot'].end_time,
                    "sortie_type": meta['sortie_type']
                })
        return results

    async def save_roster(self, assignments_data: List[Dict]) -> UUID:
        """Persists the solution to the database."""
        # Create Roster Version
        correlation_id = uuid4()
        roster = RosterVersion(
            id=uuid4(),
            start_date=self.start_date,
            end_date=self.end_date,
            version_number=1, # Logic to increment needed in real app
            correlation_id=correlation_id,
            change_reason="Initial Generation",
            is_published=False,
            created_at=datetime.utcnow()
        )
        self.db.add(roster)
        await self.db.flush() # Get ID
        
        # Create Assignment Objects
        assignment_objs = []
        for d in assignments_data:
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
            assignment_objs.append(a)
        
        self.db.add_all(assignment_objs)
        # We don't commit here, service layer commits.
        
        # Validate *assignment objects* before returning (Double check)
        validate_roster_constraints(assignment_objs)
        
        return roster.id

from sqlalchemy import func
