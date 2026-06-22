from datetime import datetime
from typing import Optional, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.models import WeatherCache

async def get_weather(
    icao: str, 
    start_time: datetime, 
    end_time: datetime, 
    db: AsyncSession
) -> Optional[Dict]:
    """
    Retrieves weather from cache. 
    In production, this would call external API if cache miss.
    For this implementation, we rely on seeded/ingested cache or return None (forcing NEEDS_REVIEW).
    """
    # Find weather report closest to start_time
    # Simplified: exact match or latest before start_time
    stmt = select(WeatherCache).where(
        WeatherCache.icao == icao,
        WeatherCache.slot_time <= start_time
    ).order_by(WeatherCache.slot_time.desc()).limit(1)
    
    result = await db.execute(stmt)
    weather_record = result.scalar_one_or_none()
    
    if weather_record:
        return {
            "ceiling": weather_record.ceiling,
            "visibility": weather_record.visibility,
            "wind_speed": weather_record.wind_speed,
            "wind_direction": weather_record.wind_direction,
            "fetched_at": weather_record.fetched_at
        }
        
    return None
