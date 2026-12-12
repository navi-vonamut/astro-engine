# app/engine/analyzers/psychosomatic_loop_detector.py
"""
Детектор психосоматических петель (PsychosomaticLoopDetector).
=============================================================
Выявляет критические взаимосвязи между 12 Домом (подсознание, страхи, скрытые травмы, изоляция)
и 6 Домом (физическое здоровье, тело, болезни, рутина, работа).

Определяет доминирующий подтип петли (`loop_subtype`):
- `health_anxiety` — ипохондрия, поиск болезней, гиперконтроль симптомов
- `work_escapism` — трудоголизм, бегство в рутину и контроль задач
- `somatic_burnout` — астения, скрытое истощение
- `mixed` — выражены оба полюса (работа + тревога о здоровье)
"""

from typing import List, Dict, Any, Optional, Set, Tuple
from pydantic import BaseModel, ConfigDict, Field

SIGN_RULERS_MODERN: Dict[str, str] = {
    "ari": "Mars", "aries": "Mars", "овен": "Mars",
    "tau": "Venus", "taurus": "Venus", "телец": "Venus",
    "gem": "Mercury", "gemini": "Mercury", "близнецы": "Mercury",
    "can": "Moon", "cancer": "Moon", "рак": "Moon",
    "leo": "Sun", "лев": "Sun",
    "vir": "Mercury", "virgo": "Mercury", "дева": "Mercury",
    "lib": "Venus", "libra": "Venus", "весы": "Venus",
    "sco": "Pluto", "scorpio": "Pluto", "скорпион": "Pluto",
    "sag": "Jupiter", "sagittarius": "Jupiter", "стрелец": "Jupiter",
    "cap": "Saturn", "capricorn": "Saturn", "козерог": "Saturn",
    "aqu": "Uranus", "aquarius": "Uranus", "водолей": "Uranus",
    "pis": "Neptune", "pisces": "Neptune", "рыбы": "Neptune",
}

SIGN_RULERS_TRADITIONAL: Dict[str, str] = {
    "sco": "Mars", "scorpio": "Mars", "скорпион": "Mars",
    "aqu": "Saturn", "aquarius": "Saturn", "водолей": "Saturn",
    "pis": "Jupiter", "pisces": "Jupiter", "рыбы": "Jupiter",
}

CORE_PLANETS: Set[str] = {
    "Sun", "Moon", "Mercury", "Venus", "Mars",
    "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto",
}

PLANET_DIGNITIES: Dict[str, Dict[str, Set[str]]] = {
    "sun": {
        "domicile": {"leo"},
        "exaltation": {"aries"},
        "detriment": {"aquarius"},
        "fall": {"libra"},
    },
    "moon": {
        "domicile": {"cancer"},
        "exaltation": {"taurus"},
        "detriment": {"capricorn"},
        "fall": {"scorpio"},
    },
    "mercury": {
        "domicile": {"gemini", "virgo"},
        "exaltation": {"virgo"},
        "detriment": {"sagittarius", "pisces"},
        "fall": {"pisces"},
    },
    "venus": {
        "domicile": {"taurus", "libra"},
        "exaltation": {"pisces"},
        "detriment": {"aries", "scorpio"},
        "fall": {"virgo"},
    },
    "mars": {
        "domicile": {"aries", "scorpio"},
        "exaltation": {"capricorn"},
        "detriment": {"taurus", "libra"},
        "fall": {"cancer"},
    },
    "jupiter": {
        "domicile": {"sagittarius", "pisces"},
        "exaltation": {"cancer"},
        "detriment": {"gemini", "virgo"},
        "fall": {"capricorn"},
    },
    "saturn": {
        "domicile": {"capricorn", "aquarius"},
        "exaltation": {"libra"},
        "detriment": {"cancer", "leo"},
        "fall": {"aries"},
    },
    "uranus": {
        "domicile": {"aquarius"},
        "exaltation": set(),
        "detriment": {"leo"},
        "fall": set(),
    },
    "neptune": {
        "domicile": {"pisces"},
        "exaltation": set(),
        "detriment": {"virgo"},
        "fall": set(),
    },
    "pluto": {
        "domicile": {"scorpio"},
        "exaltation": set(),
        "detriment": {"taurus"},
        "fall": set(),
    },
}

DIGNITY_RU: Dict[str, str] = {
    "domicile": "обитель",
    "exaltation": "экзальтация",
    "detriment": "изгнание",
    "fall": "падение",
    "peregrine": "перегрин",
}

ASPECT_SYMBOLS: Dict[str, str] = {
    "conjunction": "☌",
    "opposition": "☍",
    "square": "□",
    "trine": "△",
    "sextile": "⚹",
    "contraparallel": "∦",
    "parallel": "∥",
}

