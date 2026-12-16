# app/engine/analyzers/house_linkage_parser.py
from __future__ import annotations

from typing import List, Optional, Dict, Any, Tuple
from collections import Counter
from pydantic import BaseModel, Field

SUBJECT_THEMES: Dict[int, str] = {
    1: "Тело, имидж, личная инициатива",
    2: "Деньги, ресурсы, энергия",
    3: "Коммуникации, обучение, поездки",
    4: "Дом, семья, базовая безопасность",
    5: "Творчество, игра, дети, азарт",
    6: "Рутина, работа, здоровье, инструменты",
    7: "Партнерство, клиенты, публичность",
    8: "Кризисы, чужие деньги, трансформации",
    9: "Масштабирование, мировоззрение, экспертность",
    10: "Карьера, статус, главная цель",
    11: "Сообщества, нетворк, будущее",
    12: "Подсознание, изоляция, тайны, выгорание"
}

CONTEXT_DOMAINS: Dict[int, str] = {
    1: "через собственное тело, личный бренд и одиночные пробивные действия.",
    2: "через накопление ресурсов, монетизацию и физический комфорт.",
    3: "через тексты, нетворк, постоянное обучение и братьев/сестер.",
    4: "через работу из дома, опору на семью, закрытые бункеры и недвижимость.",
    5: "через геймификацию, сценическое проявление, хобби и азарт.",
    6: "через подчинение алгоритмам, рутину, чек-листы и заботу о здоровье/питомцах.",
    7: "через других людей, консультации, контракты и делегирование партнеру.",
    8: "через стресс-тесты, управление чужими активами, психотерапию и преодоление табу.",
    9: "через выход на международный уровень, преподавание и идеологию.",
    10: "через жесткую иерархию, достижение статуса и управление структурами.",
    11: "через IT, сообщества единомышленников, венчур и отказ от правил.",
    12: "через теневую работу, уединение, анонимность и глубокие подсознательные процессы."
}

