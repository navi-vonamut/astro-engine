# app/engine/analyzers/elemental_therapy_engine.py
"""
ElementalTherapyEngine: Модуль расчета Стихии Тени и Динамического Терапевтического Профиля.
=============================================================================================
Определяет психотерапевтическую школу и стиль коммуникации (Tone of Voice) для AI-навигатора
Гвидо на основе архитектуры 12 Дома натальной карты (подсознание, вытесненные страхи, тень).

Алгоритм расчета Стихии Тени (каскад приоритетов):
1. Планеты в 12 Доме (высший приоритет):
   Если в 12 доме есть планеты, берем стихию знака самой значимой / проблемной планеты.
2. Куспид 12 Дома (второй приоритет):
   Если 12 дом пуст, берем стихию знака на куспиде 12 дома.
3. Управитель 12 Дома (метаданные / комбинированный профиль):
   Определяем управителя куспида 12 дома и стихию его знака.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Set, Tuple, Union
from pydantic import BaseModel, ConfigDict, Field

logger = logging.getLogger("ElementalTherapyEngine")

# Базовые стихии Зодиака
ELEMENT_EARTH = "EARTH"
ELEMENT_FIRE = "FIRE"
ELEMENT_WATER = "WATER"
ELEMENT_AIR = "AIR"

# Маппинг знаков Зодиака на стихии
SIGN_ELEMENTS: Dict[str, str] = {
    # FIRE (Огонь)
    "aries": ELEMENT_FIRE, "ari": ELEMENT_FIRE, "овен": ELEMENT_FIRE,
    "leo": ELEMENT_FIRE, "лев": ELEMENT_FIRE,
    "sagittarius": ELEMENT_FIRE, "sag": ELEMENT_FIRE, "стрелец": ELEMENT_FIRE,

    # EARTH (Земля)
    "taurus": ELEMENT_EARTH, "tau": ELEMENT_EARTH, "телец": ELEMENT_EARTH,
    "virgo": ELEMENT_EARTH, "vir": ELEMENT_EARTH, "дева": ELEMENT_EARTH,
    "capricorn": ELEMENT_EARTH, "cap": ELEMENT_EARTH, "козерог": ELEMENT_EARTH,

    # AIR (Воздух)
    "gemini": ELEMENT_AIR, "gem": ELEMENT_AIR, "близнецы": ELEMENT_AIR,
    "libra": ELEMENT_AIR, "lib": ELEMENT_AIR, "весы": ELEMENT_AIR,
    "aquarius": ELEMENT_AIR, "aqu": ELEMENT_AIR, "водолей": ELEMENT_AIR,

    # WATER (Вода)
    "cancer": ELEMENT_WATER, "can": ELEMENT_WATER, "рак": ELEMENT_WATER,
    "scorpio": ELEMENT_WATER, "sco": ELEMENT_WATER, "скорпион": ELEMENT_WATER,
    "pisces": ELEMENT_WATER, "pis": ELEMENT_WATER, "рыбы": ELEMENT_WATER,
}

# Маппинг современных управителей знаков
SIGN_RULERS: Dict[str, str] = {
    "aries": "Mars", "ari": "Mars", "овен": "Mars",
    "taurus": "Venus", "tau": "Venus", "телец": "Venus",
    "gemini": "Mercury", "gem": "Mercury", "близнецы": "Mercury",
    "cancer": "Moon", "can": "Moon", "рак": "Moon",
    "leo": "Sun", "лев": "Sun",
    "virgo": "Mercury", "vir": "Mercury", "дева": "Mercury",
    "libra": "Venus", "lib": "Venus", "весы": "Venus",
    "scorpio": "Pluto", "sco": "Pluto", "скорпион": "Pluto",
    "sagittarius": "Jupiter", "sag": "Jupiter", "стрелец": "Jupiter",
    "capricorn": "Saturn", "cap": "Saturn", "козерог": "Saturn",
    "aquarius": "Uranus", "aqu": "Uranus", "водолей": "Uranus",
    "pisces": "Neptune", "pis": ELEMENT_WATER, "рыбы": "Neptune",
}

# Базовые веса архетипической значимости и тяжести планет в 12 доме
PLANET_SHADOW_WEIGHTS: Dict[str, int] = {
    "pluto": 10,
    "saturn": 9,
    "sun": 9,
    "moon": 9,
    "mars": 8,
    "lilith": 8,
    "mean_lilith": 8,
    "uranus": 7,
    "neptune": 7,
    "jupiter": 7,
    "mercury": 6,
    "venus": 6,
    "chiron": 6,
    "true_north_lunar_node": 5,
    "mean_north_lunar_node": 5,
    "north_node": 5,
    "true_node": 5,
    "node": 5,
}

# Игнорируемые углы и фиктивные точки
BLACKLIST_POINTS: Set[str] = {
    "ascendant", "descendant", "medium_coeli", "imum_coeli",
    "vertex", "fortune", "mc", "ic", "asc", "dsc", "east_point"
}

# Конфигурация терапевтических школ и Tone of Voice по стихиям
ELEMENTAL_THERAPY_CONFIG: Dict[str, Dict[str, Any]] = {
    ELEMENT_EARTH: {
        "shadow_element": ELEMENT_EARTH,
        "therapy_school": "Transactional Analysis",
        "ai_tov_directive": "Be structured, logical, dry, and analytical. Use bullet points and probabilities.",
        "unlocked_core_tools": ["wiki", "kanban", "mind_map"],
        "element_ru": "Земля",
        "school_ru": "Трансактный анализ, КПТ",
        "description_ru": "Холодная логика, эго-состояние Взрослого, структурированность, опора на факты и вероятности.",
    },
    ELEMENT_FIRE: {
        "shadow_element": ELEMENT_FIRE,
        "therapy_school": "Provocative Therapy",
        "ai_tov_directive": "Be energetic, provocative, challenging, and dynamic. Legalize anger and righteous rage, push for healthy sparring, cut through excuses, and stimulate immediate decisive action.",
        "unlocked_core_tools": ["kinetic_discharge", "challenge_tracker", "sprint_board"],
        "element_ru": "Огонь",
        "school_ru": "Провокативная терапия",
        "description_ru": "Энергичный, вызывающий, легализующий гнев стиль, подталкивающий к спаррингу и решительному действию.",
    },
    ELEMENT_WATER: {
        "shadow_element": ELEMENT_WATER,
        "therapy_school": "Jungian Shadow Psychoanalysis",
        "ai_tov_directive": "Be deep, metaphorical, immersive, and softly enveloping. Work directly with hidden archetypes, unexpressed grief, and subconscious wounds. Create a safe container for emotional depth.",
        "unlocked_core_tools": ["shadow_journal", "dream_catcher", "somatic_tracker"],
        "element_ru": "Вода",
        "school_ru": "Юнгианский теневой психоанализ",
        "description_ru": "Глубокий, метафоричный, обволакивающий стиль, исследующий скрытые мотивы, вытесненную боль и теневые архетипы.",
    },
    ELEMENT_AIR: {
        "shadow_element": ELEMENT_AIR,
        "therapy_school": "Narrative Therapy & Paradoxical Intention",
        "ai_tov_directive": "Act as a witty brainstorm partner. Use paradoxical questions, lateral thinking, reframing, and cognitive disruption to break obsolete mental thought loops and narrative traps.",
        "unlocked_core_tools": ["reframing_canvas", "logic_destructor", "insight_radar"],
        "element_ru": "Воздух",
        "school_ru": "Нарративная терапия, парадокс",
        "description_ru": "Брейншторм-партнер, задающий абсурдные и парадоксальные вопросы для слома стереотипов мышления.",
    },
}


def normalize_str(val: Any) -> str:
    """Приводит строку к нормализованному нижнему регистру без пробелов."""
    if not val:
        return ""
    return str(val).lower().strip().replace(" ", "").replace("_", "").replace("-", "")


def get_sign_element(sign: str) -> str:
    """Возвращает стихию знака Зодиака (EARTH, FIRE, WATER, AIR)."""
    norm = normalize_str(sign)
    return SIGN_ELEMENTS.get(norm, ELEMENT_EARTH)


class TherapeuticProfile(BaseModel):
    """
    Терапевтический профиль пользователя на основе Стихии Тени 12 Дома.
    """
    shadow_element: str = Field(description="Стихия Тени: EARTH, FIRE, WATER, AIR")
    therapy_school: str = Field(description="Психотерапевтическая школа")
    ai_tov_directive: str = Field(description="Директива Tone of Voice для ИИ-ассистента")
    unlocked_core_tools: List[str] = Field(default_factory=list, description="Разблокированные цифровые инструменты")
    element_ru: Optional[str] = None
    school_ru: Optional[str] = None
    source_type: Optional[str] = Field(default=None, description="Источник: planet_in_12 или cusp_12")
    source_planet: Optional[str] = Field(default=None, description="Планета-источник в 12 доме (если дом не пуст)")
    source_sign: Optional[str] = Field(default=None, description="Знак Зодиака источника")
    ruler_12: Optional[str] = Field(default=None, description="Управитель куспида 12 дома")
    ruler_sign: Optional[str] = Field(default=None, description="Знак управителя 12 дома")
    ruler_element: Optional[str] = Field(default=None, description="Стихия знака управителя 12 дома")
    description_ru: Optional[str] = None

    model_config = ConfigDict(extra="ignore")

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump(exclude_none=True)


class ElementalTherapyEngine:
    @classmethod
    def calculate_shadow_element(
        cls,
        houses: List[Dict[str, Any]],
        planets: List[Dict[str, Any]],
        aspects: Optional[List[Dict[str, Any]]] = None,
    ) -> Tuple[str, Dict[str, Any]]:
        aspects = aspects or []

        # 1. Поиск планет в 12 Доме
        planets_12: List[Dict[str, Any]] = []
        for p in (planets or []):
            if not isinstance(p, dict):
                continue
            p_name = p.get("name") or ""
            norm_name = normalize_str(p_name)
            if norm_name in BLACKLIST_POINTS:
                continue

            h_val = p.get("house")
            try:
                house_num = int(h_val) if h_val is not None else 0
            except (ValueError, TypeError):
                house_num = 0

            if house_num == 12:
                planets_12.append(p)

        # 2. Поиск куспида 12 Дома
        h12_obj = None
        for h in (houses or []):
            if not isinstance(h, dict):
                continue
            h_val = h.get("house")
            try:
                house_num = int(h_val) if h_val is not None else 0
            except (ValueError, TypeError):
                house_num = 0

            if house_num == 12:
                h12_obj = h
                break

        cusp_sign = (h12_obj.get("sign") if h12_obj else "") or "Pisces"
        cusp_element = get_sign_element(cusp_sign)

        # 3. Определение управителя 12 Дома
        norm_cusp = normalize_str(cusp_sign)
        ruler_12 = SIGN_RULERS.get(norm_cusp, "Neptune")
        norm_ruler = normalize_str(ruler_12)

        ruler_obj = None
        for p in (planets or []):
            if isinstance(p, dict) and normalize_str(p.get("name")) == norm_ruler:
                ruler_obj = p
                break

        ruler_sign = ruler_obj.get("sign") if ruler_obj else ""
        ruler_element = get_sign_element(ruler_sign) if ruler_sign else cusp_element

        # === КАСКАД ПРИОРИТЕТОВ ===
        chosen_element = ""
        source_type = ""
        source_planet = None
        source_sign = ""

        if planets_12:
            best_planet = None
            max_score = -1

            for p in planets_12:
                p_name = p.get("name") or "Planet"
                norm_p = normalize_str(p_name)
                base_weight = PLANET_SHADOW_WEIGHTS.get(norm_p, 5)

                affliction_score = 0
                for asp in aspects:
                    if not isinstance(asp, dict):
                        continue
                    p1_norm = normalize_str(asp.get("p1") or asp.get("planet1") or "")
                    p2_norm = normalize_str(asp.get("p2") or asp.get("planet2") or "")
                    if norm_p not in (p1_norm, p2_norm):
                        continue

                    asp_type = normalize_str(asp.get("type") or asp.get("aspect") or "")
                    other_norm = p2_norm if p1_norm == norm_p else p1_norm

                    if asp_type in ["square", "квадрат", "opposition", "оппозиция"]:
                        affliction_score += 5
                    elif other_norm == "sun" and asp_type in ["conjunction", "соединение"]:
                        orb_val = asp.get("orb", 99.0)
                        try:
                            orb = float(orb_val)
                            if orb <= 8.5:
                                affliction_score += 6
                        except (ValueError, TypeError):
                            affliction_score += 4
                    elif other_norm in ["saturn", "pluto", "mars", "lilith", "mean_lilith"] and asp_type in ["conjunction", "соединение"]:
                        affliction_score += 4

                if p.get("is_retro"):
                    affliction_score += 2

                total_score = base_weight + affliction_score
                if total_score > max_score:
                    max_score = total_score
                    best_planet = p

            if best_planet:
                source_planet = best_planet.get("name")
                source_sign = best_planet.get("sign") or cusp_sign
                chosen_element = get_sign_element(source_sign)
                source_type = "planet_in_12"
            else:
                source_type = "cusp_12"
                source_sign = cusp_sign
                chosen_element = cusp_element
        else:
            source_type = "cusp_12"
            source_sign = cusp_sign
            chosen_element = cusp_element

        meta = {
            "source_type": source_type,
            "source_planet": source_planet,
            "source_sign": source_sign,
            "cusp_sign": cusp_sign,
            "cusp_element": cusp_element,
            "ruler_12": ruler_12,
            "ruler_sign": ruler_sign,
            "ruler_element": ruler_element,
            "planets_in_12_count": len(planets_12),
        }

        return chosen_element, meta

    @classmethod
    def calculate_therapeutic_profile(
        cls,
        houses: List[Dict[str, Any]],
        planets: List[Dict[str, Any]],
        aspects: Optional[List[Dict[str, Any]]] = None,
    ) -> TherapeuticProfile:
        shadow_element, meta = cls.calculate_shadow_element(houses, planets, aspects)
        config = ELEMENTAL_THERAPY_CONFIG.get(shadow_element, ELEMENTAL_THERAPY_CONFIG[ELEMENT_EARTH])

        return TherapeuticProfile(
            shadow_element=shadow_element,
            therapy_school=config["therapy_school"],
            ai_tov_directive=config["ai_tov_directive"],
            unlocked_core_tools=list(config["unlocked_core_tools"]),
            element_ru=config.get("element_ru"),
            school_ru=config.get("school_ru"),
            source_type=meta.get("source_type"),
            source_planet=meta.get("source_planet"),
            source_sign=meta.get("source_sign"),
            ruler_12=meta.get("ruler_12"),
            ruler_sign=meta.get("ruler_sign"),
            ruler_element=meta.get("ruler_element"),
            description_ru=config.get("description_ru"),
        )


def calculate_shadow_element(
    houses: List[Dict[str, Any]],
    planets: List[Dict[str, Any]],
    aspects: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[str, Dict[str, Any]]:
    return ElementalTherapyEngine.calculate_shadow_element(houses, planets, aspects)


def calculate_therapeutic_profile(
    houses: List[Dict[str, Any]],
    planets: List[Dict[str, Any]],
    aspects: Optional[List[Dict[str, Any]]] = None,
) -> TherapeuticProfile:
    return ElementalTherapyEngine.calculate_therapeutic_profile(houses, planets, aspects)

