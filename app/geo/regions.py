"""Macroregion classification and country helpers for the 5,000+ city database."""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

MACROREGION_KEYS = (
    "world",
    "europe",
    "cis",
    "asia",
    "middle_east",
    "north_america",
    "latin_america",
    "oceania",
    "africa",
)

COUNTRY_TO_REGION: Dict[str, str] = {
    # Europe
    "AL": "europe", "AT": "europe", "BA": "europe", "BE": "europe", "BG": "europe",
    "CH": "europe", "CY": "europe", "CZ": "europe", "DE": "europe", "DK": "europe",
    "EE": "europe", "ES": "europe", "FI": "europe", "FR": "europe", "GB": "europe",
    "GR": "europe", "HR": "europe", "HU": "europe", "IE": "europe", "IS": "europe",
    "IT": "europe", "LT": "europe", "LV": "europe", "ME": "europe", "MK": "europe",
    "NL": "europe", "NO": "europe", "PL": "europe", "PT": "europe", "RO": "europe",
    "RS": "europe", "SE": "europe", "SI": "europe", "SK": "europe", "XK": "europe",

    # CIS & Post-Soviet
    "AM": "cis", "AZ": "cis", "BY": "cis", "GE": "cis", "KG": "cis",
    "KZ": "cis", "MD": "cis", "RU": "cis", "TJ": "cis", "TM": "cis",
    "UA": "cis", "UZ": "cis",

    # Middle East
    "AE": "middle_east", "BH": "middle_east", "IL": "middle_east", "IQ": "middle_east",
    "IR": "middle_east", "JO": "middle_east", "KW": "middle_east", "LB": "middle_east",
    "OM": "middle_east", "PS": "middle_east", "QA": "middle_east", "SA": "middle_east",
    "SY": "middle_east", "TR": "middle_east", "YE": "middle_east",

    # Asia
    "AF": "asia", "BD": "asia", "BT": "asia", "CN": "asia", "HK": "asia",
    "ID": "asia", "IN": "asia", "JP": "asia", "KH": "asia", "KP": "asia",
    "KR": "asia", "LA": "asia", "LK": "asia", "MM": "asia", "MN": "asia",
    "MO": "asia", "MV": "asia", "MY": "asia", "NP": "asia", "PH": "asia",
    "PK": "asia", "SG": "asia", "TH": "asia", "TL": "asia", "TW": "asia",
    "VN": "asia",

    # North America
    "CA": "north_america", "US": "north_america",

    # Latin America & Caribbean
    "AR": "latin_america", "BB": "latin_america", "BO": "latin_america", "BR": "latin_america",
    "BS": "latin_america", "CL": "latin_america", "CO": "latin_america", "CR": "latin_america",
    "CU": "latin_america", "CW": "latin_america", "DO": "latin_america", "EC": "latin_america",
    "GT": "latin_america", "GY": "latin_america", "HN": "latin_america", "HT": "latin_america",
    "JM": "latin_america", "MX": "latin_america", "NI": "latin_america", "PA": "latin_america",
    "PE": "latin_america", "PR": "latin_america", "PY": "latin_america", "SR": "latin_america",
    "SV": "latin_america", "UY": "latin_america", "VE": "latin_america",

    # Oceania
    "AU": "oceania", "NZ": "oceania", "PG": "oceania",

    # Africa
    "AO": "africa", "BF": "africa", "BI": "africa", "BJ": "africa", "BW": "africa",
    "CD": "africa", "CF": "africa", "CG": "africa", "CI": "africa", "CM": "africa",
    "CV": "africa", "DJ": "africa", "DZ": "africa", "EG": "africa", "EH": "africa",
    "ER": "africa", "ET": "africa", "GA": "africa", "GH": "africa", "GM": "africa",
    "GN": "africa", "GQ": "africa", "GW": "africa", "KE": "africa", "LR": "africa",
    "LS": "africa", "LY": "africa", "MA": "africa", "MG": "africa", "ML": "africa",
    "MR": "africa", "MU": "africa", "MW": "africa", "MZ": "africa", "NA": "africa",
    "NE": "africa", "NG": "africa", "RE": "africa", "RW": "africa", "SD": "africa",
    "SL": "africa", "SN": "africa", "SO": "africa", "SS": "africa", "SZ": "africa",
    "TD": "africa", "TG": "africa", "TN": "africa", "TZ": "africa", "UG": "africa",
    "ZA": "africa", "ZM": "africa", "ZW": "africa",
}


def normalize_region(region: Optional[str]) -> str:
    reg = str(region or "world").strip().lower()
    if reg in MACROREGION_KEYS:
        return reg
    aliases = {
        "americas": "north_america",
        "america": "north_america",
        "latam": "latin_america",
        "south_america": "latin_america",
        "mena": "middle_east",
        "eu": "europe",
    }
    return aliases.get(reg, "world")


def get_macroregion(country_code: Optional[str]) -> str:
    if not country_code:
        return "world"
    return COUNTRY_TO_REGION.get(str(country_code).strip().upper(), "world")


def resolve_country_code_from_coords(
    lat: float,
    lon: float,
    cities: List[Dict],
) -> Optional[str]:
    """Find ISO-2 country code of the nearest city to birth coordinates."""
    if not cities:
        return None
    best_dist = float("inf")
    best_cc: Optional[str] = None
    cos_lat = math.cos(math.radians(float(lat)))
    for c in cities:
        dlat = float(c["lat"]) - float(lat)
        dlon = ((float(c["lon"]) - float(lon) + 180.0) % 360.0) - 180.0
        d2 = dlat * dlat + (dlon * cos_lat) * (dlon * cos_lat)
        if d2 < best_dist:
            best_dist = d2
            best_cc = str(c.get("country") or "").upper() or None
    return best_cc


def get_supported_countries(cities: List[Dict]) -> List[Dict[str, object]]:
    """Return distinct country codes in DB with city counts and macroregion."""
    counts: Dict[str, int] = {}
    for c in cities:
        cc = str(c.get("country") or "").upper()
        if cc:
            counts[cc] = counts.get(cc, 0) + 1
    out: List[Tuple[str, int]] = sorted(counts.items(), key=lambda kv: kv[0])
    return [
        {
            "country_code": cc,
            "macroregion": get_macroregion(cc),
            "cities_count": cnt,
        }
        for cc, cnt in out
    ]