SIGN_RULERS_MODERN: Dict[str, str] = {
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

HOUSE_MAP: Dict[str, int] = {
    "first_house": 1, "second_house": 2, "third_house": 3, "fourth_house": 4,
    "fifth_house": 5, "sixth_house": 6, "seventh_house": 7, "eighth_house": 8,
    "ninth_house": 9, "tenth_house": 10, "eleventh_house": 11, "twelfth_house": 12
}


def normalize_house_num(val: Any) -> Optional[int]:
    if isinstance(val, int) and 1 <= val <= 12:
        return val
    if isinstance(val, str):
        v_clean = val.strip().lower()
        if v_clean in HOUSE_MAP:
            return HOUSE_MAP[v_clean]
        digits = "".join(ch for ch in v_clean if ch.isdigit())
        if digits:
            try:
                num = int(digits)
                if 1 <= num <= 12:
                    return num
            except ValueError:
                pass
    return None


def get_ruler_planet_for_sign(sign: str) -> str:
    if not sign:
        return "Mars"
    s = str(sign).lower().strip()
    if s in SIGN_RULERS_MODERN:
        return SIGN_RULERS_MODERN[s]
    return SIGN_RULERS_MODERN.get(s[:3], "Mars")


def build_narrative(subject: int, context: int, is_mutual_reception: bool = False) -> str:
    subj_theme = SUBJECT_THEMES.get(subject, f"Сфера {subject} дома")
    ctx_domain = CONTEXT_DOMAINS.get(context, f"через сферу {context} дома.")
    base = f"Сфера [{subj_theme}] реализуется {ctx_domain}"
    
    if subject == context:
        return f"{base} (ВНИМАНИЕ: Планета в своем доме. Эта сфера абсолютно автономна и работает по своим правилам, не опираясь на другие)."
        
    if is_mutual_reception:
        return f"{base} (ВНИМАНИЕ: Взаимная рецепция / Замкнутая петля с {context} Домом. 'Вечный двигатель': эти две сферы намертво спаяны, одна не может работать без другой)."
        
    return base


SIGN_RULERS_TRADITIONAL: Dict[str, str] = {
    "sco": "Mars", "scorpio": "Mars",
    "aqu": "Saturn", "aquarius": "Saturn",
    "pis": "Jupiter", "pisces": "Jupiter",
}


def get_co_ruler_planet_for_sign(sign: str) -> Optional[str]:
    if not sign:
        return None
    s = str(sign).lower().strip()
    return SIGN_RULERS_TRADITIONAL.get(s) or SIGN_RULERS_TRADITIONAL.get(s[:3])


class HouseLink(BaseModel):
    subject_house: int = Field(..., description="Какой сферой управляем (1..12)")
    context_house: int = Field(..., description="Где она физически реализуется (1..12)")
    ruler_planet: str = Field(..., description="Планета-управитель куспида subject_house")
    co_ruler_planet: Optional[str] = Field(None, description="Соуправитель куспида (традиционный)")
    is_mutual_reception: bool = Field(False, description="True, если Управитель A в B, а Управитель B в A")
    narrative_prompt: str = Field(..., description="Сгенерированная инструкция для LLM")
    cusp_sign: Optional[str] = Field(None, description="Знак на куспиде subject_house")
    ruler_sign: Optional[str] = Field(None, description="Знак, в котором стоит планета-управитель")


class LinkageGraph(BaseModel):
    links: List[HouseLink] = Field(default_factory=list, description="Список связей для всех 12 домов")
    core_focus_house: Optional[int] = Field(None, description="Дом, в котором скопилось больше всего управителей (Стеллаж фокуса)")
    core_focus_theme: Optional[str] = Field(None, description="Тематика дома-ядра фокуса")
    core_focus_incoming_count: int = Field(0, description="Количество управителей, ссылающихся на дом-ядро")
    mutual_reception_pairs: List[List[int]] = Field(default_factory=list, description="Список пар домов во взаимной рецепции")
    llm_summary: Optional[str] = Field(None, description="Сводное текстовое резюме диспозиций для системного промпта")


class HouseLinkageParser:
    @classmethod
    def parse(
        cls, 
        houses: List[Dict[str, Any]], 
        planets: List[Dict[str, Any]]
    ) -> LinkageGraph:
        planets_by_name: Dict[str, Dict[str, Any]] = {}
        for p in planets:
            p_name = p.get("name")
            if p_name:
                planets_by_name[str(p_name).lower()] = p

        houses_by_num: Dict[int, Dict[str, Any]] = {}
        for i, h in enumerate(houses):
            h_num = normalize_house_num(h.get("house")) or (i + 1)
            if 1 <= h_num <= 12 and h_num not in houses_by_num:
                houses_by_num[h_num] = h

        raw_links: Dict[int, Dict[str, Any]] = {}

        for subject_house in range(1, 13):
            h_obj = houses_by_num.get(subject_house) or {}
            cusp_sign = str(h_obj.get("sign") or "").strip()
            ruler_planet = get_ruler_planet_for_sign(cusp_sign)

            ruler_obj = planets_by_name.get(ruler_planet.lower())
            if not ruler_obj and ruler_planet == "Moon":
                ruler_obj = planets_by_name.get("moon")
            elif not ruler_obj and ruler_planet == "Sun":
                ruler_obj = planets_by_name.get("sun")

            if ruler_obj:
                context_house = normalize_house_num(ruler_obj.get("house")) or subject_house
                ruler_sign = ruler_obj.get("sign")
            else:
                context_house = subject_house
                ruler_sign = None

            raw_links[subject_house] = {
                "subject_house": subject_house,
                "context_house": context_house,
                "ruler_planet": ruler_planet,
                "co_ruler_planet": get_co_ruler_planet_for_sign(cusp_sign),
                "cusp_sign": cusp_sign,
                "ruler_sign": ruler_sign
            }

        mutual_pairs: set[Tuple[int, int]] = set()
        mutual_reception_flags: Dict[int, bool] = {}

        for a in range(1, 13):
            b = raw_links[a]["context_house"]
            if b != a and 1 <= b <= 12:
                b_context = raw_links[b]["context_house"]
                if b_context == a:
                    mutual_reception_flags[a] = True
                    mutual_reception_flags[b] = True
                    pair = (min(a, b), max(a, b))
                    mutual_pairs.add(pair)
                else:
                    mutual_reception_flags.setdefault(a, False)
            else:
                mutual_reception_flags.setdefault(a, False)

        links: List[HouseLink] = []
        for h_num in range(1, 13):
            item = raw_links[h_num]
            is_mr = mutual_reception_flags.get(h_num, False)
            narrative = build_narrative(
                subject=item["subject_house"],
                context=item["context_house"],
                is_mutual_reception=is_mr
            )
            links.append(HouseLink(
                subject_house=item["subject_house"],
                context_house=item["context_house"],
                ruler_planet=item["ruler_planet"],
                co_ruler_planet=item.get("co_ruler_planet"),
                is_mutual_reception=is_mr,
                narrative_prompt=narrative,
                cusp_sign=item["cusp_sign"],
                ruler_sign=item["ruler_sign"]
            ))

        incoming_counter = Counter(link.context_house for link in links)
        core_focus_house: Optional[int] = None
        core_focus_incoming_count: int = 0

        if incoming_counter:
            most_common = incoming_counter.most_common()
            if most_common:
                core_focus_house, core_focus_incoming_count = most_common[0]

        core_focus_theme = SUBJECT_THEMES.get(core_focus_house) if core_focus_house else None
        mutual_reception_pairs_list = [list(p) for p in sorted(mutual_pairs)]

        summary_lines = []
        if core_focus_house and core_focus_incoming_count >= 2:
            summary_lines.append(
                f"ЯДРО ФОКУСА ЖИЗНИ: {core_focus_house} Дом [{core_focus_theme}] "
                f"(в него стягивается {core_focus_incoming_count} из 12 управителей сфер карты)."
            )
        if mutual_reception_pairs_list:
            mr_strs = [f"{p[0]}⮂{p[1]} Дома" for p in mutual_reception_pairs_list]
            summary_lines.append(
                f"ЗАМКНУТЫЕ ПЕТЛИ (Взаимная рецепция): {', '.join(mr_strs)} "
                f"('вечный двигатель' в психике: сферы намертво спаяны)."
            )

        llm_summary = "\n".join(summary_lines) if summary_lines else None

        return LinkageGraph(
            links=links,
            core_focus_house=core_focus_house,
            core_focus_theme=core_focus_theme,
            core_focus_incoming_count=core_focus_incoming_count,
            mutual_reception_pairs=mutual_reception_pairs_list,
            llm_summary=llm_summary
        )


def parse_house_linkages(
    houses: List[Dict[str, Any]], 
    planets: List[Dict[str, Any]]
) -> LinkageGraph:
    return HouseLinkageParser.parse(houses=houses, planets=planets)