ESCAPISM_PROFILES: Dict[str, str] = {
    "aries": "Агрессивный трудоголизм и компульсивная спешка. Бегство от внутренней тревоги через физическое самоистязание, импульсивную работу без пауз и провоцирование конфликтов; риск мышечных спазмов, мигреней и гипертонии.",
    "taurus": "Заедание тревоги, материальный гиперконтроль и сенсорный застой. Бегство от подсознательных страхов в накопление вещей и рутину, упрямый отказ слышать сигналы тела; соматизация в область шеи, щитовидной железы и метаболические сбои.",
    "gemini": "Информационная интоксикация и ментальный шум. Компульсивный скроллинг, бесконечные пустые разговоры и распыление на 10 задач одновременно, чтобы заглушить голос подсознания; истощение нервной системы, бессонница и вегетативный тремор.",
    "cancer": "Эмоциональный эскапизм, уход в детскую беспомощность и затаенную обиду. Заедание страхов, соматизация в спазмы ЖКТ, язвенные процессы и желудочные колики из-за неспособности выразить скрытую боль и защитить личные границы.",
    "leo": "Нарциссический трудоголизм и демонстративный синдром отличника. Работа на износ ради признания, похвалы и поддержания фасада безупречности; соматизация в сердечно-сосудистую систему, гипертонические кризы и глубокое выгорание.",
    "virgo": "Ипохондрический микроменеджмент и маниакальный перфекционизм. Бегство от экзистенциального ужаса в стерилизацию пространства, составление чек-листов и бесконечные обследования до полного вегетативного истощения и психосоматических болей в кишечнике.",
    "libra": "Токсичное избегание конфликтов и созависимое спасательство. Подавление собственного гнева и потребностей ради иллюзии мира; соматизация в почки, надпочечники, кожные высыпания и хроническую поясничную усталость от груза чужих проблем.",
    "scorpio": "Погружение в чужие кризисы, самоедство и разрушительный контроль. Бегство от собственной боли через копание в чужом негативе или провоцирование катастроф на работе; психосоматика бьет по репродуктивной и гормональной системам.",
    "sagittarius": "Философский эскапизм и бегство в грандиозные прожекты. Фасадный оптимизм и отрицание физических ограничений тела, поучение других вместо реального лечения; перегрузка печени, желчного пузыря и нервное переутомление.",
    "capricorn": "Каменный панцирь гиперконтроля и суровый трудовой аскетизм. Жесткий запрет на проявление слабости, слез и отдыха; спазмирование глубоких мышц спины, остеохондроз, проблемы с суставами и зубами из-за невыносимой гиперответственности.",
    "aquarius": "Интеллектуальная диссоциация и уход в виртуальные миры. Бегство от болезненных эмоций в отстраненные ментальные схемы и технические детали; вегетативные кризы, сердечная аритмия, спазмы голеней и нервные тики от оторванности от тела.",
    "pisces": "Химический, фармакологический или жертвенный эскапизм. Размывание границ режима сна и питания, бегство в иллюзии, сериалы, медикаменты или роль страдальца; хроническая вялость, скрытые лимфатические отеки и аллергические реакции.",
}
SIGN_ESCAPISM_MAP = ESCAPISM_PROFILES

HEALTH_ANXIETY_DRIVER_NOTES: Dict[str, str] = {
    "aries": "Импульсивная паника при первых симптомах и желание немедленно «пробить» проблему экстренными анализами или жёстким вмешательством.",
    "taurus": "Фиксация на телесном дискомфорте, страх утраты физического ресурса и навязчивый поиск материальных гарантий безопасности здоровья.",
    "gemini": "Компульсивное чтение симптомов, форумов и медицинских статей; информационный перегруз превращает любые ощущения в поток тревожных гипотез.",
    "cancer": "Повышенная соматическая ранимость, тревожное вслушивание в ЖКТ и гормональные колебания, потребность в постоянном эмоциональном успокоении.",
    "leo": "Тревога за сердце и жизненный тонус, скрытая под фасадом бодрости, с резкими всплесками страха потерять контроль над телом.",
    "virgo": "Классический ипохондрический микроконтроль: ведение дневников симптомов, гиперфиксация на нормах анализов и вегетативные спазмы ЖКТ от тревоги.",
    "libra": "Колебания между противоречивыми мнениями врачей и перенос фоновой тревоги за отношения и равновесие в поиск соматических причин.",
    "scorpio": "Катастрофизация телесных ощущений: склонность искать самые тяжёлые скрытые патологии и застревать в навязчивых проверках.",
    "sagittarius": "Качели между катастрофизацией симптомов (масштабные теории и перебор концепций здоровья) и фасадным отрицанием базовой гигиены восстановления.",
    "capricorn": "Жёсткий гиперконтроль тела, зажимы в спине и суставах на фоне страха оказаться уязвимым и неработоспособным из-за болезни.",
    "aquarius": "Диссоциация с телом и скачки вегетатики: попытка просчитать симптомы через разрозненные схемы в интернете вместо контакта с реальными ощущениями.",
    "pisces": "Размытые телесные границы и мнительность: психика буквально «подхватывает» описанные симптомы, усиливая психосоматический туман и усталость.",
}

LIGHTNING_ROD_ARTIFACTS: Dict[str, str] = {
    "sun": "solar_creative_outlet",
    "moon": "somatic_safety_anchor",
    "mercury": "expressive_journaling",
    "venus": "sensory_grounding_ritual",
    "mars": "kinetic_discharge_protocol",
    "jupiter": "philosophical_reframing_canvas",
    "saturn": "timeboxing_architecture",
    "uranus": "cognitive_disruption_lab",
    "neptune": "transpersonal_art_decompression",
    "pluto": "crisis_alchemy_chamber",
    "chiron": "vulnerability_integration_journal",
    "default": "grounding_anchor_protocol",
}


