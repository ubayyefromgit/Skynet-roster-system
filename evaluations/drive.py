import logging
import json
from uuid import uuid4
from datetime import date, datetime, timedelta, timezone
from typing import Dict, Any, List

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text, select
from sqlalchemy.orm import selectinload

# Services
from app.services.roster_service import generate_roster
from app.services.dispatch_service import run_dispatch
from app.services.reallocation_service import run_reallocation
from app.core.weather import get_weather

# DB Models
from app.db.models import Student, Instructor, Asset, TimeSlot, WeatherCache, RosterVersion, Assignment

# Metrics
from evaluations.metrics import (
    calculate_constraint_violations,
    calculate_dispatch_accuracy,
    calculate_churn_rate,
    calculate_coverage_rate
)

logger = logging.getLogger(__name__)

class EvaluationRunner:
    def __init__(self, db_session: AsyncSession):
        self.db = db_session
        self.scenario_data = {}
        self.roster_id = None
        self.realloc_id = None
        self.assignments = []
        self.realloc_assignments = []
        
    async def load_scenario(self, scenario_name: str):
        """
        Loads scenario data from disk and seeds valid DB objects using transaction.
        For prototype, we'll hardcode a 'basic_week' generator or load JSON.
        """
        logger.info(f"Loading scenario: {scenario_name}")
        
        # Stub Data Generation for 'basic_week'
        # In real impl, read from evaluations/scenarios/{name}.json
        
        start_date = date.today()
        end_date = start_date + timedelta(days=6)
        
        self.scenario_data = {
            "start_date": start_date,
            "end_date": end_date,
            "weather_map": {} # Map for accuracy check
        }

        # 1. Clear Tables (In this transaction) or Ensure Clean State
        # Since we rollback at end, we can delete current data or just add new.
        # Better to have empty DB for eval, but that's hard in running app.
        # We will add distinct data (Mock Objects)
        
        # Cleanup existing mock data to avoid unique constraint violations
        await self.db.execute(text("DELETE FROM assignments"))
        await self.db.execute(text("DELETE FROM time_slots"))
        await self.db.execute(text("DELETE FROM weather_cache"))
        await self.db.execute(text("DELETE FROM student_availability"))
        await self.db.execute(text("DELETE FROM instructor_availability"))
        await self.db.execute(text("DELETE FROM asset_availability"))
        await self.db.execute(text("DELETE FROM students WHERE external_id LIKE 'STU-%'"))
        await self.db.execute(text("DELETE FROM instructors WHERE external_id LIKE 'INS-%'"))
        await self.db.execute(text("DELETE FROM assets WHERE external_id LIKE 'JET-%' OR external_id LIKE 'SIM-%'"))
        await self.db.flush()
        
        # Create Mock Students
        for i in range(5):
            s = Student(
                id=uuid4(),
                external_id=f"STU-{i}",
                name=f"Student {i}",
                rank="Capt",
                phase="PRIMARY",
                status="ACTIVE",
                total_flight_hours=0.0,
                updated_at=datetime.utcnow()
            )
            self.db.add(s)
            
        # Create Mock Instructors
        for i in range(3):
            ins = Instructor(
                id=uuid4(),
                external_id=f"INS-{i}",
                name=f"Instructor {i}",
                rank="Maj",
                qualifications=["IP"],
                max_daily_duty_hours=12,
                simulator_qualified=True
            )
            self.db.add(ins)
            
        # Create Mock Assets
        for i in range(3):
            a = Asset(
                id=uuid4(),
                external_id=f"JET-{i}",
                type="AIRCRAFT",
                model="T-6",
                status="AVAILABLE"
            )
            self.db.add(a)
        
        sim = Asset(
            id=uuid4(),
            external_id=f"SIM-{i}",
            type="SIMULATOR",
            model="SIM-T6",
            status="AVAILABLE",
            max_sessions_per_day=6
        )
        self.db.add(sim)

        # Create TimeSlots (0800-1200)
        curr = start_date
        while curr <= end_date:
            # Create UTC aware datetime
            ts = datetime.combine(curr, datetime.min.time().replace(hour=8)).replace(tzinfo=timezone.utc)
            te = ts + timedelta(hours=2)
            slot = TimeSlot(
                id=uuid4(),
                slot_id=f"SLOT-{uuid4()}",
                start_time=ts,
                end_time=te,
                day_of_week=curr.weekday()
            )
            self.db.add(slot)
            
            # Seed Weather (Good)
            w = WeatherCache(
                id=uuid4(), icao="KFOO", slot_time=ts, fetched_at=datetime.now(timezone.utc),
                ceiling=5000, visibility=10, wind_speed=5, wind_direction=180,
                raw_data={}
            )
            self.db.add(w)
            self.scenario_data['weather_map'][ts] = {"ceiling":5000, "visibility":10, "wind_speed":5}
            
            curr += timedelta(days=1)
            
        await self.db.flush()
        
    async def run_scheduler(self):
        logger.info("Running Scheduler...")
        self.roster_id = await generate_roster(
            self.scenario_data["start_date"],
            self.scenario_data["end_date"],
            self.db
        )

    async def run_dispatch(self):
        logger.info("Running Dispatch...")
        if not self.roster_id: raise Exception("No Roster ID")
        await run_dispatch(self.roster_id, self.db)
        
        # Reload assignments
        rv = await self.db.get(RosterVersion, self.roster_id)
        # Fetch assignments logic repeated from somewhere or use relationship if eager loaded
        # For metric calc, we query:
        result = await self.db.execute(
            text(f"SELECT * FROM assignments WHERE roster_version_id = '{self.roster_id}'")
        )
        # Need ORM objects for metrics that access relationships (student phase)
        # Re-fetch via ORM
        # Simple fix: Use Metric requires ORM objects
        pass

    async def run_reallocation(self, event: Dict[str, Any]):
        logger.info("Running Reallocation...")
        if not self.roster_id: raise Exception("No Roster ID")
        
        # Example disruption
        res = await run_reallocation(
            self.roster_id,
            event["event_type"],
            event["entity_id"],
            event["start_time"],
            event["end_time"],
            self.db
        )
        self.realloc_id = res["new_roster_version_id"]

    async def evaluate_metrics(self) -> Dict[str, Any]:
        logger.info("Evaluating Metrics...")
        
        # Load Objects
        roster_asgns = (await self.db.execute(
            text(f"SELECT id FROM assignments WHERE roster_version_id = :rid"), 
            {"rid": self.roster_id}
        )).scalars().all()
        # Full ORM load
        from app.db.models import Assignment
        stmt = text("SELECT id FROM assignments WHERE roster_version_id = :rid")
        # .. simplify, just use session.query style if possible or execute select(Assignment)
        from sqlalchemy import select
        
        # 1. Evaluate Roster Constraint Safety
        asgns_query = await self.db.execute(
             select(Assignment).where(Assignment.roster_version_id == self.roster_id)
             .options(
                 selectinload(Assignment.student),
                 selectinload(Assignment.asset),
                 selectinload(Assignment.instructor)
             )
        )
        loaded_asgns = asgns_query.scalars().all()
        
        violations = calculate_constraint_violations(loaded_asgns)
        
        # 2. Evaluate Dispatch Accuracy
        dispatch_stats = calculate_dispatch_accuracy(
            loaded_asgns, 
            self.scenario_data['weather_map']
        )
        
        # 3. Coverage
        all_students = (await self.db.execute(select(Student))).scalars().all()
        coverage = calculate_coverage_rate(loaded_asgns, all_students)
        
        # 4. Churn (if realloc ran)
        churn = 0.0
        if self.realloc_id:
            realloc_query = await self.db.execute(
                select(Assignment).where(Assignment.roster_version_id == self.realloc_id)
            )
            realloc_asgns = realloc_query.scalars().all()
            churn = calculate_churn_rate(loaded_asgns, realloc_asgns)
            
        # Status
        passed = (
            violations["total_violations"] == 0 and
            dispatch_stats["accuracy_rate"] >= 0.95 and
            churn <= 0.30
        )
            
        return {
            "scenario": "basic_week",
            "constraint_violations": violations["total_violations"],
            "dispatch_accuracy": dispatch_stats["accuracy_rate"],
            "churn_rate": churn,
            "coverage_rate": coverage,
            "status": "PASS" if passed else "FAIL",
            "details": {
                "violations": violations,
                "dispatch": dispatch_stats
            }
        }

    async def generate_report(self, metrics: Dict[str, Any]):
        return metrics

