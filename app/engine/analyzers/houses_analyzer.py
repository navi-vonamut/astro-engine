from typing import List, Dict, Any, Optional

# Маппинг современных и традиционных управителей знаков
SIGN_RULERS_MODERN = {
    "ari": "Mars", "aries": "Mars",
    "tau": "Venus", "taurus": "Venus",
    "gem": "Mercury", "gemini": "Mercury",
    "can": "Moon", "cancer": "Moon",
    "leo": "Sun",
    "vir": "Mercury", "virgo": "Mercury",
    "lib": "Venus", "libra": "Venus",
    "sco": "Pluto", "scorpio": "Pluto",
    "sag": "Jupiter", "sagittarius": "Jupiter",
    "cap": "Saturn", "capricorn": "Saturn",
    "aqu": "Uranus", "aquarius": "Uranus",
    "pis": "Neptune", "pisces": "Neptune",
}

SIGN_RULERS_TRADITIONAL = {
    "sco": "Mars", "scorpio": "Mars",
    "aqu": "Saturn", "aquarius": "Saturn",
    "pis": "Jupiter", "pisces": "Jupiter"
}

# Мажорные реальные планеты, определяющие обитаемость дома
MAJOR_PLANETS = {
    "Sun", "Moon", "Mercury", "Venus", "Mars",
    "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"
}

# Угловые точки, которые не являются телами в доме
NON_PLANET_OBJECTS = {
    "Ascendant", "Descendant", "Medium_Coeli", "Imum_Coeli",
    "Vertex", "Fortune"
}


def get_ruler_for_sign(sign: str) -> str:
    if not sign:
        return "Mars"
    s = str(sign).lower().strip()
    # Точное совпадение
    if s in SIGN_RULERS_MODERN:
        return SIGN_RULERS_MODERN[s]
    # По 3-буквенному префиксу (Ari, Tau, Gem...)
    prefix = s[:3]
    return SIGN_RULERS_MODERN.get(prefix, "Mars")


def get_co_ruler_for_sign(sign: str) -> Optional[str]:
    if not sign:
        return None
    s = str(sign).lower().strip()
    if s in SIGN_RULERS_TRADITIONAL:
        return SIGN_RULERS_TRADITIONAL[s]
    prefix = s[:3]
    return SIGN_RULERS_TRADITIONAL.get(prefix, None)


