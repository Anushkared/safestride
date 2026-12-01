import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

DAY = dict(lighting=.25, incidents=.25, infrastructure=.20, facilities=.15, activity=.10, weather=.05)
NIGHT = dict(lighting=.40, incidents=.20, infrastructure=.15, facilities=.20, activity=.03, weather=.02)
NAMES = dict(lighting="Street lighting", incidents="Historical incidents", infrastructure="Pedestrian infrastructure",
             facilities="Emergency facilities", activity="Crowd activity", weather="Weather")
ALGORITHM_VERSION = "1.0.0"
DEFAULT_PREF = dict(night_mode=False, safety_preference=.5, max_detour=30, theme="light",
                    map_theme="standard", history_enabled=False, trusted_contact="")
REPORT_CATEGORIES = ("Broken streetlight", "Poor lighting", "Blocked footpath",
                     "Damaged infrastructure", "Accessibility issue", "Other")


def flag(key, default):
    return os.getenv(key, str(default)).lower() in {"1", "true", "yes"}


def settings():
    return dict(
        SECRET_KEY=os.getenv("SECRET_KEY") or None,
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///safestride.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=flag("COOKIE_SECURE", False),
        MAX_CONTENT_LENGTH=180_000,
        FRONTEND_ORIGIN=os.getenv("FRONTEND_ORIGIN", "http://127.0.0.1:5173"),
        DEMO_MODE=flag("DEMO_MODE", True),
        CACHE_ENABLED=flag("CACHE_ENABLED", True),
        ORS_API_KEY=os.getenv("ORS_API_KEY", ""),
        ORS_BASE_URL=os.getenv("ORS_BASE_URL", "https://api.heigit.org/openrouteservice"),
        VALHALLA_URL=os.getenv("VALHALLA_URL", "https://valhalla1.openstreetmap.de/route"),
        ROUTING_CLIENT_ID=os.getenv("ROUTING_CLIENT_ID", "github.com/Anushkared/safestride"),
        NOMINATIM_BASE_URL=os.getenv("NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org"),
        GEOCODING_USER_AGENT=os.getenv("GEOCODING_USER_AGENT") or "SafeStride/1.1 (https://github.com/Anushkared/safestride)",
        OVERPASS_URL=os.getenv("OVERPASS_URL", "https://overpass-api.de/api/interpreter"),
        OVERPASS_FALLBACK_URL=os.getenv("OVERPASS_FALLBACK_URL", "https://overpass.private.coffee/api/interpreter"),
        OVERPASS_INDIA_URL=os.getenv("OVERPASS_INDIA_URL", "https://ovp.dresel.systems/api-as/interpreter"),
        MELBOURNE_FOOTFALL=flag("MELBOURNE_FOOTFALL", True),
        UK_POLICE_CONTEXT=flag("UK_POLICE_CONTEXT", True),
        WEATHER_BASE_URL=os.getenv("WEATHER_BASE_URL", "https://api.open-meteo.com/v1/forecast"),
        WEATHER_API_KEY=os.getenv("WEATHER_API_KEY", ""),
        LOCAL_NETWORK_GEOJSON=os.getenv("LOCAL_NETWORK_GEOJSON", ""),
        RANK_CONFIDENCE_POWER=1, MODERATE_CONFIDENCE=.5, HIGH_CONFIDENCE=.7,
        MODERATE_SCORE=60, HIGH_SCORE=80, NIGHT_HIGH_LIGHTING_COVERAGE=.65,
    )