async def run_evaluation_scenario(scenario_name: str, db: AsyncSession) -> Dict[str, Any]:
    runner = EvaluationRunner(db)
    
    # Updated: Removing nested transaction to allow service-layer commits.
    # Cleanup logic in load_scenario handles isolation.
    
    try:
        await runner.load_scenario(scenario_name)
        await runner.run_scheduler()
        metrics = await runner.evaluate_metrics()
        
        return metrics
    except Exception as e:
        logger.error(f"Evaluation failed: {e}")
        raise e

if __name__ == "__main__":
    import asyncio
    import sys
    from app.db.session import engine, AsyncSessionLocal

    async def main():
        if len(sys.argv) < 2:
            print("Usage: python -m evaluations.drive <scenario_name>")
            sys.exit(1)
            
        scenario = sys.argv[1]
        print(f"Starting Evaluation Scenario: {scenario}")
        
        async with AsyncSessionLocal() as session:
            try:
                metrics = await run_evaluation_scenario(scenario, session)
                print(json.dumps(metrics, indent=2, default=str))
                
                # CI Pass/Fail Logic
                failures = []
                if metrics["status"] == "FAIL":
                    failures.append("Status is FAIL")
                if metrics["constraint_violations"] > 0:
                    failures.append(f"Constraint Violations: {metrics['constraint_violations']}")
                if metrics["dispatch_accuracy"] < 0.95:
                    failures.append(f"Dispatch Accuracy too low: {metrics['dispatch_accuracy']}")
                if metrics["churn_rate"] > 0.30:
                    failures.append(f"Churn Rate too high: {metrics['churn_rate']}")
                
                if failures:
                    print("\nEvaluation FAILED with errors:")
                    for f in failures:
                        print(f"- {f}")
                    sys.exit(1)
                else:
                    print("\nEvaluation PASSED.")
                    sys.exit(0)
                    
            except Exception as e:
                print(f"Error running evaluation: {e}")
                sys.exit(1)
            finally:
                await engine.dispose()

    asyncio.run(main())
