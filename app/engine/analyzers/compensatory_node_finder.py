# app/engine/analyzers/compensatory_node_finder.py
"""
Compensatory Node Finder Service (Compensatory_Node_Finder)
===========================================================
Анализирует список аспектов натальной карты (вывод из kerykeion / SwissEph) и находит
замкнутые геометрические конфигурации из 3-х и 4-х планет, классифицируя их по RPG-категориям:

1. ⚡ Эпические Артефакты (Глобальные Громоотводы) [epic_artifacts]:
   - Большой Парус (Kite): 4 планеты. Большой Трин (база) + Оппозиция к одной из планет.
     Вершина (CEO карты) — планета на острие с двумя секстилями.
   - Мистический Прямоугольник (Mystic Rectangle): 4 планеты. 2 Оппозиции, 2 Трина, 2 Секстиля.
     Самовосстанавливающаяся система, навык «Абсолютный Баланс».
   - Косой Парус (Synthetic Triangle): 3 планеты. Оппозиция + Трин + Секстиль. Идеальный громоотвод.
   - Тау-Квадрат (T-Square): 3 планеты. Оппозиция + 2 Квадрата. Точка гиперкомпенсации.
   - Бисекстиль (Bisextile): 3 планеты. Трин + 2 Секстиля. Щит и фокус таланта.

2. 🔮 Скрытые Квесты (Кармические Триггеры) [hidden_quests]:
   - Йод / Перст Судьбы (Yod): 3 планеты. 1 Секстиль в базе (60°) и 2 Квиконса (150°) к вершине.
     Сюжетный экзистенциальный квест, невроз неясного генеза, непреодолимый зов призвания.

3. 💀 Режимы Экстремальной Сложности (Boss Fights) [boss_fights]:
   Конфигурации без встроенных громоотводов (требуют ручной проработки через Симулятор или Синастрию):
   - Большой Крест (Grand Cross): 4 планеты. 4 Квадрата, 2 Оппозиции.
     Класс «Мученик / Кризис-менеджер», требует мощного внешнего вызова.
   - Большой Трин (Grand Trine): 3 планеты. 3 Трина (120°).
     «Ловушка зоны комфорта», требует инструментов искусственного стресса и дедлайнов.
"""

from __future__ import annotations

import itertools
import logging
from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple, Union
from pydantic import BaseModel, ConfigDict, Field, model_validator

logger = logging.getLogger("CompensatoryNodeFinder")

# Константы категорий
CATEGORY_EPIC_ARTIFACTS = "epic_artifacts"
CATEGORY_HIDDEN_QUESTS = "hidden_quests"
CATEGORY_BOSS_FIGHTS = "boss_fights"

CATEGORY_TITLES = {
    CATEGORY_EPIC_ARTIFACTS: "Эпические Артефакты (Глобальные Громоотводы)",
    CATEGORY_HIDDEN_QUESTS: "Скрытые Квесты (Кармические Триггеры)",
    CATEGORY_BOSS_FIGHTS: "Режимы Экстремальной Сложности (Boss Fights)",
}


def get_planet_ascension_tier(planet_name: str) -> int:
    """Определяет ярус Пирамиды Восхождения (1..5) для планеты/точки."""
    if not planet_name:
        return 3
    p = str(planet_name).lower().replace(" ", "").replace("_", "").replace("-", "")
    if any(k in p for k in ["moon", "луна", "lilith", "лилит", "southnode", "южныйузел", "кету", "ascendant", "асцендент", "asc"]):
        return 1
    if any(k in p for k in ["mars", "марс", "saturn", "сатурн", "ceres", "церера", "imumcoeli", "ic", "fortune", "фортуна"]):
        return 2
    if any(k in p for k in ["venus", "венера", "mercury", "меркурий", "chiron", "хирон", "juno", "юнона", "descendant", "десцендент", "dsc"]):
        return 3
    if any(k in p for k in ["sun", "солнце", "jupiter", "юпитер", "pluto", "плутон", "vesta", "веста", "pallas", "паллада", "midheaven", "mc"]):
        return 4
    if any(k in p for k in ["uranus", "уран", "neptune", "нептун", "northnode", "северныйузел", "раху", "vertex", "вертекс", "vx"]):
        return 5
    return 3


PERSONAL_VULNERABILITY_RANK: Dict[str, int] = {
    "moon": 1,
    "venus": 2,
    "mercury": 3,
    "sun": 4,
    "mars": 5,
}