def normalize_sign_key(sign: str) -> str:
    if not sign:
        return ""
    s = str(sign).lower().strip().replace(" ", "").replace("_", "").replace("-", "")
    aliases = {
        "aries": "aries", "ari": "aries", "овен": "aries",
        "taurus": "taurus", "tau": "taurus", "телец": "taurus",
        "gemini": "gemini", "gem": "gemini", "близнецы": "gemini",
        "cancer": "cancer", "can": "cancer", "рак": "cancer",
        "leo": "leo", "лев": "leo",
        "virgo": "virgo", "vir": "virgo", "дева": "virgo",
        "libra": "libra", "lib": "libra", "весы": "libra",
        "scorpio": "scorpio", "sco": "scorpio", "скорпион": "scorpio",
        "sagittarius": "sagittarius", "sag": "sagittarius", "стрелец": "sagittarius",
        "capricorn": "capricorn", "cap": "capricorn", "козерог": "capricorn",
        "aquarius": "aquarius", "aqu": "aquarius", "водолей": "aquarius",
        "pisces": "pisces", "pis": "pisces", "рыбы": "pisces",
    }
    return aliases.get(s, aliases.get(s[:3], s))


def get_sign_ruler(sign: str) -> str:
    norm = normalize_sign_key(sign)
    return SIGN_RULERS_MODERN.get(norm, "Mars")


def get_sign_all_rulers(sign: str) -> Set[str]:
    norm = normalize_sign_key(sign)
    rulers: Set[str] = set()
    if norm in SIGN_RULERS_MODERN:
        rulers.add(SIGN_RULERS_MODERN[norm])
    if norm in SIGN_RULERS_TRADITIONAL:
        rulers.add(SIGN_RULERS_TRADITIONAL[norm])
    return rulers


def get_planet_dignity(planet: str, sign: str) -> Optional[str]:
    p_key = normalize_planet_name(planet).lower() if planet else ""
    s_key = normalize_sign_key(sign)
    if not p_key or not s_key or p_key not in PLANET_DIGNITIES:
        return None
    rules = PLANET_DIGNITIES[p_key]
    for status in ("domicile", "exaltation", "detriment", "fall"):
        if s_key in rules.get(status, set()):
            return status
    return "peregrine"


def normalize_planet_name(name: str) -> str:
    if not name:
        return ""
    s = str(name).strip().lower().replace(" ", "_").replace("-", "")
    mapping = {
        "sun": "Sun", "солнце": "Sun",
        "moon": "Moon", "луна": "Moon",
        "mercury": "Mercury", "меркурий": "Mercury",
        "venus": "Venus", "венера": "Venus",
        "mars": "Mars", "марс": "Mars",
        "jupiter": "Jupiter", "юпитер": "Jupiter",
        "saturn": "Saturn", "сатурн": "Saturn",
        "uranus": "Uranus", "уран": "Uranus",
        "neptune": "Neptune", "нептун": "Neptune",
        "pluto": "Pluto", "плутон": "Pluto",
        "chiron": "Chiron", "хирон": "Chiron",
        "lilith": "Lilith", "лилит": "Lilith",
        "mean_lilith": "Lilith", "true_lilith": "Lilith",
    }
    return mapping.get(s, name.capitalize())


def _safe_int(val: Any) -> Optional[int]:
    if val is None:
        return None
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


def _collect_hard_aspects_between(
    aspects: List[Dict[str, Any]],
    target_planets_lower: Set[str],
    source_planets_lower: Set[str],
    conj_max_orb: float = 8.0,
) -> List[Dict[str, Any]]:
    hits: List[Dict[str, Any]] = []
    seen: Set[Tuple[str, str, str]] = set()
    for asp in (aspects or []):
        if not isinstance(asp, dict):
            continue
        p1 = normalize_planet_name(str(asp.get("p1") or asp.get("planet1") or "")).lower()
        p2 = normalize_planet_name(str(asp.get("p2") or asp.get("planet2") or "")).lower()
        if not p1 or not p2 or p1 == p2:
            continue

        if p1 in target_planets_lower and p2 in source_planets_lower:
            target, other = p1, p2
        elif p2 in target_planets_lower and p1 in source_planets_lower:
            target, other = p2, p1
        else:
            continue

        asp_type = str(asp.get("type") or asp.get("aspect") or "").strip().lower()
        orb_val = asp.get("orb") if "orb" in asp else asp.get("orbit")
        try:
            orb = round(float(orb_val), 2) if orb_val is not None else 99.0
        except (ValueError, TypeError):
            orb = 99.0

        is_hard = (
            asp_type in ("square", "opposition", "contraparallel", "контрпараллель")
            or (asp_type == "conjunction" and orb <= conj_max_orb)
        )
        if not is_hard:
            continue

        dedup_key = (target, other, asp_type)
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        sym = ASPECT_SYMBOLS.get(asp_type, asp_type)
        target_cap = normalize_planet_name(target)
        other_cap = normalize_planet_name(other)
        hits.append({
            "target": target_cap,
            "other": other_cap,
            "aspect": asp_type,
            "orb": orb,
            "label": f"{target_cap} {sym} {other_cap}",
        })
    return hits


