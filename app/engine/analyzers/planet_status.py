# planet_status.py

CORE_PLANETS = {
    'Sun', 'Moon', 'Mercury', 'Venus', 'Mars',
    'Jupiter', 'Saturn', 'Uranus', 'Neptune', 'Pluto',
}
CORE_ANGLES = {'Ascendant', 'Descendant', 'Medium_Coeli', 'Imum_Coeli'}
CORE_TARGETS = CORE_PLANETS | CORE_ANGLES
MAJOR_ASPECT_TYPES = {'conjunction', 'sextile', 'square', 'trine', 'opposition'}


def _score_aspect_bucket(
    status_map: dict,
    target: str,
    other: str,
    aspect: str,
    aspect_orb: float,
    malefics: list,
    benefics: list,
) -> None:
    if target not in status_map:
        status_map[target] = {"harmony": 0, "tension": 0, "total": 0, "harmony_pct": 0, "tension_pct": 0}
    harm = 0
    tens = 0
    if aspect == 'trine':
        harm += 3
    elif aspect == 'sextile':
        harm += 2
    elif aspect in ['square', 'opposition']:
        tens += 3
    elif aspect == 'conjunction':
        if other == 'Sun' and aspect_orb <= 8.5:
            tens += 3
        elif other in malefics:
            tens += 2
        elif other in benefics:
            harm += 2
        else:
            harm += 1
    elif aspect in ['semisquare', 'sesquiquadrate', 'quincunx']:
        tens += 1
    elif aspect in ['quintile', 'biquintile', 'semisextile']:
        harm += 1

    status_map[target]["harmony"] += harm
    status_map[target]["tension"] += tens


def _finalize_pcts(status_map: dict) -> dict:
    for data in status_map.values():
        total = data["harmony"] + data["tension"]
        data["total"] = total
        if total > 0:
            data["harmony_pct"] = round((data["harmony"] / total) * 100)
            data["tension_pct"] = round((data["tension"] / total) * 100)
    return status_map


def calculate_planet_status_split(aspects_list):
    """
    Возвращает (planet_status, extra_status):
    - planet_status: строго 10 планет и только по мажорным аспектам (0/60/90/120/180) с 10 планетами и 4 углами.
    - extra_status: статистика фиктивных точек и астероидов (без перекоса основных планет).
    """
    malefics = ['Mars', 'Saturn', 'Uranus', 'Neptune', 'Pluto']
    benefics = ['Venus', 'Jupiter']

    core_status = {p: {"harmony": 0, "tension": 0, "total": 0, "harmony_pct": 0, "tension_pct": 0} for p in CORE_PLANETS}
    extra_status = {}

    for a in aspects_list:
        p1 = a.get("p1")
        p2 = a.get("p2")
        a_type = str(a.get("type") or "").lower()
        orb = float(a.get("orb", 99) or 99)
        if not p1 or not p2:
            continue

        is_major_asp = a_type in MAJOR_ASPECT_TYPES
        if is_major_asp and p1 in CORE_PLANETS and p2 in CORE_TARGETS:
            _score_aspect_bucket(core_status, p1, p2, a_type, orb, malefics, benefics)
        elif p1 not in CORE_PLANETS:
            _score_aspect_bucket(extra_status, p1, p2, a_type, orb, malefics, benefics)

        if is_major_asp and p2 in CORE_PLANETS and p1 in CORE_TARGETS:
            _score_aspect_bucket(core_status, p2, p1, a_type, orb, malefics, benefics)
        elif p2 not in CORE_PLANETS:
            _score_aspect_bucket(extra_status, p2, p1, a_type, orb, malefics, benefics)

    return _finalize_pcts(core_status), _finalize_pcts(extra_status)


def calculate_planet_status(aspects_list):
    """Совместимая обёртка: возвращает только очищенный planet_status (10 планет)."""
    core_status, _ = calculate_planet_status_split(aspects_list)
    return core_status