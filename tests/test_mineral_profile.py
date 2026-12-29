from app.engine.analyzers.elemental_therapy_engine import SIGN_RULERS
from app.engine.analyzers.mineral_profile import build_chart_mineral_profile


def test_elemental_therapy_pisces_ruler_fixed():
    assert SIGN_RULERS["pis"] == "Neptune"


def test_mineral_profile_ranks_vulnerable_personal_above_dignified_jupiter():
    natal = {
        "meta": {"chart_ruler": "Mercury"},
        "planets": [
            {"name": "Sun", "sign": "Cap", "sign_id": 9, "house": 2, "is_combust": False, "is_cazimi": False, "is_retro": False},
            {"name": "Moon", "sign": "Vir", "sign_id": 5, "house": 12, "is_combust": False, "is_cazimi": False, "is_retro": False},
            {"name": "Mercury", "sign": "Cap", "sign_id": 9, "house": 2, "is_combust": True, "is_cazimi": False, "is_retro": True},
            {"name": "Venus", "sign": "Cap", "sign_id": 9, "house": 2, "is_combust": False, "is_cazimi": False, "is_retro": False},
            {"name": "Mars", "sign": "Tau", "sign_id": 1, "house": 5, "is_combust": False, "is_cazimi": False, "is_retro": False},
            {"name": "Jupiter", "sign": "Can", "sign_id": 3, "house": 10, "is_combust": False, "is_cazimi": False, "is_retro": False},
            {"name": "Saturn", "sign": "Cap", "sign_id": 9, "house": 2, "is_combust": False, "is_cazimi": False, "is_retro": False},
            {"name": "Uranus", "sign": "Cap", "sign_id": 9, "house": 2, "is_combust": False, "is_cazimi": False, "is_retro": False},
            {"name": "Neptune", "sign": "Cap", "sign_id": 9, "house": 2, "is_combust": False, "is_cazimi": False, "is_retro": False},
            {"name": "Pluto", "sign": "Sco", "sign_id": 7, "house": 1, "is_combust": False, "is_cazimi": False, "is_retro": False},
            {"name": "Mean_Lilith", "sign": "Leo", "sign_id": 4, "house": 10},
            {"name": "True_North_Lunar_Node", "sign": "Aqu", "sign_id": 10, "house": 4},
        ],
        "aspects": [
            {"p1": "Pluto", "p2": "Moon", "type": "square", "orb": 1.2},
            {"p1": "Mean_Lilith", "p2": "Moon", "type": "square", "orb": 0.5},
            {"p1": "True_North_Lunar_Node", "p2": "Mercury", "type": "opposition", "orb": 0.8},
            {"p1": "Jupiter", "p2": "Moon", "type": "trine", "orb": 1.5},
            {"p1": "Sun", "p2": "Saturn", "type": "conjunction", "orb": 3.0},
            {"p1": "Mercury", "p2": "Sun", "type": "conjunction", "orb": 4.0},
            {"p1": "Mars", "p2": "Jupiter", "type": "sextile", "orb": 2.0},
            {"p1": "Venus", "p2": "Jupiter", "type": "trine", "orb": 3.0},
        ],
        "compensatory_patterns": [],
        "balance": {
            "elements": {
                "fire": 1, "fire_percentage": 8,
                "earth": 5, "earth_percentage": 46,
                "air": 1, "air_percentage": 10,
                "water": 4, "water_percentage": 36,
            },
            "qualities": {
                "cardinal": 6, "cardinal_percentage": 55,
                "fixed": 2, "fixed_percentage": 18,
                "mutable": 3, "mutable_percentage": 27,
            },
        },
    }
    prof = build_chart_mineral_profile(natal)
    top_names = [x["planet"] for x in prof["top_vulnerable_planets"][:2]]
    assert "mercury" in top_names and "moon" in top_names
    assert "jupiter" not in [x["planet"] for x in prof["top_vulnerable_planets"]]

    aggressor_names = [x["planet"] for x in prof["aggressors"]]
    assert "pluto" in aggressor_names
    assert "lilith" not in aggressor_names
    assert "north_node" not in aggressor_names
    assert "jupiter" in [x["planet"] for x in prof["grounding_planets"]]

    assert prof["elements_status"]["fire"]["status"] == "deficiency"
    assert prof["elements_status"]["air"]["status"] == "deficiency"
    assert prof["elements_status"]["earth"]["status"] == "excess"
    assert prof["modalities_status"]["cardinal"]["status"] == "excess"
