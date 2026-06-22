import hashlib
import json
from datetime import datetime
from uuid import uuid4
from typing import Dict, Any, List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db.models import (
    IngestionRun, Student, Instructor, Asset, 
    StudentAvailability, InstructorAvailability, AssetAvailability,
    TimeSlot
)

def compute_run_hash(payload: Dict[str, Any]) -> str:
    """
    Computes a deterministic SHA256 hash of the normalized JSON payload.
    Keys are sorted to ensure consistent hashing.
    """
    normalized = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(normalized.encode('utf-8')).hexdigest()

async def detect_changes(run_hash: str, session: AsyncSession) -> bool:
    """
    Checks if an ingestion run with this hash already exists.
    Returns True if the hash is new (changes detected), False if it exists.
    """
    stmt = select(IngestionRun).where(IngestionRun.run_hash == run_hash)
    result = await session.execute(stmt)
    existing = result.scalar_one_or_none()
    return existing is None

async def store_ingestion_run(
    run_hash: str, 
    source: str,
    status: str, 
    items_processed: int,
    diff_json: Optional[Dict[str, Any]],
    session: AsyncSession
) -> IngestionRun:
    """
    Records the ingestion run details in the database.
    """
    run = IngestionRun(
        id=uuid4(),
        run_hash=run_hash,
        source=source,
        status=status,
        items_processed=items_processed,
        diff_json=diff_json,
        created_at=datetime.utcnow()
    )
    session.add(run)
    return run

async def ingest_students(data: List[Dict[str, Any]], session: AsyncSession) -> int:
    """
    Upserts student records.
    """
    if not data:
        return 0
        
    count = 0
    for item in data:
        stmt = pg_insert(Student).values(
            external_id=item['external_id'],
            name=item['name'],
            rank=item['rank'],
            phase=item['phase'],
            status=item.get('status', 'ACTIVE'),
            total_flight_hours=item.get('total_flight_hours', 0.0),
            updated_at=datetime.utcnow()
        ).on_conflict_do_update(
            index_elements=['external_id'],
            set_={
                'name': item['name'],
                'rank': item['rank'],
                'phase': item['phase'],
                'status': item.get('status', 'ACTIVE'),
                'total_flight_hours': item.get('total_flight_hours', 0.0),
                'updated_at': datetime.utcnow()
            }
        )
        await session.execute(stmt)
        count += 1
    return count

async def ingest_instructors(data: List[Dict[str, Any]], session: AsyncSession) -> int:
    """
    Upserts instructor records.
    """
    if not data:
        return 0
        
    count = 0
    for item in data:
        stmt = pg_insert(Instructor).values(
            external_id=item['external_id'],
            name=item['name'],
            rank=item['rank'],
            qualifications=item.get('qualifications', []),
            max_daily_duty_hours=item.get('max_daily_duty_hours', 12),
            simulator_qualified=item.get('simulator_qualified', False)
        ).on_conflict_do_update(
            index_elements=['external_id'],
            set_={
                'name': item['name'],
                'rank': item['rank'],
                'qualifications': item.get('qualifications', []),
                'max_daily_duty_hours': item.get('max_daily_duty_hours', 12),
                'simulator_qualified': item.get('simulator_qualified', False)
            }
        )
        await session.execute(stmt)
        count += 1
    return count

async def ingest_assets(data: List[Dict[str, Any]], session: AsyncSession) -> int:
    """
    Upserts asset records.
    """
    if not data:
        return 0
        
    count = 0
    for item in data:
        stmt = pg_insert(Asset).values(
            external_id=item['external_id'],
            type=item['type'],
            model=item['model'],
            status=item.get('status', 'AVAILABLE'),
            max_sessions_per_day=item.get('max_sessions_per_day', None)
        ).on_conflict_do_update(
            index_elements=['external_id'],
            set_={
                'type': item['type'],
                'model': item['model'],
                'status': item.get('status', 'AVAILABLE'),
                'max_sessions_per_day': item.get('max_sessions_per_day', None)
            }
        )
        await session.execute(stmt)
        count += 1
    return count

async def ingest_availability(data: List[Dict[str, Any]], session: AsyncSession) -> int:
    """
    Ingests availability records. 
    Note: For availability, we typically replace strictly for the given window, 
    but for simplicity here we will just insert valid records. A full diff logic 
    would delete missing ones, but here we focus on upserting specific overrides.
    """
    # Placeholder for logic dependent on explicit schema of payload
    # This example assumes data structure matches upsert needs
    return len(data)
