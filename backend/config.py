import os


class Config:
    """Application and MySQL configuration."""

    SECRET_KEY = os.environ.get("TA_SECRET_KEY", "sitttr-kalamassery-ta-bill-secret-key-2026")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # MySQL connection settings (supports TCP host/port or Unix socket)
    MYSQL_HOST = os.environ.get("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
    MYSQL_USER = os.environ.get("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "")
    MYSQL_DB = os.environ.get("MYSQL_DB", "sitttr_ta_bill")
    MYSQL_UNIX_SOCKET = os.environ.get("MYSQL_UNIX_SOCKET", "")

    # Default Starting Institution Location
    DEFAULT_ORIGIN = os.environ.get(
        "DEFAULT_ORIGIN",
        "Government Polytechnic College, Kodumbu, Palakkad, Kerala, India",
    )

    # Routing & Geocoding API settings (kept strictly on backend)
    GOOGLE_MAPS_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY", "")
    GOOGLE_ROUTES_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
    GOOGLE_PLACES_AUTOCOMPLETE_URL = "https://places.googleapis.com/v1/places:autocomplete"
    DISTANCE_API_TIMEOUT = float(os.environ.get("DISTANCE_API_TIMEOUT", "5.0"))
    NOMINATIM_URL = os.environ.get("NOMINATIM_URL", "https://nominatim.openstreetmap.org/search")
    OSRM_URL = os.environ.get("OSRM_URL", "https://router.project-osrm.org/route/v1/driving")
