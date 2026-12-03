from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import requests
from config import Config


def _to_float(val, default=0.0):
    try:
        if val is None or val == "":
            return float(default)
        return float(val)
    except (TypeError, ValueError):
        return float(default)


def _round2(val):
    return float(Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _geocode_station(station_name: str):
    """Geocode a station/town name via OpenStreetMap Nominatim."""
    query = station_name.strip()
    if "india" not in query.lower():
        query = f"{query}, India"
    resp = requests.get(
        Config.NOMINATIM_URL,
        params={"q": query, "format": "json", "limit": 1},
        headers={"User-Agent": "SITTTR-Kalamassery-TA-Bill-System/1.0"},
        timeout=Config.DISTANCE_API_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    if not data:
        return None
    return float(data[0]["lat"]), float(data[0]["lon"])


def calculate_distance_km(departure_station: str, arrival_station: str):
    """
    Calculate driving distance in KM using Nominatim + OSRM public API.
    Returns dict: {available, distance_km, source, message}.
    Gracefully reports unavailable when offline or stations cannot be geocoded.
    """
    dep = (departure_station or "").strip()
    arr = (arrival_station or "").strip()
    if not dep or not arr:
        return {
            "available": False,
            "distance_km": None,
            "source": "none",
            "message": "Both departure and arrival stations are required.",
        }
    if dep.lower() == arr.lower():
        return {
            "available": True,
            "distance_km": 0.0,
            "source": "same_station",
            "message": "Same departure and arrival station.",
        }

    try:
        coord_a = _geocode_station(dep)
        coord_b = _geocode_station(arr)
        if not coord_a or not coord_b:
            return {
                "available": False,
                "distance_km": None,
                "source": "manual_fallback",
                "message": "Could not locate one or both stations automatically. Please enter distance manually.",
            }

        route_url = f"{Config.OSRM_URL}/{coord_a[1]},{coord_a[0]};{coord_b[1]},{coord_b[0]}"
        route_resp = requests.get(
            route_url,
            params={"overview": "false"},
            headers={"User-Agent": "SITTTR-Kalamassery-TA-Bill-System/1.0"},
            timeout=Config.DISTANCE_API_TIMEOUT,
        )
        route_resp.raise_for_status()
        route_json = route_resp.json()
        routes = route_json.get("routes") or []
        if not routes:
            return {
                "available": False,
                "distance_km": None,
                "source": "manual_fallback",
                "message": "No route found between the stations. Please enter distance manually.",
            }
        km = _round2(routes[0]["distance"] / 1000.0)
        return {
            "available": True,
            "distance_km": km,
            "source": "osrm",
            "message": f"Road distance calculated via OpenStreetMap/OSRM: {km:.2f} km",
        }
    except Exception:
        return {
            "available": False,
            "distance_km": None,
            "source": "manual_fallback",
            "message": "Automatic distance API unavailable. Please enter distance (KM) manually.",
        }


def compute_duration_hours(dep_date: str, dep_time: str, arr_date: str, arr_time: str) -> float:
    """Compute elapsed hours between departure and arrival timestamps."""
    try:
        dt_start = datetime.strptime(f"{dep_date} {dep_time[:5]}", "%Y-%m-%d %H:%M")
        dt_end = datetime.strptime(f"{arr_date} {arr_time[:5]}", "%Y-%m-%d %H:%M")
        diff_hours = (dt_end - dt_start).total_seconds() / 3600.0
        return max(0.0, diff_hours)
    except Exception:
        return 0.0


def match_fare_rate(rates, mode_of_journey: str, basic_pay: float) -> float:
    """Find best matching configurable fare_per_km rate from admin settings."""
    mode_lower = (mode_of_journey or "").strip().lower()
    active_fares = [
        r for r in rates
        if r.get("is_active") and r.get("category") == "fare_per_km"
        and _to_float(r.get("min_basic_pay")) <= basic_pay <= _to_float(r.get("max_basic_pay"), 9999999.99)
    ]
    # Exact match first
    for r in active_fares:
        if (r.get("mode_name") or "").strip().lower() == mode_lower:
            return _to_float(r.get("rate_value"))
    # Substring match (e.g., 'Rail' in 'Rail (2nd AC)' or 'Road' in 'Road (Bus)')
    for r in active_fares:
        m = (r.get("mode_name") or "").strip().lower()
        if m and (m in mode_lower or mode_lower in m):
            return _to_float(r.get("rate_value"))
    return 0.0


def match_incidental_rate(rates, mode_of_journey: str, basic_pay: float) -> float:
    """Find matching configurable incidental_per_km rate from admin settings."""
    mode_lower = (mode_of_journey or "").strip().lower()
    active_inc = [
        r for r in rates
        if r.get("is_active") and r.get("category") == "incidental_per_km"
        and _to_float(r.get("min_basic_pay")) <= basic_pay <= _to_float(r.get("max_basic_pay"), 9999999.99)
    ]
    for r in active_inc:
        if (r.get("mode_name") or "").strip().lower() == mode_lower:
            return _to_float(r.get("rate_value"))
    for r in active_inc:
        if (r.get("mode_name") or "").strip().lower() in ("all", "all modes", "default"):
            return _to_float(r.get("rate_value"))
    return _to_float(active_inc[0].get("rate_value")) if active_inc else 0.0


def calculate_da_from_rates(rates, duration_hours: float, basic_pay: float) -> float:
    """
    Calculate DA using admin-configured da_slab rules based on duration (hours) and basic pay.
    Supports multi-day journeys by counting full 24-hour blocks plus remainder slab.
    """
    if duration_hours <= 0:
        return 0.0

    slabs = [
        r for r in rates
        if r.get("is_active") and r.get("category") == "da_slab"
        and _to_float(r.get("min_basic_pay")) <= basic_pay <= _to_float(r.get("max_basic_pay"), 9999999.99)
    ]
    if not slabs:
        return 0.0

    # Identify full-day slab (max_hours >= 24) and shorter slabs
    full_day_slabs = [s for s in slabs if _to_float(s.get("max_hours")) >= 24.0]
    full_day_rate = max((_to_float(s.get("rate_value")) for s in full_day_slabs), default=0.0)

    def slab_for_hours(hrs):
        matched = [
            s for s in slabs
            if _to_float(s.get("min_hours")) <= hrs <= _to_float(s.get("max_hours"))
        ]
        if matched:
            return max(_to_float(s.get("rate_value")) for s in matched)
        return 0.0

    if duration_hours <= 24.0:
        return _round2(slab_for_hours(duration_hours))

    full_days = int(duration_hours // 24.0)
    rem_hours = duration_hours % 24.0
    total_da = full_days * full_day_rate + slab_for_hours(rem_hours)
    return _round2(total_da)


def calculate_journey_row(row: dict, rates: list, basic_pay: float) -> dict:
    """Validate and compute fare, incidental expenses, DA, and total for a single journey row."""
    distance_km = max(0.0, _round2(_to_float(row.get("distance_km"), 0.0)))
    no_of_journeys = max(1.0, _round2(_to_float(row.get("no_of_journeys"), 1.0)))
    mode = (row.get("mode_of_journey") or "").strip()

    fare_manual = bool(row.get("fare_manual_override"))
    da_manual = bool(row.get("da_manual_override"))

    if fare_manual:
        fare_amount = max(0.0, _round2(_to_float(row.get("fare_amount"), 0.0)))
    else:
        fare_rate = match_fare_rate(rates, mode, basic_pay)
        fare_amount = _round2(distance_km * fare_rate * no_of_journeys)

    # Incidental expenses: either entered directly or computed if rate configured and user didn't enter custom
    inc_input = row.get("incidental_expenses")
    if inc_input is not None and str(inc_input).strip() != "" and _to_float(inc_input) > 0:
        incidental_expenses = max(0.0, _round2(_to_float(inc_input, 0.0)))
    else:
        inc_rate = match_incidental_rate(rates, mode, basic_pay)
        incidental_expenses = _round2(distance_km * inc_rate * no_of_journeys)

    duration_hours = compute_duration_hours(
        str(row.get("departure_date") or ""),
        str(row.get("departure_time") or ""),
        str(row.get("arrival_date") or ""),
        str(row.get("arrival_time") or ""),
    )

    if da_manual:
        da_for_halt = max(0.0, _round2(_to_float(row.get("da_for_halt"), 0.0)))
    else:
        da_for_halt = calculate_da_from_rates(rates, duration_hours, basic_pay)

    total_amount = _round2(fare_amount + incidental_expenses + da_for_halt)

    return {
        "departure_station": (row.get("departure_station") or "").strip(),
        "departure_date": str(row.get("departure_date") or "").strip(),
        "departure_time": str(row.get("departure_time") or "").strip()[:5],
        "arrival_station": (row.get("arrival_station") or "").strip(),
        "arrival_date": str(row.get("arrival_date") or "").strip(),
        "arrival_time": str(row.get("arrival_time") or "").strip()[:5],
        "distance_km": distance_km,
        "mode_of_journey": mode,
        "no_of_journeys": no_of_journeys,
        "fare_amount": fare_amount,
        "fare_manual_override": 1 if fare_manual else 0,
        "incidental_expenses": incidental_expenses,
        "da_for_halt": da_for_halt,
        "da_manual_override": 1 if da_manual else 0,
        "total_amount": total_amount,
        "purpose_of_journey": (row.get("purpose_of_journey") or "").strip(),
        "remarks": (row.get("remarks") or "").strip(),
        "duration_hours": _round2(duration_hours),
    }


_ONES = [
    "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
    "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
    "Seventeen", "Eighteen", "Nineteen",
]
_TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]


def _two_digits(n: int) -> str:
    if n < 20:
        return _ONES[n]
    return f"{_TENS[n // 10]} {_ONES[n % 10]}".strip()


def _indian_int_words(n: int) -> str:
    if n == 0:
        return "Zero"
    parts = []
    crore = n // 10000000
    n %= 10000000
    lakh = n // 100000
    n %= 100000
    thousand = n // 1000
    n %= 1000
    hundred = n // 100
    rem = n % 100
    if crore:
        parts.append(f"{_indian_int_words(crore)} Crore")
    if lakh:
        parts.append(f"{_two_digits(lakh)} Lakh")
    if thousand:
        parts.append(f"{_two_digits(thousand)} Thousand")
    if hundred:
        parts.append(f"{_ONES[hundred]} Hundred")
    if rem:
        parts.append(_two_digits(rem))
    return " ".join(parts).strip()


def amount_to_indian_words(amount: float) -> str:
    """Convert numeric INR amount to Indian English words (without leading 'Rupees' or trailing 'only')."""
    val = Decimal(str(_round2(max(0.0, _to_float(amount, 0.0)))))
    rupees = int(val)
    paise = int((val - rupees) * 100)
    words = _indian_int_words(rupees)
    if paise > 0:
        words = f"{words} and {_two_digits(paise)} Paise"
    return words