class PsychosomaticDiagnosis(BaseModel):
    has_psychosomatic_loop: bool = False
    loop_type: Optional[str] = None  # "12_in_6", "6_in_12", "mutual"
    loop_subtype: Optional[str] = None  # "health_anxiety", "work_escapism", "somatic_burnout", "mixed", "none"
    loop_driver_planet: Optional[str] = None
    driver_sign: Optional[str] = None
    driver_house: Optional[int] = None
    driver_dignity: Optional[str] = None
    severity: Optional[str] = None  # "CRITICAL" или "MODERATE"
    false_compensation_risk: Optional[str] = None
    recommended_artifacts: List[str] = Field(default_factory=list)
    ruler_12: Optional[str] = None
    ruler_12_house: Optional[int] = None
    ruler_6: Optional[str] = None
    ruler_6_house: Optional[int] = None
    house6_ruler: Optional[Dict[str, Any]] = None
    mutual_reception: Optional[bool] = None
    asc_ruler_state: Optional[Dict[str, Any]] = None
    planets_in_6_and_8: Optional[List[Dict[str, Any]]] = None
    lightning_rod_planet: Optional[str] = None
    lightning_rod_artifact: Optional[str] = None
    summary_ru: Optional[str] = None
    details: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(extra="ignore")

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump(exclude_none=True)


