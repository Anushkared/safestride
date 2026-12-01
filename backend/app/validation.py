from datetime import datetime, timedelta, timezone
from math import asin, cos, isfinite, radians, sin, sqrt

from .models import utc


class ApiError(Exception):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code = code
        self.status = status


def number(value, field, minimum, maximum):
    if isinstance(value, bool):
        raise ApiError("INVALID_INPUT", f"{field} must be a number.")
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ApiError("INVALID_INPUT", f"{field} must be a number.") from None
    if not isfinite(value) or not minimum <= value <= maximum:
        raise ApiError("INVALID_INPUT", f"{field} must be between {minimum} and {maximum}.")
    return value


def coordinates(value):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ApiError("INVALID_COORDINATES", "Enter longitude and latitude.")
    return [number(value[0], "Longitude", -180, 180), number(value[1], "Latitude", -90, 90)]


def label(value, field, max_length, required=True):
    if not isinstance(value, str) or len(value) > max_length or (required and not value.strip()):
        raise ApiError("INVALID_INPUT", f"Enter a valid {field} of at most {max_length} characters.")
    return " ".join(value.split())


def place(value):
    if not isinstance(value, dict):
        raise ApiError("INVALID_LOCATION", "Select both a starting point and a destination.")
    point = coordinates(value.get("coordinates"))
    return dict(name=label(value.get("name", f"{point[1]:.5f}, {point[0]:.5f}"), "place name", 200),
                coordinates=point)


def boolean(value, key):
    if not isinstance(value, bool):
        raise ApiError("INVALID_INPUT", f"{key} must be true or false.")
    return value


def instant(value):
    if not isinstance(value, str) or len(value) > 40:
        raise ApiError("INVALID_TIME", "Supply a timezone-aware ISO 8601 timestamp.")
    try:
        time = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if time.tzinfo is None:
            raise ValueError
        return time.astimezone(timezone.utc).replace(tzinfo=None)
    except (ValueError, OverflowError):
        raise ApiError("INVALID_TIME", "Supply a timezone-aware ISO 8601 timestamp.") from None


def departure(value):
    if value is None:
        return None
    parsed = instant(value)
    now = utc()
    if not now - timedelta(minutes=5) <= parsed <= now + timedelta(days=6):
        raise ApiError("INVALID_TIME", "Choose a departure within the next six days.")
    return parsed


def distance(a, b):
    lon1, lat1, lon2, lat2 = map(radians, (*a, *b))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 12_742_000 * asin(sqrt(min(1, h)))

