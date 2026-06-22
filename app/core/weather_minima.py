from dataclasses import dataclass
from typing import Optional

@dataclass
class WeatherMinima:
    ceiling: int # feet
    visibility: int # statute miles
    max_wind: int # knots

    def __str__(self):
        return f"Ceiling: {self.ceiling}ft, Visibility: {self.visibility}sm, Max Wind: {self.max_wind}kts"

# Hardcoded rules for deterministic behavior (In prod, load from DB)
MINIMA_RULES = {
    "PRIMARY": {
        "SOLO": WeatherMinima(ceiling=2500, visibility=5, max_wind=15),
        "DUAL": WeatherMinima(ceiling=1500, visibility=3, max_wind=25),
        "PATTERN": WeatherMinima(ceiling=1500, visibility=3, max_wind=20)
    },
    "ADVANCED": {
        "SOLO": WeatherMinima(ceiling=1500, visibility=3, max_wind=20),
        "DUAL": WeatherMinima(ceiling=1000, visibility=2, max_wind=30),
        "INSTRUMENT": WeatherMinima(ceiling=500, visibility=1, max_wind=30)
    }
}

DEFAULT_MINIMA = WeatherMinima(ceiling=3000, visibility=5, max_wind=20)

def get_minima(student_phase: str, sortie_type: str) -> WeatherMinima:
    """
    Deterministically looks up weather minima.
    """
    phase_rules = MINIMA_RULES.get(student_phase, {})
    # Simple logic to determine category from sortie_type string
    if "SOLO" in sortie_type.upper():
        category = "SOLO"
    elif "PATTERN" in sortie_type.upper():
        category = "PATTERN"
    elif "INSTRUMENT" in sortie_type.upper():
        category = "INSTRUMENT"
    else:
        category = "DUAL" # Default to dual if not specified
        
    return phase_rules.get(category, DEFAULT_MINIMA)

def evaluate_weather_against_minima(weather_data: dict, minima: WeatherMinima) -> str:
    """
    Compares weather data against minima.
    Returns: 'GO' or 'NO_GO'
    """
    if not weather_data:
        return "NEEDS_REVIEW"
        
    # Check Ceiling (Cloud layers BKN or OVC)
    # Assumes weather_data has 'ceiling' key (int)
    if weather_data.get('ceiling') is not None:
        if weather_data['ceiling'] < minima.ceiling:
            return "NO_GO"
            
    # Check Visibility
    if weather_data.get('visibility') is not None:
        if weather_data['visibility'] < minima.visibility:
            return "NO_GO"
            
    # Check Wind
    if weather_data.get('wind_speed') is not None:
        if weather_data['wind_speed'] > minima.max_wind:
            return "NO_GO"
            
    return "GO"