def get_tension_afflicted_planet(p1: str, p2: str) -> Tuple[str, int]:
    """
    Определяет пораженную планету в аспекте напряжения (оппозиция / квадрат)
    и присваивает ярус Пирамиды Восхождения по этой планете (БЕЗ учета громоотвода!).
    Например: Марс бьет оппозицией Луну -> 1 ярус по Луне (громоотвод в Юпитере не учитывается).
    """
    norm1 = str(p1 or "").lower().replace(" ", "").replace("_", "").replace("-", "")
    norm2 = str(p2 or "").lower().replace(" ", "").replace("_", "").replace("-", "")

    is_p1_personal = any(k in norm1 for k in ["sun", "moon", "mercury", "venus", "mars", "солнце", "луна", "меркурий", "венера", "марс"])
    is_p2_personal = any(k in norm2 for k in ["sun", "moon", "mercury", "venus", "mars", "солнце", "луна", "меркурий", "венера", "марс"])

    if is_p1_personal and not is_p2_personal:
        return p1, get_planet_ascension_tier(p1)
    if not is_p1_personal and is_p2_personal:
        return p2, get_planet_ascension_tier(p2)

    if is_p1_personal and is_p2_personal:
        def get_rank(norm: str) -> int:
            for k, r in PERSONAL_VULNERABILITY_RANK.items():
                if k in norm:
                    return r
            return 99

        r1 = get_rank(norm1)
        r2 = get_rank(norm2)
        if r1 <= r2:
            return p1, get_planet_ascension_tier(p1)
        else:
            return p2, get_planet_ascension_tier(p2)

    t1 = get_planet_ascension_tier(p1)
    t2 = get_planet_ascension_tier(p2)
    if t1 <= t2:
        return p1, t1
    else:
        return p2, t2

DEFAULT_BLACKLIST: Set[str] = {
    "Ascendant", "Descendant", "Medium_Coeli", "Imum_Coeli",
    "Vertex", "Fortune", "Medium Coeli", "Imum Coeli",
    "MC", "IC", "ASC", "DSC", "Vx",
    "Pars_Fortunae", "Pars Fortunae", "Part_of_Fortune",
    "Part of Fortune", "Wheel_of_Fortune", "Wheel of Fortune",
    "East_Point", "Equatorial_Ascendant", "Co_Ascendant", "Polar_Ascendant",
}


def normalize_point_name(name: str) -> str:
    if not name:
        return ""
    return str(name).strip().lower().replace(" ", "_").replace("-", "_")


DEFAULT_BLACKLIST_NORMALIZED: Set[str] = {
    normalize_point_name(p) for p in DEFAULT_BLACKLIST
}


# ============================================================================
# PYDANTIC MODELS
# ============================================================================

class AspectDetail(BaseModel):
    p1: str
    p2: str
    type: str
    orb: Optional[float] = None
    model_config = ConfigDict(extra="ignore")


class CompensatoryPattern(BaseModel):
    pattern_name: str
    title: str = ""
    category: str = CATEGORY_EPIC_ARTIFACTS
    category_title_ru: str = CATEGORY_TITLES[CATEGORY_EPIC_ARTIFACTS]
    rpg_class: str = ""
    mechanics: str = ""
    nodes: List[str]
    lightning_rod_planet: Optional[str] = None
    apex_planet: Optional[str] = None
    conflict_base: AspectDetail
    resolution_aspects: List[AspectDetail] = Field(default_factory=list)
    psychological_advice: str = ""
    tension_planet: str = ""
    tension_tier: int = 3
    primary_tier: int = 3
    tiers: List[int] = Field(default_factory=list)
    has_higher_vibrations: bool = False
    transpersonal_planet: str = ""
    is_core_planetary: bool = False
    model_config = ConfigDict(extra="ignore")

    @model_validator(mode="after")
    def compute_ascension_tiers(self) -> CompensatoryPattern:
        core_10 = {"Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"}
        self.is_core_planetary = bool(self.nodes) and all(n in core_10 for n in self.nodes)
        p_name = self.pattern_name.lower()
        if p_name == "yod":
            aff_planet = self.apex_planet or self.lightning_rod_planet or (self.nodes[0] if self.nodes else "")
            aff_tier = get_planet_ascension_tier(aff_planet)
        elif self.conflict_base and self.conflict_base.p1 and self.conflict_base.p2 and self.conflict_base.type != "none":
            aff_planet, aff_tier = get_tension_afflicted_planet(self.conflict_base.p1, self.conflict_base.p2)
        elif self.nodes:
            personal_nodes = [n for n in self.nodes if any(k in n.lower() for k in ["moon", "venus", "mercury", "sun", "mars"])]
            aff_planet = personal_nodes[0] if personal_nodes else self.nodes[0]
            aff_tier = get_planet_ascension_tier(aff_planet)
        else:
            aff_planet = ""
            aff_tier = 3

        self.tension_planet = aff_planet
        self.tension_tier = aff_tier
        self.primary_tier = aff_tier
        self.tiers = [aff_tier]

        # Портал в 5 Ярус (Высокие вибрации: Уран, Нептун, Северный Узел, Вертекс)
        tier5_nodes = [n for n in self.nodes if get_planet_ascension_tier(n) == 5]
        if tier5_nodes:
            self.has_higher_vibrations = True
            self.transpersonal_planet = tier5_nodes[0]
            if 5 not in self.tiers:
                self.tiers.append(5)
        elif aff_tier == 5:
            self.has_higher_vibrations = True
            self.transpersonal_planet = aff_planet

        return self


