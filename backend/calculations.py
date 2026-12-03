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


def _geocode_nominatim(place_name: str):
    """Geocode a place name using OpenStreetMap Nominatim."""
    query = place_name.strip()
    if "india" not in query.lower():
        query = f"{query}, India"
    resp = requests.get(
        Config.NOMINATIM_URL,
        params={"q": query, "format": "json", "limit": 1, "addressdetails": 1},
        headers={"User-Agent": "GPTC-Palakkad-SITTTR-TA-Bill-System/2.0"},
        timeout=Config.DISTANCE_API_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    if not data:
        return None
    return {
        "lat": float(data[0]["lat"]),
        "lon": float(data[0]["lon"]),
        "display_name": data[0].get("display_name", place_name),
    }


def _google_routes_distance_km(origin: str, destination: str):
    """Compute actual road distance using Google Maps Routes API when API key is configured."""
    if not Config.GOOGLE_MAPS_API_KEY:
        return None
    resp = requests.post(
        Config.GOOGLE_ROUTES_URL,
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": Config.GOOGLE_MAPS_API_KEY,
            "X-Goog-FieldMask": "routes.distanceMeters,routes.duration",
        },
        json={
            "origin": {"address": origin},
            "destination": {"address": destination},
            "travelMode": "DRIVE",
            "routingPreference": "TRAFFIC_UNAWARE",
            "units": "METRIC",
        },
        timeout=Config.DISTANCE_API_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    routes = data.get("routes") or []
    if not routes or "distanceMeters" not in routes[0]:
        return None
    return _round2(routes[0]["distanceMeters"] / 1000.0)


def suggest_locations(query_text: str):
    """Return destination autocomplete suggestions via Google Places or Nominatim."""
    q = (query_text or "").strip()
    if len(q) < 3:
        return []

    if Config.GOOGLE_MAPS_API_KEY:
        try:
            resp = requests.post(
                Config.GOOGLE_PLACES_AUTOCOMPLETE_URL,
                headers={
                    "Content-Type": "application/json",
                    "X-Goog-Api-Key": Config.GOOGLE_MAPS_API_KEY,
                },
                json={
                    "input": q,
                    "includedRegionCodes": ["in"],
                },
                timeout=Config.DISTANCE_API_TIMEOUT,
            )
            resp.raise_for_status()
            preds = resp.json().get("suggestions") or []
            results = []
            for item in preds[:6]:
                text = (item.get("placePrediction") or {}).get("text", {}).get("text")
                if text:
                    results.append(text)
            if results:
                return results
        except Exception:
            pass

    try:
        resp = requests.get(
            Config.NOMINATIM_URL,
            params={"q": f"{q}, Kerala, India" if "india" not in q.lower() else q, "format": "json", "limit": 6},
            headers={"User-Agent": "GPTC-Palakkad-SITTTR-TA-Bill-System/2.0"},
            timeout=Config.DISTANCE_API_TIMEOUT,
        )
        resp.raise_for_status()
        return [item.get("display_name") for item in (resp.json() or []) if item.get("display_name")]
    except Exception:
        return []


def calculate_distance_km(departure_station: str, arrival_station: str, trip_type: str = "one_way"):
    """
    Calculate real road distance in KM using Google Maps Routes API (when configured)
    or OpenStreetMap Nominatim + OSRM driving route API.
    Never returns random, fixed, or straight-line distances.
    """
    dep = (departure_station or "").strip() or Config.DEFAULT_ORIGIN
    arr = (arrival_station or "").strip()
    trip = "round_trip" if (trip_type or "").strip().lower() == "round_trip" else "one_way"

    if not arr:
        return {
            "available": False,
            "one_way_km": None,
            "distance_km": None,
            "trip_type": trip,
            "source": "none",
            "message": "Destination location is required to calculate road distance.",
        }

    if dep.lower() == arr.lower():
        return {
            "available": True,
            "one_way_km": 0.0,
            "distance_km": 0.0,
            "trip_type": trip,
            "source": "same_station",
            "message": "Origin and destination are the same.",
        }

    # 1. Try Google Maps Routes API if GOOGLE_MAPS_API_KEY is configured
    if Config.GOOGLE_MAPS_API_KEY:
        try:
            one_way_km = _google_routes_distance_km(dep, arr)
            if one_way_km is not None:
                effective_km = _round2(one_way_km * 2.0) if trip == "round_trip" else one_way_km
                return {
                    "available": True,
                    "one_way_km": one_way_km,
                    "distance_km": effective_km,
                    "trip_type": trip,
                    "source": "google_routes",
                    "message": (
                        f"Google Routes road distance: {one_way_km:.2f} km one-way"
                        + (f" ({effective_km:.2f} km round-trip)" if trip == "round_trip" else "")
                    ),
                }
        except Exception:
            # Fall through to OSRM if Google Routes fails
            pass

    # 2. OpenStreetMap Nominatim geocoding + OSRM driving road-route API
    try:
        origin_geo = _geocode_nominatim(dep)
        if not origin_geo:
            return {
                "available": False,
                "one_way_km": None,
                "distance_km": None,
                "trip_type": trip,
                "source": "geocode_not_found",
                "message": f"Starting location could not be found: '{dep}'. Please check the name or enter KM manually.",
            }
        dest_geo = _geocode_nominatim(arr)
        if not dest_geo:
            return {
                "available": False,
                "one_way_km": None,
                "distance_km": None,
                "trip_type": trip,
                "source": "geocode_not_found",
                "message": f"Destination could not be found: '{arr}'. Please refine the destination or enter KM manually.",
            }

        route_url = (
            f"{Config.OSRM_URL}/{origin_geo['lon']},{origin_geo['lat']};"
            f"{dest_geo['lon']},{dest_geo['lat']}"
        )
        route_resp = requests.get(
            route_url,
            params={"overview": "false"},
            headers={"User-Agent": "GPTC-Palakkad-SITTTR-TA-Bill-System/2.0"},
            timeout=Config.DISTANCE_API_TIMEOUT,
        )
        route_resp.raise_for_status()
        routes = (route_resp.json() or {}).get("routes") or []
        if not routes:
            return {
                "available": False,
                "one_way_km": None,
                "distance_km": None,
                "trip_type": trip,
                "source": "route_not_found",
                "message": "No driving road route found between the selected locations. Please enter KM manually.",
            }

        one_way_km = _round2(routes[0]["distance"] / 1000.0)
        effective_km = _round2(one_way_km * 2.0) if trip == "round_trip" else one_way_km
        return {
            "available": True,
            "one_way_km": one_way_km,
            "distance_km": effective_km,
            "trip_type": trip,
            "source": "osrm",
            "message": (
                f"OSRM road distance: {one_way_km:.2f} km one-way"
                + (f" ({effective_km:.2f} km round-trip)" if trip == "round_trip" else "")
            ),
        }
    except Exception:
        return {
            "available": False,
            "one_way_km": None,
            "distance_km": None,
            "trip_type": trip,
            "source": "api_unavailable",
            "message": "Road routing API is unavailable right now. Please enter distance (KM) manually.",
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


def get_approved_default_rate_per_km(rates: list) -> float:
    """Return the Admin-configured Approved Rate Per KM."""
    for r in rates:
        if r.get("is_active") and r.get("rate_key") == "APPROVED_RATE_PER_KM":
            return _to_float(r.get("rate_value"), 0.0)
    return 0.0


def match_fare_rate(rates, mode_of_journey: str, basic_pay: float) -> float:
    """Find best matching configurable fare_per_km rate, falling back to APPROVED_RATE_PER_KM."""
    mode_lower = (mode_of_journey or "").strip().lower()
    active_fares = [
        r for r in rates
        if r.get("is_active") and r.get("category") == "fare_per_km"
        and _to_float(r.get("min_basic_pay")) <= basic_pay <= _to_float(r.get("max_basic_pay"), 9999999.99)
    ]
    matched_rate = 0.0
    for r in active_fares:
        if (r.get("mode_name") or "").strip().lower() == mode_lower:
            matched_rate = _to_float(r.get("rate_value"))
            break
    if matched_rate == 0.0:
        for r in active_fares:
            m = (r.get("mode_name") or "").strip().lower()
            if m and (m in mode_lower or mode_lower in m):
                matched_rate = _to_float(r.get("rate_value"))
                break
    if matched_rate > 0.0:
        return matched_rate
    return get_approved_default_rate_per_km(rates)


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
    """Validate and compute one-way/round-trip KM, fare, incidental expenses, DA, and total."""
    trip_type = "round_trip" if str(row.get("trip_type") or "").strip().lower() == "round_trip" else "one_way"

    one_way_input = row.get("one_way_km")
    dist_input = row.get("distance_km")
    if one_way_input is not None and str(one_way_input).strip() != "":
        one_way_km = max(0.0, _round2(_to_float(one_way_input, 0.0)))
        distance_km = _round2(one_way_km * 2.0) if trip_type == "round_trip" else one_way_km
    else:
        distance_km = max(0.0, _round2(_to_float(dist_input, 0.0)))
        one_way_km = _round2(distance_km / 2.0) if trip_type == "round_trip" else distance_km

    no_of_journeys = max(1.0, _round2(_to_float(row.get("no_of_journeys"), 1.0)))
    mode = (row.get("mode_of_journey") or "").strip()

    fare_manual = bool(row.get("fare_manual_override"))
    da_manual = bool(row.get("da_manual_override"))

    if fare_manual:
        fare_amount = max(0.0, _round2(_to_float(row.get("fare_amount"), 0.0)))
    else:
        fare_rate = match_fare_rate(rates, mode, basic_pay)
        fare_amount = _round2(distance_km * fare_rate * no_of_journeys)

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
        "trip_type": trip_type,
        "one_way_km": one_way_km,
        "distance_km": distance_km,
        "distance_source": (row.get("distance_source") or "manual").strip()[:40],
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
    """Convert numeric INR amount to Indian English words."""
    val = Decimal(str(_round2(max(0.0, _to_float(amount, 0.0)))))
    rupees = int(val)
    paise = int((val - rupees) * 100)
    words = _indian_int_words(rupees)
    if paise > 0:
        words = f"{words} and {_two_digits(paise)} Paise"
    return words