class PsychosomaticLoopDetector:
    @classmethod
    def get_escapism_profile(cls, sign: str) -> str:
        """Возвращает психологический профиль ложной компенсации (эскапизма) по знаку Зодиака."""
        norm = normalize_sign_key(sign)
        return ESCAPISM_PROFILES.get(
            norm,
            f"Компульсивный эскапизм по темам знака {sign}: уход от подсознательной тревоги в гиперактивность или подавление симптомов."
        )

    _get_escapism_profile = get_escapism_profile

    @classmethod
    def detect_loop(
        cls,
        houses: List[Dict[str, Any]],
        planets: List[Dict[str, Any]],
        aspects: List[Dict[str, Any]],
        compensatory_patterns: Optional[List[Dict[str, Any]]] = None,
    ) -> PsychosomaticDiagnosis:
        if not houses or not planets:
            return PsychosomaticDiagnosis(has_psychosomatic_loop=False)

        houses_by_num: Dict[int, Dict[str, Any]] = {}
        for idx, h in enumerate(houses):
            if not isinstance(h, dict):
                continue
            h_num = _safe_int(h.get("house"))
            if h_num is None:
                h_num = idx + 1
            houses_by_num[h_num] = h

        planets_by_name: Dict[str, Dict[str, Any]] = {}
        planets_in_house: Dict[int, List[Dict[str, Any]]] = {}
        for p in planets:
            if not isinstance(p, dict):
                continue
            raw_name = p.get("name") or p.get("planet") or p.get("point")
            if not raw_name:
                continue
            norm_name = normalize_planet_name(str(raw_name))
            planets_by_name[norm_name.lower()] = p
            p_house = _safe_int(p.get("house"))
            if p_house is not None and norm_name in CORE_PLANETS:
                p_sign = p.get("sign") or ""
                planets_in_house.setdefault(p_house, []).append({
                    "name": norm_name,
                    "sign": p_sign,
                    "house": p_house,
                    "dignity": get_planet_dignity(norm_name, p_sign),
                })

        h12 = houses_by_num.get(12)
        h6 = houses_by_num.get(6)
        h1 = houses_by_num.get(1)
        h3 = houses_by_num.get(3)
        h8 = houses_by_num.get(8)

        sign_12 = (h12.get("sign") or h12.get("cusp_sign") or "") if h12 else ""
        sign_6 = (h6.get("sign") or h6.get("cusp_sign") or "") if h6 else ""
        sign_1 = (h1.get("sign") or h1.get("cusp_sign") or "") if h1 else ""
        sign_3 = (h3.get("sign") or h3.get("cusp_sign") or "") if h3 else ""
        sign_8 = (h8.get("sign") or h8.get("cusp_sign") or "") if h8 else ""

        ruler_12 = get_sign_ruler(sign_12)
        ruler_6 = get_sign_ruler(sign_6)
        ruler_3 = get_sign_ruler(sign_3) if sign_3 else ""
        ruler_8 = get_sign_ruler(sign_8) if sign_8 else ""
        asc_ruler = get_sign_ruler(sign_1) if sign_1 else ""

        p12_obj = planets_by_name.get(ruler_12.lower())
        p6_obj = planets_by_name.get(ruler_6.lower())
        p8_obj = planets_by_name.get(ruler_8.lower()) if ruler_8 else None
        p_asc_obj = planets_by_name.get(asc_ruler.lower()) if asc_ruler else None

        ruler_12_house = _safe_int(p12_obj.get("house")) if p12_obj else None
        ruler_6_house = _safe_int(p6_obj.get("house")) if p6_obj else None
        ruler_8_house = _safe_int(p8_obj.get("house")) if p8_obj else None

        ruler_12_in_6 = (ruler_12_house == 6)
        ruler_6_in_12 = (ruler_6_house == 12)

        if not (ruler_12_in_6 or ruler_6_in_12):
            return PsychosomaticDiagnosis(
                has_psychosomatic_loop=False,
                loop_type="none",
                loop_subtype="none",
                severity="NONE",
                false_compensation_risk="Отсутствует",
                recommended_artifacts=[],
                ruler_12=ruler_12,
                ruler_12_house=ruler_12_house,
                ruler_6=ruler_6,
                ruler_6_house=ruler_6_house,
                summary_ru="Психосоматическая петля 12 <-> 6 Дома не обнаружена (управители не стоят во взаимных домах).",
            )

        if ruler_12_in_6 and ruler_6_in_12:
            loop_type = "mutual"
            driver_planet = ruler_12
            driver_obj = p12_obj or p6_obj
        elif ruler_12_in_6:
            loop_type = "12_in_6"
            driver_planet = ruler_12
            driver_obj = p12_obj
        else:
            loop_type = "6_in_12"
            driver_planet = ruler_6
            driver_obj = p6_obj

        driver_sign = (driver_obj.get("sign") or "") if driver_obj else ""
        driver_house = _safe_int(driver_obj.get("house")) if driver_obj else None
        driver_dignity = get_planet_dignity(driver_planet, driver_sign) if driver_sign else None

        # 6. Оценка поражений планеты-драйвера
        driver_lower = driver_planet.lower()
        tense_aspects_found: List[Dict[str, Any]] = []
        aspect_partners_of_driver: Set[str] = set()

        for asp in (aspects or []):
            if not isinstance(asp, dict):
                continue
            p1_norm = normalize_planet_name(str(asp.get("p1") or asp.get("planet1") or "")).lower()
            p2_norm = normalize_planet_name(str(asp.get("p2") or asp.get("planet2") or "")).lower()

            if driver_lower not in (p1_norm, p2_norm):
                continue

            other_planet = p2_norm if p1_norm == driver_lower else p1_norm
            asp_type = str(asp.get("type") or asp.get("aspect") or "").strip().lower()
            orb_val = asp.get("orb") if "orb" in asp else asp.get("orbit")
            try:
                orb = round(float(orb_val), 2) if orb_val is not None else 99.0
            except (ValueError, TypeError):
                orb = 99.0

            aspect_partners_of_driver.add(other_planet)
            is_afflicted = False
            reason = ""

            if asp_type in ["square", "opposition"]:
                is_afflicted = True
                reason = f"{asp_type} to {other_planet} (orb {orb}°)"
            elif other_planet == "sun" and driver_lower != "sun":
                if asp_type == "conjunction":
                    if orb <= 0.3:
                        is_afflicted = True
                        reason = f"cazimi with Sun (orb {orb}°)"
                    elif orb <= 8.5:
                        is_afflicted = True
                        reason = f"combustion with Sun (orb {orb}°)"
            elif asp_type in ["contraparallel", "контрпараллель"]:
                is_afflicted = True
                reason = f"contraparallel to {other_planet}"
            elif asp_type in ["parallel", "параллель"] and other_planet in ["saturn", "pluto", "mars", "lilith", "mean_lilith"]:
                is_afflicted = True
                reason = f"parallel to malefic {other_planet}"
            elif asp_type == "conjunction" and other_planet in ["saturn", "pluto", "mars", "lilith", "mean_lilith"] and orb <= 6.0:
                is_afflicted = True
                reason = f"conjunction to malefic {other_planet} (orb {orb}°)"

            if is_afflicted:
                tense_aspects_found.append({
                    "aspect": asp_type,
                    "other_planet": other_planet,
                    "orb": orb,
                    "reason": reason,
                })

        severity = "CRITICAL" if len(tense_aspects_found) > 0 else "MODERATE"

        # 6.1. Богатый астрологический контекст: управитель 6-го, взаимная рецепция, управитель 1-го/Луна, планеты 6 и 8 домов
        r6_sign = (p6_obj.get("sign") or "") if p6_obj else ""
        r6_dignity = get_planet_dignity(ruler_6, r6_sign) if r6_sign else None
        house6_ruler_info: Dict[str, Any] = {
            "planet": ruler_6,
            "sign": r6_sign or None,
            "house": ruler_6_house,
            "dignity": r6_dignity,
        }

        h6_ruler_candidates: List[str] = [ruler_6]
        trad_r6 = SIGN_RULERS_TRADITIONAL.get(normalize_sign_key(sign_6))
        if trad_r6 and trad_r6 not in h6_ruler_candidates:
            h6_ruler_candidates.append(trad_r6)

        reception_candidates: List[str] = [ruler_12]
        trad_r12 = SIGN_RULERS_TRADITIONAL.get(normalize_sign_key(sign_12))
        if trad_r12 and trad_r12 not in reception_candidates:
            reception_candidates.append(trad_r12)
        if ruler_3 and ruler_3 not in reception_candidates:
            reception_candidates.append(ruler_3)
        trad_r3 = SIGN_RULERS_TRADITIONAL.get(normalize_sign_key(sign_3))
        if trad_r3 and trad_r3 not in reception_candidates:
            reception_candidates.append(trad_r3)
        if "Mercury" not in reception_candidates:
            reception_candidates.append("Mercury")

        mutual_reception = False
        mutual_reception_pair: Optional[str] = None
        for r6_cand in h6_ruler_candidates:
            r6_cand_obj = planets_by_name.get(r6_cand.lower())
            if not r6_cand_obj:
                continue
            r6_cand_rulers_of_pos = get_sign_all_rulers(r6_cand_obj.get("sign") or "")
            for other_cand in reception_candidates:
                if other_cand == r6_cand:
                    continue
                other_obj = planets_by_name.get(other_cand.lower())
                if not other_obj:
                    continue
                other_rulers_of_pos = get_sign_all_rulers(other_obj.get("sign") or "")
                if other_cand in r6_cand_rulers_of_pos and r6_cand in other_rulers_of_pos:
                    mutual_reception = True
                    mutual_reception_pair = f"{r6_cand} ↔ {other_cand}"
                    break
            if mutual_reception:
                break

        malefic_stressors = {"pluto", "saturn", "neptune"}
        asc_hard_aspects = (
            _collect_hard_aspects_between(aspects, {asc_ruler.lower()}, malefic_stressors)
            if asc_ruler else []
        )
        moon_hard_aspects = _collect_hard_aspects_between(aspects, {"moon"}, malefic_stressors)
        # Если Луна сама является управителем Асцендента — избегаем дублирования в сводке
        asc_is_moon = (asc_ruler.lower() == "moon")
        moon_only_hard = [] if asc_is_moon else moon_hard_aspects
        combined_asc_moon_hits = asc_hard_aspects + moon_only_hard

        asc_sign_val = (p_asc_obj.get("sign") or "") if p_asc_obj else ""
        asc_ruler_state: Dict[str, Any] = {
            "asc_sign": sign_1 or None,
            "planet": asc_ruler or None,
            "sign": asc_sign_val or None,
            "house": _safe_int(p_asc_obj.get("house")) if p_asc_obj else None,
            "dignity": get_planet_dignity(asc_ruler, asc_sign_val) if (asc_ruler and asc_sign_val) else None,
            "hard_aspects": asc_hard_aspects,
            "moon_hard_aspects": moon_hard_aspects,
            "is_afflicted": len(combined_asc_moon_hits) > 0,
            "summary": ", ".join(h["label"] for h in combined_asc_moon_hits[:3]) or None,
        }

        planets_in_6 = planets_in_house.get(6, [])
        planets_in_8 = planets_in_house.get(8, [])
        planets_in_12 = planets_in_house.get(12, [])
        planets_in_3 = planets_in_house.get(3, [])
        planets_in_6_and_8 = planets_in_6 + planets_in_8

        # 6.2. Определение доминирующего подтипа петли (loop_subtype)
        health_factors: List[str] = []
        health_score = 0.0

        r6_norm_sign = normalize_sign_key(r6_sign)
        driver_norm_sign = normalize_sign_key(driver_sign)
        h6_norm_sign = normalize_sign_key(sign_6)
        h12_norm_sign = normalize_sign_key(sign_12)

        # Фактор 1: управитель 6-го в Деве, 3-м, 8-м или 12-м доме (или во взаимной рецепции с Меркурием / упр. 12/3)
        if ruler_6_house in (3, 8, 12) or r6_norm_sign == "virgo" or mutual_reception:
            health_factors.append("h6_ruler_in_virgo_3_8_12_or_reception")
            health_score += 1.2 + (0.8 if mutual_reception else 0.0)

        # Фактор 2: управитель 1-го дома или Луна поражён Плутоном, Сатурном или Нептуном
        if combined_asc_moon_hits:
            health_factors.append("asc_ruler_or_moon_afflicted")
            has_pluto = any(h["other"].lower() == "pluto" for h in combined_asc_moon_hits)
            health_score += 1.3 + (0.4 if has_pluto else 0.0)

        # Фактор 3: Солнце/Луна/Меркурий в 6-м доме при акцентированном 8-м / 12-м доме
        has_personal_in_6 = any(p["name"] in ("Sun", "Moon", "Mercury") for p in planets_in_6)
        h8_or_h12_accentuated = (
            len(planets_in_8) > 0
            or len(planets_in_12) > 0
            or (ruler_8_house in (1, 6, 12))
            or (ruler_12_in_6 and len(tense_aspects_found) > 0)
        )
        if has_personal_in_6 and h8_or_h12_accentuated:
            health_factors.append("personal_planet_in_6_with_8_12_accent")
            has_malefic_in_8_or_12 = any(
                p["name"] in ("Saturn", "Pluto") for p in (planets_in_8 + planets_in_12)
            )
            health_score += 1.2 + (0.4 if has_malefic_in_8_or_12 else 0.0)

        if driver_norm_sign == "virgo" or h6_norm_sign == "virgo":
            health_score += 0.4

        # Полюс work_escapism (10-й дом, Козерог, Овен, Марс, Сатурн при слабом 3/8/Луне-Плутоне)
        work_score = 0.0
        if driver_house == 10 or ruler_6_house == 10 or ruler_12_house == 10:
            work_score += 1.3
        if driver_planet in ("Mars", "Saturn") or ruler_6 in ("Mars", "Saturn"):
            work_score += 1.0
        if driver_norm_sign in ("capricorn", "aries") or h6_norm_sign in ("capricorn", "aries") or r6_norm_sign in ("capricorn", "aries"):
            work_score += 0.9
        if len(health_factors) < 2 and ("mars" in aspect_partners_of_driver or "saturn" in aspect_partners_of_driver):
            work_score += 0.6

        # Полюс somatic_burnout (Рыбы, Нептун, Луна в 6/12 без жёсткой связки с 3-м домом и Плутоном)
        burnout_score = 0.0
        if driver_planet in ("Neptune", "Moon") or ruler_6 in ("Neptune", "Moon") or ruler_12 in ("Neptune", "Moon"):
            burnout_score += 1.0
        if driver_norm_sign == "pisces" or h6_norm_sign == "pisces" or h12_norm_sign == "pisces":
            burnout_score += 1.0
        if any(p["name"] in ("Neptune", "Moon") for p in (planets_in_6 + planets_in_12)):
            burnout_score += 0.8
        has_h3_pluto_link = (
            ruler_6_house == 3
            or len(planets_in_3) > 0
            or any(h["other"].lower() == "pluto" for h in combined_asc_moon_hits)
            or ("pluto" in aspect_partners_of_driver)
        )
        if has_h3_pluto_link:
            burnout_score *= 0.4

        is_health_strong = (len(health_factors) >= 2) or (health_score >= 2.2)
        is_work_strong = (work_score >= 1.8)
        is_burnout_strong = (burnout_score >= 1.8)

        if is_health_strong and is_work_strong:
            loop_subtype = "mixed"
        elif is_health_strong:
            loop_subtype = "health_anxiety"
        elif is_burnout_strong and burnout_score >= work_score:
            loop_subtype = "somatic_burnout"
        elif work_score >= 0.9:
            loop_subtype = "work_escapism"
        elif health_score >= 1.0:
            loop_subtype = "health_anxiety"
        elif burnout_score >= 1.0:
            loop_subtype = "somatic_burnout"
        else:
            loop_subtype = "work_escapism"

        # 7. Маппинг "Ложной Компенсации" с учётом loop_subtype
        base_escapism = ESCAPISM_PROFILES.get(
            driver_norm_sign,
            f"Компульсивный эскапизм по темам знака {driver_sign}: уход от подсознательной тревоги в гиперактивность или подавление симптомов."
        )
        if loop_subtype == "health_anxiety":
            driver_ha_note = HEALTH_ANXIETY_DRIVER_NOTES.get(
                driver_norm_sign,
                f"Мнительность и сканирование симптомов по знаку {driver_sign or 'драйвера'}."
            )
            false_comp = (
                "Ипохондрический цикл и гиперконтроль симптомов: подавленная тревога 12-го дома "
                "маскируется под навязчивый поиск скрытых диагнозов и чтение медицинской информации. "
                + driver_ha_note
            )
        elif loop_subtype == "mixed":
            driver_ha_note = HEALTH_ANXIETY_DRIVER_NOTES.get(driver_norm_sign, "")
            false_comp = (
                "Смешанный психосоматический цикл (трудовой эскапизм + тревога о здоровье): "
                "чередование побега в переработки/контроль с приступами ипохондрической фиксации на симптомах. "
                + (driver_ha_note or base_escapism)
            )
        elif loop_subtype == "somatic_burnout":
            false_comp = (
                "Скрытое соматическое истощение и астения: подавленное напряжение размывает границы сна и восстановления, "
                "уводя в хроническую усталость, психосоматическую вялость или избегание нагрузки. "
                + base_escapism
            )
        else:
            false_comp = base_escapism

        # 8. Определение планеты-Громоотвода
        rod_planet = ""
        rod_artifact = ""

        patterns_list = compensatory_patterns
        if isinstance(patterns_list, dict):
            patterns_list = (
                patterns_list.get("compensatory_patterns")
                or patterns_list.get("patterns")
                or []
            )
        elif patterns_list is None:
            try:
                from app.engine.analyzers.compensatory_node_finder import find_compensatory_patterns
                patterns_resp = find_compensatory_patterns(aspects, as_dict=True)
                patterns_list = patterns_resp.get("compensatory_patterns", [])
            except Exception:
                try:
                    from apps.api.server.services.astro.compensatory_node_finder import find_compensatory_patterns
                    patterns_resp = find_compensatory_patterns(aspects, as_dict=True)
                    patterns_list = patterns_resp.get("compensatory_patterns", [])
                except Exception:
                    patterns_list = []

        if patterns_list and isinstance(patterns_list, list):
            for pat in patterns_list:
                if isinstance(pat, dict):
                    cand_rod = (
                        pat.get("lightning_rod_planet")
                        or pat.get("lightning_rod")
                        or pat.get("apex_planet")
                        or pat.get("apex_point")
                    )
                else:
                    cand_rod = (
                        getattr(pat, "lightning_rod_planet", None)
                        or getattr(pat, "lightning_rod", None)
                        or getattr(pat, "apex_planet", None)
                        or getattr(pat, "apex_point", None)
                    )
                if cand_rod and cand_rod != "—":
                    rod_planet = normalize_planet_name(str(cand_rod))
                    break

        if rod_planet:
            rod_artifact = LIGHTNING_ROD_ARTIFACTS.get(
                rod_planet.lower(),
                f"{rod_planet.lower()}_grounding_valve"
            )
        else:
            rod_artifact = LIGHTNING_ROD_ARTIFACTS["default"]

        # 9. Подбор цифровых инструментов строго по подтипу петли
        SUBTYPE_ARTIFACTS: Dict[str, List[str]] = {
            "health_anxiety": [
                "symptom_googling_ban",
                "scheduled_checkup_protocol",
                "body_vs_thought_diary",
            ],
            "work_escapism": [
                "sleep_journal",
                "strict_kanban",
                "work_boundaries_protocol",
            ],
            "somatic_burnout": [
                "sleep_journal",
                "somatic_safety_anchor",
                "work_boundaries_protocol",
            ],
            "mixed": [
                "symptom_googling_ban",
                "body_vs_thought_diary",
                "work_boundaries_protocol",
                "scheduled_checkup_protocol",
            ],
        }
        recommended_artifacts = list(SUBTYPE_ARTIFACTS.get(loop_subtype, SUBTYPE_ARTIFACTS["work_escapism"]))

        if severity == "CRITICAL":
            if "somatic_tracker" not in recommended_artifacts:
                recommended_artifacts.insert(0, "somatic_tracker")
            if rod_artifact and rod_artifact not in recommended_artifacts:
                recommended_artifacts.append(rod_artifact)

        type_desc = (
            "Управитель 12 Дома (подсознание) стоит в 6 Доме (тело/работа)"
            if loop_type == "12_in_6"
            else "Управитель 6 Дома (тело/работа) стоит в 12 Доме (подсознание)"
            if loop_type == "6_in_12"
            else "Взаимная петля: управители 6 и 12 Домов взаимно замкнуты друг на друга"
        )
        subtype_ru_labels = {
            "health_anxiety": "ипохондрический цикл и тревога о здоровье",
            "work_escapism": "трудовой эскапизм и гиперконтроль задач",
            "somatic_burnout": "соматическое истощение и астения",
            "mixed": "смешанный вектор (переработки + тревога о здоровье)",
        }

        summary_ru = (
            f"Выявлена психосоматическая петля ({type_desc}; ведущий вектор: {subtype_ru_labels.get(loop_subtype, loop_subtype)}). "
            f"Ведущая планета: {driver_planet} в знаке {driver_sign or 'неизвестно'}"
            f"{f' ({DIGNITY_RU[driver_dignity]})' if driver_dignity and driver_dignity != 'peregrine' else ''}. "
            f"Уровень критичности: {severity} "
            f"({'высокий риск психосоматических обострений' if severity == 'CRITICAL' else 'умеренное напряжение'})."
        )

        return PsychosomaticDiagnosis(
            has_psychosomatic_loop=True,
            loop_type=loop_type,
            loop_subtype=loop_subtype,
            loop_driver_planet=driver_planet,
            driver_sign=driver_sign or None,
            driver_house=driver_house,
            driver_dignity=driver_dignity,
            severity=severity,
            false_compensation_risk=false_comp,
            recommended_artifacts=recommended_artifacts,
            ruler_12=ruler_12,
            ruler_12_house=ruler_12_house,
            ruler_6=ruler_6,
            ruler_6_house=ruler_6_house,
            house6_ruler=house6_ruler_info,
            mutual_reception=mutual_reception,
            asc_ruler_state=asc_ruler_state,
            planets_in_6_and_8=planets_in_6_and_8,
            lightning_rod_planet=rod_planet or None,
            lightning_rod_artifact=rod_artifact or None,
            summary_ru=summary_ru,
            details={
                "sign_12": sign_12,
                "sign_6": sign_6,
                "sign_1": sign_1,
                "tense_aspects_count": len(tense_aspects_found),
                "tense_aspects": tense_aspects_found,
                "loop_subtype": loop_subtype,
                "health_factors": health_factors,
                "health_score": round(health_score, 2),
                "work_score": round(work_score, 2),
                "burnout_score": round(burnout_score, 2),
                "mutual_reception_pair": mutual_reception_pair,
            },
        )


def detect_psychosomatic_loop(
    houses: List[Dict[str, Any]],
    planets: List[Dict[str, Any]],
    aspects: List[Dict[str, Any]],
    compensatory_patterns: Optional[List[Dict[str, Any]]] = None,
) -> PsychosomaticDiagnosis:
    return PsychosomaticLoopDetector.detect_loop(
        houses=houses,
        planets=planets,
        aspects=aspects,
        compensatory_patterns=compensatory_patterns,
    )