def analyze_houses(
    houses_list: List[Dict[str, Any]],
    planets_list: List[Dict[str, Any]],
    aspects_list: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """
    Анализирует все 12 астрологических домов:
    - Определяет is_empty (наличие реальных планет внутри дома).
    - Находит знак на куспиде и планету-управителя (ruler_planet).
    - Определяет положение управителя (ruler_house, ruler_sign, ruler_degree).
    - Собирает массив аспектов управителя (ruler_aspects).
    - Рассчитывает house_tension_score и tension_level (LOW, MEDIUM, HARD).
    """
    analysis_results: List[Dict[str, Any]] = []

    # Быстрый индекс планет по имени
    planets_by_name: Dict[str, Dict[str, Any]] = {
        p.get("name"): p for p in planets_list if p.get("name")
    }

    # Группировка планет по номерам домов (1..12)
    planets_in_houses: Dict[int, List[Dict[str, Any]]] = {h: [] for h in range(1, 13)}
    for p in planets_list:
        p_name = p.get("name")
        p_house = p.get("house")
        if p_name and p_name not in NON_PLANET_OBJECTS and p_house in planets_in_houses:
            planets_in_houses[p_house].append(p)

    for i in range(1, 13):
        # Находим дом в переданном houses_list
        h_obj = next((h for h in houses_list if h.get("house") == i), None)
        if not h_obj and i - 1 < len(houses_list):
            h_obj = houses_list[i - 1]

        cusp_sign = h_obj.get("sign", "") if h_obj else ""
        cusp_degree = round(float(h_obj.get("degree", 0.0)), 2) if h_obj else 0.0
        cusp_abs_pos = round(float(h_obj.get("abs_pos", 0.0)), 2) if h_obj else 0.0

        # Планеты внутри дома
        all_in_house = planets_in_houses.get(i, [])
        resident_major = [
            p.get("name") for p in all_in_house
            if p.get("name") in MAJOR_PLANETS
        ]
        all_names_in_house = [p.get("name") for p in all_in_house if p.get("name")]

        # Дом пуст, если в нем нет ни одной мажорной планеты
        is_empty = (len(resident_major) == 0)

        # 1. Управитель знака на куспиде
        ruler_planet = get_ruler_for_sign(cusp_sign)
        co_ruler_planet = get_co_ruler_for_sign(cusp_sign)

        # 2. Положение управителя
        ruler_obj = planets_by_name.get(ruler_planet)
        ruler_house = ruler_obj.get("house") if ruler_obj else None
        ruler_sign = ruler_obj.get("sign") if ruler_obj else None
        ruler_degree = round(float(ruler_obj.get("degree", 0.0)), 2) if ruler_obj else None
        ruler_is_retro = bool(ruler_obj.get("is_retro", False)) if ruler_obj else False

        # 3. Аспекты управителя
        ruler_aspects: List[Dict[str, Any]] = []
        tension_points = 0.0
        harmony_points = 0.0

        for asp in aspects_list:
            p1 = asp.get("p1")
            p2 = asp.get("p2")
            if p1 == ruler_planet or p2 == ruler_planet:
                other_planet = p2 if p1 == ruler_planet else p1
                asp_type = asp.get("type", "")
                orb = round(float(asp.get("orb", 0.0)), 2)

                # Классификация напряженности
                is_tense = asp_type in ["square", "opposition"]
                is_harmonic = asp_type in ["trine", "sextile"]

                # Вес орбиса
                weight = 1.3 if orb <= 2.0 else (1.1 if orb <= 4.0 else 1.0)

                if asp_type in ["square", "opposition"]:
                    tension_points += 3.0 * weight
                elif asp_type == "conjunction":
                    if other_planet in ["Saturn", "Pluto", "Mars", "Lilith", "Mean_Lilith"]:
                        is_tense = True
                        tension_points += 2.5 * weight
                    elif other_planet == "Sun" and orb <= 8.5:
                        is_tense = True
                        tension_points += 2.0 * weight
                    elif other_planet in ["Venus", "Jupiter", "Selena"]:
                        is_harmonic = True
                        harmony_points += 2.0 * weight
                    else:
                        harmony_points += 1.0
                elif asp_type in ["semisquare", "sesquiquadrate", "quincunx"]:
                    is_tense = True
                    tension_points += 1.0 * weight
                elif asp_type == "trine":
                    harmony_points += 2.5 * weight
                elif asp_type == "sextile":
                    harmony_points += 1.5 * weight

                ruler_aspects.append({
                    "aspect": asp_type,
                    "planet": other_planet,
                    "orb": orb,
                    "is_tense": is_tense,
                    "is_harmonic": is_harmonic
                })

        # Сортируем аспекты по точности орбиса (от самых точных к широким)
        ruler_aspects.sort(key=lambda a: a.get("orb", 99.0))

        # 4. Расчет house_tension_score и tension_level
        # Напряженные аспекты формируют стресс дома, гармоничные смягчают
        net_tension = max(0.0, round(tension_points - (harmony_points * 0.4), 1))

        if net_tension <= 2.0:
            tension_level = "LOW"
        elif net_tension <= 5.5:
            tension_level = "MEDIUM"
        else:
            tension_level = "HARD"

        house_info = {
            "house": i,
            "is_empty": is_empty,
            "planets": resident_major,
            "all_planets": all_names_in_house,
            "cusp_sign": cusp_sign,
            "cusp_degree": cusp_degree,
            "cusp_abs_pos": cusp_abs_pos,
            "ruler_planet": ruler_planet,
            "ruler_house": ruler_house,
            "ruler_sign": ruler_sign,
            "ruler_degree": ruler_degree,
            "ruler_is_retro": ruler_is_retro,
            "co_ruler_planet": co_ruler_planet,
            "ruler_aspects": ruler_aspects,
            "house_tension_score": net_tension,
            "tension_level": tension_level
        }
        analysis_results.append(house_info)

    return analysis_results