class CompensatoryPatternsResponse(BaseModel):
    compensatory_patterns: List[CompensatoryPattern] = Field(default_factory=list)
    by_category: Dict[str, List[CompensatoryPattern]] = Field(default_factory=dict)
    summary: Dict[str, int] = Field(default_factory=dict)
    model_config = ConfigDict(extra="ignore")

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump(exclude_none=True)

    def dict(self, *args, **kwargs) -> Dict[str, Any]:
        return self.model_dump(*args, **kwargs)


# ============================================================================
# SERVICE IMPLEMENTATION
# ============================================================================

class CompensatoryNodeFinder:
    def __init__(
        self,
        blacklist: Optional[Set[str]] = None,
        include_orbs: bool = True,
    ) -> None:
        self.include_orbs = include_orbs
        if blacklist is None:
            self.blacklist_normalized = set(DEFAULT_BLACKLIST_NORMALIZED)
        else:
            self.blacklist_normalized = {normalize_point_name(x) for x in blacklist}

    def is_blacklisted(self, planet_name: str) -> bool:
        if not planet_name:
            return True
        return normalize_point_name(planet_name) in self.blacklist_normalized

    def find_patterns(
        self, aspects: Optional[List[Dict[str, Any]]]
    ) -> CompensatoryPatternsResponse:
        if not aspects:
            return CompensatoryPatternsResponse(
                compensatory_patterns=[],
                by_category={
                    CATEGORY_EPIC_ARTIFACTS: [],
                    CATEGORY_HIDDEN_QUESTS: [],
                    CATEGORY_BOSS_FIGHTS: [],
                },
                summary={
                    "total": 0,
                    CATEGORY_EPIC_ARTIFACTS: 0,
                    CATEGORY_HIDDEN_QUESTS: 0,
                    CATEGORY_BOSS_FIGHTS: 0,
                }
            )

        aspect_map: Dict[Tuple[str, str], Dict[str, Dict[str, Any]]] = {}
        active_planets_map: Dict[str, str] = {}

        for a in aspects:
            if not isinstance(a, dict):
                continue

            p1_raw = a.get("p1") or a.get("planet1") or a.get("point1")
            p2_raw = a.get("p2") or a.get("planet2") or a.get("point2")
            type_raw = a.get("type") or a.get("aspect") or a.get("aspect_type")

            if not p1_raw or not p2_raw or not type_raw:
                continue

            p1 = str(p1_raw).strip()
            p2 = str(p2_raw).strip()

            if self.is_blacklisted(p1) or self.is_blacklisted(p2) or p1 == p2:
                continue

            asp_type = str(type_raw).strip().lower()
            if asp_type == "inconjunct":
                asp_type = "quincunx"

            orb_val = a.get("orb") if "orb" in a else a.get("orbit")
            orb: Optional[float] = None
            if self.include_orbs and orb_val is not None:
                try:
                    orb = round(float(orb_val), 4)
                except (ValueError, TypeError):
                    orb = None

            pair_key = tuple(sorted([p1, p2]))
            if pair_key not in aspect_map:
                aspect_map[pair_key] = {}

            aspect_map[pair_key][asp_type] = {
                "p1": p1,
                "p2": p2,
                "type": asp_type,
                "orb": orb,
            }
            active_planets_map[p1] = p1
            active_planets_map[p2] = p2

        active_planets = sorted(active_planets_map.keys())
        if len(active_planets) < 3:
            return CompensatoryPatternsResponse(
                compensatory_patterns=[],
                by_category={},
                summary={"total": 0}
            )

        def get_aspect_data(pa: str, pb: str, expected_type: str) -> Optional[Dict[str, Any]]:
            k = tuple(sorted([pa, pb]))
            pair_dict = aspect_map.get(k, {})
            if expected_type in pair_dict:
                return pair_dict[expected_type]
            if expected_type == "quincunx" and "inconjunct" in pair_dict:
                return pair_dict["inconjunct"]
            return None

        found_patterns: List[CompensatoryPattern] = []
        seen_patterns: Set[Tuple[str, FrozenSet[str]]] = set()

        # ====================================================================
        # 1. ПОИСК ФИГУР ИЗ 4 ПЛАНЕТ (Большой Парус, Мистический Прямоугольник, Большой Крест)
        # ====================================================================
        for combo in itertools.combinations(active_planets, 4):
            p1, p2, p3, p4 = combo
            quad_set = frozenset([p1, p2, p3, p4])

            pairs = [
                (p1, p2), (p1, p3), (p1, p4),
                (p2, p3), (p2, p4), (p3, p4)
            ]

            # --- А. БОЛЬШОЙ ПАРУС (Kite) ---
            for d in combo:
                others = [p for p in combo if p != d]
                d_aspects = {other: get_aspect_data(d, other, "opposition") or get_aspect_data(d, other, "sextile") for other in others}
                opp_target = next((other for other, asp in d_aspects.items() if asp and asp["type"] == "opposition"), None)
                sextiles = [other for other, asp in d_aspects.items() if asp and asp["type"] == "sextile"]

                if opp_target and len(sextiles) == 2:
                    w1, w2 = sextiles
                    t1 = get_aspect_data(opp_target, w1, "trine")
                    t2 = get_aspect_data(opp_target, w2, "trine")
                    t3 = get_aspect_data(w1, w2, "trine")

                    if t1 and t2 and t3:
                        dedup_key = ("kite", quad_set)
                        if dedup_key not in seen_patterns:
                            seen_patterns.add(dedup_key)
                            opp_asp = get_aspect_data(opp_target, d, "opposition")
                            found_patterns.append(
                                CompensatoryPattern(
                                    pattern_name="kite",
                                    title="Большой Парус (Kite)",
                                    category=CATEGORY_EPIC_ARTIFACTS,
                                    category_title_ru=CATEGORY_TITLES[CATEGORY_EPIC_ARTIFACTS],
                                    rpg_class="«CEO» всей натальной карты",
                                    mechanics=(
                                        "Это Косой Парус, прикрученный к ядерному реактору. "
                                        "У человека есть огромный талант и комфорт (Большой Трин), но Оппозиция создает 'шило', "
                                        "которое заставляет его действовать. Планета на острие Паруса — это абсолютный фокус жизни, «CEO» всей натальной карты."
                                    ),
                                    nodes=sorted(list(combo)),
                                    lightning_rod_planet=d,
                                    apex_planet=d,
                                    conflict_base=AspectDetail(
                                        p1=opp_target,
                                        p2=d,
                                        type="opposition",
                                        orb=opp_asp.get("orb") if opp_asp else None
                                    ),
                                    resolution_aspects=[
                                        AspectDetail(p1=w1, p2=d, type="sextile", orb=get_aspect_data(w1, d, "sextile").get("orb")),
                                        AspectDetail(p1=w2, p2=d, type="sextile", orb=get_aspect_data(w2, d, "sextile").get("orb")),
                                        AspectDetail(p1=opp_target, p2=w1, type="trine", orb=t1.get("orb")),
                                        AspectDetail(p1=opp_target, p2=w2, type="trine", orb=t2.get("orb")),
                                        AspectDetail(p1=w1, p2=w2, type="trine", orb=t3.get("orb")),
                                    ],
                                    psychological_advice=(
                                        f"Острие Паруса в планете {d} направляет колоссальную пассивную энергию Большого Трина "
                                        f"через оппозицию к {opp_target}. Проработка качеств {d} делает человека лидером своего дела."
                                    )
                                )
                            )

            # --- Б. МИСТИЧЕСКИЙ ПРЯМОУГОЛЬНИК (Mystic Rectangle) ---
            opps = [pair for pair in pairs if get_aspect_data(pair[0], pair[1], "opposition")]
            trines = [pair for pair in pairs if get_aspect_data(pair[0], pair[1], "trine")]
            sextiles = [pair for pair in pairs if get_aspect_data(pair[0], pair[1], "sextile")]

            if len(opps) == 2 and len(trines) == 2 and len(sextiles) == 2:
                deg_ok = True
                for p in combo:
                    p_opp = sum(1 for pair in opps if p in pair)
                    p_tri = sum(1 for pair in trines if p in pair)
                    p_sex = sum(1 for pair in sextiles if p in pair)
                    if p_opp != 1 or p_tri != 1 or p_sex != 1:
                        deg_ok = False
                        break

                if deg_ok:
                    dedup_key = ("mystic_rectangle", quad_set)
                    if dedup_key not in seen_patterns:
                        seen_patterns.add(dedup_key)
                        first_opp = opps[0]
                        opp_asp = get_aspect_data(first_opp[0], first_opp[1], "opposition")
                        found_patterns.append(
                            CompensatoryPattern(
                                pattern_name="mystic_rectangle",
                                title="Мистический Прямоугольник (Mystic Rectangle)",
                                category=CATEGORY_EPIC_ARTIFACTS,
                                category_title_ru=CATEGORY_TITLES[CATEGORY_EPIC_ARTIFACTS],
                                rpg_class="Навык «Абсолютный Баланс»",
                                mechanics=(
                                    "Самовосстанавливающаяся система. Человека разрывает двумя конфликтами (оппозициями) одновременно, "
                                    "но они гармонично компенсируют друг друга. Игрок с такой конфигурацией может выдерживать стресс, "
                                    "который сломал бы десятерых. Это встроенный навык «Абсолютный Баланс»."
                                ),
                                nodes=sorted(list(combo)),
                                lightning_rod_planet="Вся система (Самокомпенсация)",
                                apex_planet=None,
                                conflict_base=AspectDetail(
                                    p1=first_opp[0],
                                    p2=first_opp[1],
                                    type="opposition",
                                    orb=opp_asp.get("orb") if opp_asp else None
                                ),
                                resolution_aspects=[
                                    AspectDetail(p1=opps[1][0], p2=opps[1][1], type="opposition", orb=get_aspect_data(opps[1][0], opps[1][1], "opposition").get("orb")),
                                    AspectDetail(p1=trines[0][0], p2=trines[0][1], type="trine", orb=get_aspect_data(trines[0][0], trines[0][1], "trine").get("orb")),
                                    AspectDetail(p1=trines[1][0], p2=trines[1][1], type="trine", orb=get_aspect_data(trines[1][0], trines[1][1], "trine").get("orb")),
                                    AspectDetail(p1=sextiles[0][0], p2=sextiles[0][1], type="sextile", orb=get_aspect_data(sextiles[0][0], sextiles[0][1], "sextile").get("orb")),
                                    AspectDetail(p1=sextiles[1][0], p2=sextiles[1][1], type="sextile", orb=get_aspect_data(sextiles[1][0], sextiles[1][1], "sextile").get("orb")),
                                ],
                                psychological_advice=(
                                    "Давление между оппозициями перенаправляется по секстилям и тринам. "
                                    "Система обладает колоссальным запасом психологической прочности."
                                )
                            )
                        )

            # --- В. БОЛЬШОЙ КРЕСТ (Grand Cross) ---
            squares = [pair for pair in pairs if get_aspect_data(pair[0], pair[1], "square")]
            if len(opps) == 2 and len(squares) == 4:
                deg_ok = True
                for p in combo:
                    p_opp = sum(1 for pair in opps if p in pair)
                    p_sq = sum(1 for pair in squares if p in pair)
                    if p_opp != 1 or p_sq != 2:
                        deg_ok = False
                        break

                if deg_ok:
                    dedup_key = ("grand_cross", quad_set)
                    if dedup_key not in seen_patterns:
                        seen_patterns.add(dedup_key)
                        first_opp = opps[0]
                        opp_asp = get_aspect_data(first_opp[0], first_opp[1], "opposition")
                        found_patterns.append(
                            CompensatoryPattern(
                                pattern_name="grand_cross",
                                title="Большой Крест (Grand Cross)",
                                category=CATEGORY_BOSS_FIGHTS,
                                category_title_ru=CATEGORY_TITLES[CATEGORY_BOSS_FIGHTS],
                                rpg_class="Класс «Мученик / Кризис-менеджер»",
                                mechanics=(
                                    "Самая жесткая фигура в астрологии. У человека нет ни одной точки сброса напряжения, все углы бьют друг друга током. "
                                    "В игре это класс «Мученик / Кризис-менеджер». Для таких карт Симулятор будет предлагать самые хардкорные SaaS-инструменты, "
                                    "потому что если такой человек не будет генерировать кризисы на работе (спасать компании, рисковать), этот Крест разорвет его здоровье и психику."
                                ),
                                nodes=sorted(list(combo)),
                                lightning_rod_planet=None,
                                apex_planet=None,
                                conflict_base=AspectDetail(
                                    p1=first_opp[0],
                                    p2=first_opp[1],
                                    type="opposition",
                                    orb=opp_asp.get("orb") if opp_asp else None
                                ),
                                resolution_aspects=[
                                    AspectDetail(p1=opps[1][0], p2=opps[1][1], type="opposition", orb=get_aspect_data(opps[1][0], opps[1][1], "opposition").get("orb")),
                                    *[
                                        AspectDetail(p1=sq[0], p2=sq[1], type="square", orb=get_aspect_data(sq[0], sq[1], "square").get("orb"))
                                        for sq in squares
                                    ]
                                ],
                                psychological_advice=(
                                    "Встроенных громоотводов нет. Требуется сознательное задействование Симулятора или партнера (через синастрические трины/секстили), "
                                    "а также реализация в высокострессовой среде, масштабном бизнесе или кризис-менеджменте."
                                )
                            )
                        )

        # ====================================================================
        # 2. ПОИСК ФИГУР ИЗ 3 ПЛАНЕТ
        # ====================================================================
        for combo in itertools.combinations(active_planets, 3):
            p_a, p_b, p_c = combo
            triplet_set = frozenset([p_a, p_b, p_c])

            # БОЛЬШОЙ ТРИН (Grand Trine)
            t_ab = get_aspect_data(p_a, p_b, "trine")
            t_bc = get_aspect_data(p_b, p_c, "trine")
            t_ca = get_aspect_data(p_c, p_a, "trine")
            if t_ab and t_bc and t_ca:
                dedup_key = ("grand_trine", triplet_set)
                if dedup_key not in seen_patterns:
                    seen_patterns.add(dedup_key)
                    found_patterns.append(
                        CompensatoryPattern(
                            pattern_name="grand_trine",
                            title="Большой Трин (Grand Trine)",
                            category=CATEGORY_BOSS_FIGHTS,
                            category_title_ru=CATEGORY_TITLES[CATEGORY_BOSS_FIGHTS],
                            rpg_class="Ловушка зоны комфорта",
                            mechanics=(
                                "Ловушка зоны комфорта. Человеку так хорошо и спокойно, что он может пролежать на диване всю жизнь. "
                                "В игре для этой фигуры не нужны инструменты успокоения, здесь нужны инструменты искусственного стресса "
                                "(жесткие дедлайны, челленджи, публичные обещания), чтобы заставить этот двигатель завестись."
                            ),
                            nodes=sorted([p_a, p_b, p_c]),
                            lightning_rod_planet=None,
                            apex_planet=None,
                            conflict_base=AspectDetail(p1=p_a, p2=p_b, type="trine", orb=t_ab.get("orb")),
                            resolution_aspects=[
                                AspectDetail(p1=p_b, p2=p_c, type="trine", orb=t_bc.get("orb")),
                                AspectDetail(p1=p_c, p2=p_a, type="trine", orb=t_ca.get("orb")),
                            ],
                            psychological_advice=(
                                "Встроенного шила/громоотвода нет. Требуются искусственные дедлайны, социальные обязательства "
                                "и челленджи, иначе колоссальный потенциал останется нереализованным."
                            )
                        )
                    )

            candidates = [
                (p_a, p_b, p_c),
                (p_a, p_c, p_b),
                (p_b, p_c, p_a),
            ]

            for base_1, base_2, rod in candidates:
                opp_aspect = get_aspect_data(base_1, base_2, "opposition")
                trine_aspect = get_aspect_data(base_1, base_2, "trine")
                sextile_base = get_aspect_data(base_1, base_2, "sextile")

                # --- 1. КОСОЙ ПАРУС (Synthetic Triangle) ---
                if opp_aspect:
                    asp_1_trine = get_aspect_data(base_1, rod, "trine")
                    asp_2_sextile = get_aspect_data(base_2, rod, "sextile")
                    asp_1_sextile = get_aspect_data(base_1, rod, "sextile")
                    asp_2_trine = get_aspect_data(base_2, rod, "trine")

                    is_synth = False
                    res_1 = None
                    res_2 = None

                    if asp_1_sextile and asp_2_trine:
                        is_synth = True
                        res_1 = asp_1_sextile
                        res_2 = asp_2_trine
                    elif asp_1_trine and asp_2_sextile:
                        is_synth = True
                        res_1 = asp_2_sextile
                        res_2 = asp_1_trine

                    if is_synth:
                        dedup_key = ("synthetic_triangle", triplet_set)
                        if dedup_key not in seen_patterns:
                            seen_patterns.add(dedup_key)
                            p_sextile = res_1["p1"] if res_1["p2"] == rod else res_1["p2"]
                            p_trine = res_2["p1"] if res_2["p2"] == rod else res_2["p2"]

                            found_patterns.append(
                                CompensatoryPattern(
                                    pattern_name="synthetic_triangle",
                                    title="Косой Парус (Synthetic Triangle)",
                                    category=CATEGORY_EPIC_ARTIFACTS,
                                    category_title_ru=CATEGORY_TITLES[CATEGORY_EPIC_ARTIFACTS],
                                    rpg_class="Идеальный Громоотвод",
                                    mechanics=(
                                        "Идеальный встроенный громоотвод. Напряжение оппозиции безопасно сливается через планету на вершине, "
                                        "которая одновременно поддерживает одну сторону конфликта трином, а другую — секстилем."
                                    ),
                                    nodes=[p_sextile, p_trine, rod],
                                    lightning_rod_planet=rod,
                                    apex_planet=rod,
                                    conflict_base=AspectDetail(
                                        p1=p_sextile,
                                        p2=p_trine,
                                        type="opposition",
                                        orb=opp_aspect.get("orb"),
                                    ),
                                    resolution_aspects=[
                                        AspectDetail(p1=p_sextile, p2=rod, type="sextile", orb=res_1.get("orb")),
                                        AspectDetail(p1=p_trine, p2=rod, type="trine", orb=res_2.get("orb")),
                                    ],
                                    psychological_advice=(
                                        f"Напряжение оппозиции {p_sextile}-{p_trine} сбрасывается через деятельность планеты {rod}."
                                    )
                                )
                            )

                # --- 2. ТАУ-КВАДРАТ (T-Square) ---
                if opp_aspect:
                    sq_1 = get_aspect_data(base_1, rod, "square")
                    sq_2 = get_aspect_data(base_2, rod, "square")

                    if sq_1 and sq_2:
                        dedup_key = ("t_square", triplet_set)
                        if dedup_key not in seen_patterns:
                            seen_patterns.add(dedup_key)
                            b1_clean, b2_clean = sorted([base_1, base_2])
                            found_patterns.append(
                                CompensatoryPattern(
                                    pattern_name="t_square",
                                    title="Тау-Квадрат (T-Square)",
                                    category=CATEGORY_EPIC_ARTIFACTS,
                                    category_title_ru=CATEGORY_TITLES[CATEGORY_EPIC_ARTIFACTS],
                                    rpg_class="Точка Гиперкомпенсации",
                                    mechanics=(
                                        "Двойное напряжение оппозиции бьет в одну вершину квадратами. Это колоссальный генератор энергии: "
                                        "планета на вершине становится точкой бешеной гиперкомпенсации и профессиональных достижений."
                                    ),
                                    nodes=[b1_clean, b2_clean, rod],
                                    lightning_rod_planet=rod,
                                    apex_planet=rod,
                                    conflict_base=AspectDetail(
                                        p1=b1_clean,
                                        p2=b2_clean,
                                        type="opposition",
                                        orb=opp_aspect.get("orb"),
                                    ),
                                    resolution_aspects=[
                                        AspectDetail(p1=b1_clean, p2=rod, type="square", orb=sq_1.get("orb")),
                                        AspectDetail(p1=b2_clean, p2=rod, type="square", orb=sq_2.get("orb")),
                                    ],
                                    psychological_advice=(
                                        f"Вершина Тау-Квадрата в планете {rod} аккумулирует колоссальный заряд энергии. "
                                        f"Осознанная реализация по дому и знаку {rod} переплавляет внутренний стресс в победы."
                                    )
                                )
                            )

                # --- 3. БИСЕКСТИЛЬ (Bisextile) ---
                if trine_aspect:
                    sex_1 = get_aspect_data(base_1, rod, "sextile")
                    sex_2 = get_aspect_data(base_2, rod, "sextile")

                    if sex_1 and sex_2:
                        dedup_key = ("bisextile", triplet_set)
                        if dedup_key not in seen_patterns:
                            seen_patterns.add(dedup_key)
                            b1_clean, b2_clean = sorted([base_1, base_2])
                            found_patterns.append(
                                CompensatoryPattern(
                                    pattern_name="bisextile",
                                    title="Бисекстиль (Bisextile)",
                                    category=CATEGORY_EPIC_ARTIFACTS,
                                    category_title_ru=CATEGORY_TITLES[CATEGORY_EPIC_ARTIFACTS],
                                    rpg_class="Щит и Фокус Таланта",
                                    mechanics=(
                                        "Гармоничный щит и фокус таланта: базовый трин питает вершину двумя секстилями, "
                                        "превращая планету на вершине в фокус раскрытия природного дара и защиты."
                                    ),
                                    nodes=[b1_clean, b2_clean, rod],
                                    lightning_rod_planet=rod,
                                    apex_planet=rod,
                                    conflict_base=AspectDetail(
                                        p1=b1_clean,
                                        p2=b2_clean,
                                        type="trine",
                                        orb=trine_aspect.get("orb"),
                                    ),
                                    resolution_aspects=[
                                        AspectDetail(p1=b1_clean, p2=rod, type="sextile", orb=sex_1.get("orb")),
                                        AspectDetail(p1=b2_clean, p2=rod, type="sextile", orb=sex_2.get("orb")),
                                    ],
                                    psychological_advice=(
                                        f"Планета {rod} является фокусом активации природных способностей базового трина."
                                    )
                                )
                            )

                # --- 4. ЙОД / ПЕРСТ СУДЬБЫ (Yod) ---
                if sextile_base:
                    qc_1 = get_aspect_data(base_1, rod, "quincunx")
                    qc_2 = get_aspect_data(base_2, rod, "quincunx")

                    if qc_1 and qc_2:
                        dedup_key = ("yod", triplet_set)
                        if dedup_key not in seen_patterns:
                            seen_patterns.add(dedup_key)
                            b1_clean, b2_clean = sorted([base_1, base_2])
                            found_patterns.append(
                                CompensatoryPattern(
                                    pattern_name="yod",
                                    title="Йод / Перст Судьбы (Yod)",
                                    category=CATEGORY_HIDDEN_QUESTS,
                                    category_title_ru=CATEGORY_TITLES[CATEGORY_HIDDEN_QUESTS],
                                    rpg_class="Сюжетный Экзистенциальный Квест",
                                    mechanics=(
                                        "В психологии это невроз неясного генеза. Планета на острие Йода (Вершина) ощущается как зуд, "
                                        "странное призвание или навязчивая идея, от которой нельзя отмахнуться. Инструменты логики тут не работают. "
                                        "Это всегда сюжетный, экзистенциальный квест, который нужно просто прожить."
                                    ),
                                    nodes=[b1_clean, b2_clean, rod],
                                    lightning_rod_planet=rod,
                                    apex_planet=rod,
                                    conflict_base=AspectDetail(
                                        p1=b1_clean,
                                        p2=b2_clean,
                                        type="sextile",
                                        orb=sextile_base.get("orb"),
                                    ),
                                    resolution_aspects=[
                                        AspectDetail(p1=b1_clean, p2=rod, type="quincunx", orb=qc_1.get("orb")),
                                        AspectDetail(p1=b2_clean, p2=rod, type="quincunx", orb=qc_2.get("orb")),
                                    ],
                                    psychological_advice=(
                                        f"Планета на острие Йода ({rod}) указывает на экзистенциальную точку трансформации. "
                                        f"Постоянная внутренняя подстройка по функциям {rod} открывает редчайший талант при отказе от шаблонных ожиданий."
                                    )
                                )
                            )

        found_patterns.sort(key=lambda p: (bool(p.is_core_planetary), len(p.nodes)), reverse=True)

        by_cat: Dict[str, List[CompensatoryPattern]] = {
            CATEGORY_EPIC_ARTIFACTS: [],
            CATEGORY_HIDDEN_QUESTS: [],
            CATEGORY_BOSS_FIGHTS: [],
        }
        for pat in found_patterns:
            by_cat.setdefault(pat.category, []).append(pat)

        summary = {
            "total": len(found_patterns),
            CATEGORY_EPIC_ARTIFACTS: len(by_cat[CATEGORY_EPIC_ARTIFACTS]),
            CATEGORY_HIDDEN_QUESTS: len(by_cat[CATEGORY_HIDDEN_QUESTS]),
            CATEGORY_BOSS_FIGHTS: len(by_cat[CATEGORY_BOSS_FIGHTS]),
        }

        return CompensatoryPatternsResponse(
            compensatory_patterns=found_patterns,
            by_category=by_cat,
            summary=summary,
        )

    def find(
        self,
        aspects: Optional[List[Dict[str, Any]]],
        as_dict: bool = False,
    ) -> Union[CompensatoryPatternsResponse, Dict[str, Any]]:
        res = self.find_patterns(aspects)
        if as_dict:
            return res.to_dict()
        return res

    def find_patterns_dict(
        self, aspects: Optional[List[Dict[str, Any]]]
    ) -> Dict[str, Any]:
        return self.find_patterns(aspects).to_dict()

    @classmethod
    def execute(
        cls,
        aspects: Optional[List[Dict[str, Any]]],
        blacklist: Optional[Set[str]] = None,
        as_dict: bool = False,
    ) -> Union[CompensatoryPatternsResponse, Dict[str, Any]]:
        finder = cls(blacklist=blacklist)
        return finder.find(aspects, as_dict=as_dict)


def find_compensatory_patterns(
    aspects: Optional[List[Dict[str, Any]]],
    blacklist: Optional[Set[str]] = None,
    as_dict: bool = True,
) -> Union[Dict[str, Any], CompensatoryPatternsResponse]:
    return CompensatoryNodeFinder.execute(aspects, blacklist=blacklist, as_dict=as_dict)
