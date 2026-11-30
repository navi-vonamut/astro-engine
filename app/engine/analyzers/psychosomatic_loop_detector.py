# app/engine/analyzers/psychosomatic_loop_detector.py
"""
Детектор психосоматических петель (PsychosomaticLoopDetector).
=============================================================
Выявляет критические взаимосвязи между 12 Домом (подсознание, страхи, скрытые травмы, изоляция)
и 6 Домом (физическое здоровье, тело, болезни, рутина, работа).
"""

from typing import List, Dict, Any, Optional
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


class PsychosomaticDiagnosis(BaseModel):
    has_psychosomatic_loop: bool = False
    loop_type: Optional[str] = None  # "12_in_6", "6_in_12", "mutual"
    loop_driver_planet: Optional[str] = None
    driver_sign: Optional[str] = None
    driver_house: Optional[int] = None
    severity: Optional[str] = None  # "CRITICAL" или "MODERATE"
    false_compensation_risk: Optional[str] = None
    recommended_artifacts: List[str] = Field(default_factory=list)
    ruler_12: Optional[str] = None
    ruler_12_house: Optional[int] = None
    ruler_6: Optional[str] = None
    ruler_6_house: Optional[int] = None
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
            h_num = h.get("house")
            if h_num is None:
                h_num = idx + 1
            try:
                houses_by_num[int(h_num)] = h
            except (ValueError, TypeError):
                continue

        planets_by_name: Dict[str, Dict[str, Any]] = {}
        for p in planets:
            if not isinstance(p, dict):
                continue
            raw_name = p.get("name") or p.get("planet") or p.get("point")
            if raw_name:
                norm_name = normalize_planet_name(str(raw_name))
                planets_by_name[norm_name.lower()] = p

        h12 = houses_by_num.get(12)
        h6 = houses_by_num.get(6)

        sign_12 = h12.get("sign") or h12.get("cusp_sign") or "" if h12 else ""
        sign_6 = h6.get("sign") or h6.get("cusp_sign") or "" if h6 else ""

        ruler_12 = get_sign_ruler(sign_12)
        ruler_6 = get_sign_ruler(sign_6)

        p12_obj = planets_by_name.get(ruler_12.lower())
        p6_obj = planets_by_name.get(ruler_6.lower())

        ruler_12_house: Optional[int] = None
        if p12_obj and p12_obj.get("house") is not None:
            try:
                ruler_12_house = int(p12_obj["house"])
            except (ValueError, TypeError):
                pass

        ruler_6_house: Optional[int] = None
        if p6_obj and p6_obj.get("house") is not None:
            try:
                ruler_6_house = int(p6_obj["house"])
            except (ValueError, TypeError):
                pass

        ruler_12_in_6 = (ruler_12_house == 6)
        ruler_6_in_12 = (ruler_6_house == 12)

        has_loop = ruler_12_in_6 or ruler_6_in_12

        if not has_loop:
            return PsychosomaticDiagnosis(
                has_psychosomatic_loop=False,
                loop_type="none",
                severity="NONE",
                false_compensation_risk="Отсутствует",
                recommended_artifacts=[],
                ruler_12=ruler_12,
                ruler_12_house=ruler_12_house,
                ruler_6=ruler_6,
                ruler_6_house=ruler_6_house,
                summary_ru="Психосоматическая петля 12 <-> 6 Дома не обнаружена (управители не стоят во взаимных домах).",
            )

        driver_planet = ""
        driver_obj = None
        driver_sign = ""
        driver_house: Optional[int] = None
        loop_type = ""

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

        if driver_obj:
            driver_sign = driver_obj.get("sign") or ""
            driver_house = driver_obj.get("house")

        severity = "MODERATE"
        driver_lower = driver_planet.lower()
        tense_aspects_found: List[Dict[str, Any]] = []

        for asp in (aspects or []):
            if not isinstance(asp, dict):
                continue
            p1_raw = asp.get("p1") or asp.get("planet1") or ""
            p2_raw = asp.get("p2") or asp.get("planet2") or ""
            p1_norm = normalize_planet_name(str(p1_raw)).lower()
            p2_norm = normalize_planet_name(str(p2_raw)).lower()

            if driver_lower not in (p1_norm, p2_norm):
                continue

            other_planet = p2_norm if p1_norm == driver_lower else p1_norm
            asp_type = str(asp.get("type") or asp.get("aspect") or "").strip().lower()
            orb_val = asp.get("orb") if "orb" in asp else asp.get("orbit")
            try:
                orb = round(float(orb_val), 2) if orb_val is not None else 99.0
            except (ValueError, TypeError):
                orb = 99.0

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

        if len(tense_aspects_found) > 0:
            severity = "CRITICAL"
        else:
            severity = "MODERATE"

        norm_driver_sign = normalize_sign_key(driver_sign)
        false_comp = ESCAPISM_PROFILES.get(
            norm_driver_sign,
            f"Компульсивный эскапизм по темам знака {driver_sign}: уход от подсознательной тревоги в гиперактивность или подавление симптомов."
        )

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

        recommended_artifacts: List[str] = [
            "sleep_journal",
            "strict_kanban",
            "work_boundaries_protocol",
        ]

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

        summary_ru = (
            f"Выявлена психосоматическая петля ({type_desc}). "
            f"Ведущая планета: {driver_planet} в знаке {driver_sign or 'неизвестно'}. "
            f"Уровень критичности: {severity} "
            f"({'высокий риск психосоматических обострений и выгорания' if severity == 'CRITICAL' else 'умеренное напряжение'})."
        )

        return PsychosomaticDiagnosis(
            has_psychosomatic_loop=True,
            loop_type=loop_type,
            loop_driver_planet=driver_planet,
            driver_sign=driver_sign or None,
            driver_house=driver_house,
            severity=severity,
            false_compensation_risk=false_comp,
            recommended_artifacts=recommended_artifacts,
            ruler_12=ruler_12,
            ruler_12_house=ruler_12_house,
            ruler_6=ruler_6,
            ruler_6_house=ruler_6_house,
            lightning_rod_planet=rod_planet or None,
            lightning_rod_artifact=rod_artifact or None,
            summary_ru=summary_ru,
            details={
                "sign_12": sign_12,
                "sign_6": sign_6,
                "tense_aspects_count": len(tense_aspects_found),
                "tense_aspects": tense_aspects_found,
            }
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
