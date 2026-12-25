from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

from app.engine.core.models import BirthInput
from app.engine.geo_engine import GeoAstroEngine

CATALOG_DIR = Path(__file__).resolve().parent.parent / "data" / "match_catalogs"
SUPPORTED_LANGS = ("ru", "en", "es", "pt", "fr", "it", "de", "ar", "tr")

_PARTNER_TYPES: List[Dict[str, Any]] = []
_PARTNER_PLACES: List[Dict[str, Any]] = []

_COMPASS_LABELS: Dict[str, Dict[str, str]] = {
    "N":  {"ru": "С",   "en": "N",  "es": "N",  "pt": "N",  "fr": "N",  "it": "N",  "de": "N",  "ar": "ش",      "tr": "K"},
    "NE": {"ru": "СВ",  "en": "NE", "es": "NE", "pt": "NE", "fr": "NE", "it": "NE", "de": "NO", "ar": "ش.شرق",  "tr": "KD"},
    "E":  {"ru": "В",   "en": "E",  "es": "E",  "pt": "L",  "fr": "E",  "it": "E",  "de": "O",  "ar": "شرق",    "tr": "D"},
    "SE": {"ru": "ЮВ",  "en": "SE", "es": "SE", "pt": "SE", "fr": "SE", "it": "SE", "de": "SO", "ar": "ج.شرق",  "tr": "GD"},
    "S":  {"ru": "Ю",   "en": "S",  "es": "S",  "pt": "S",  "fr": "S",  "it": "S",  "de": "S",  "ar": "ج",      "tr": "G"},
    "SW": {"ru": "ЮЗ",  "en": "SW", "es": "SO", "pt": "SO", "fr": "SO", "it": "SO", "de": "SW", "ar": "ج.غرب",  "tr": "GB"},
    "W":  {"ru": "З",   "en": "W",  "es": "O",  "pt": "O",  "fr": "O",  "it": "O",  "de": "W",  "ar": "غرب",    "tr": "B"},
    "NW": {"ru": "СЗ",  "en": "NW", "es": "NO", "pt": "NO", "fr": "NO", "it": "NO", "de": "NW", "ar": "ش.غرب",  "tr": "KB"},
}

_SIGN_NAMES_RU = {
    "Ari": "Овен", "Tau": "Телец", "Gem": "Близнецы", "Can": "Рак",
    "Leo": "Лев", "Vir": "Дева", "Lib": "Весы", "Sco": "Скорпион",
    "Sag": "Стрелец", "Cap": "Козерог", "Aqu": "Водолей", "Pis": "Рыбы",
}
_PLANET_RU = {
    "Sun": "Солнце", "Moon": "Луна", "Mercury": "Меркурий", "Venus": "Венера",
    "Mars": "Марс", "Jupiter": "Юпитер", "Saturn": "Сатурн", "Uranus": "Уран",
    "Neptune": "Нептун", "Pluto": "Плутон", "Juno": "Юнона", "Descendant": "DSC",
}
_SECTOR_TEXT: Dict[str, Dict[str, Dict[str, str]]] = {
    "venus": {
        "title": {
            "ru": "Венера — лёгкий контакт и симпатия",
            "en": "Venus — ease, charm & open contact",
            "es": "Venus — cercanía y simpatía", "pt": "Vênus — leveza e sintonia",
            "fr": "Vénus — douceur et affinité", "it": "Venere — leggerezza e simpatia",
            "de": "Venus — Leichtigkeit & Sympathie", "ar": "الزهرة — الألفة والانجذاب الهادئ",
            "tr": "Venüs — kolay iletişim ve çekim",
        },
        "hint": {
            "ru": "Направление открытого состояния: здесь проще выбирать кофейни, прогулки и красивые места для новых встреч.",
            "en": "An open-hearted direction: great for cafes, walks, and relaxed venues where conversations start naturally.",
        },
    },
    "dsc": {
        "title": {
            "ru": "DSC / Юнона — серьёзный союз и партнёрство",
            "en": "DSC / Juno — commitment & partnership",
            "es": "DSC / Juno — alianza y compromiso", "pt": "DSC / Juno — aliança e parceria",
            "fr": "DSC / Junon — union sérieuse", "it": "DSC / Giunone — alleanza e coppia",
            "de": "DSC / Juno — verbindliche Partnerschaft", "ar": "الهابط / جونو — الشراكة الجادة",
            "tr": "DSC / Juno — ciddi birliktelik",
        },
        "hint": {
            "ru": "Линия зрелого контакта: полезна для клубов по интересам, деловых встреч и пространств, где ищут партнёрство в долгую.",
            "en": "A mature partnership axis: suited for interest clubs, shared projects, and settings built around long-term connection.",
        },
    },
    "dsc_only": {
        "title": {
            "ru": "DSC — линия партнёрства",
            "en": "DSC — partnership line",
            "es": "DSC — línea de pareja", "pt": "DSC — linha de parceria",
            "fr": "DSC — ligne de partenariat", "it": "DSC — linea della coppia",
            "de": "DSC — Partnerschaftslinie", "ar": "الهابط — خط الشراكة",
            "tr": "DSC — ortaklık hattı",
        },
        "hint": {
            "ru": "Угловая ось 7-го дома: пространства для встреч тет-а-тет, деловых и личных знакомств.",
            "en": "The 7th house axis: ideal for one-on-one meetings, shared projects, and intentional partnerships.",
        },
    },
    "juno": {
        "title": {
            "ru": "Юнона — линия глубокого союза и брака",
            "en": "Juno — deep bond & marriage line",
            "es": "Juno — vínculo profundo y matrimonio", "pt": "Juno — vínculo profundo e casamento",
            "fr": "Junon — lien profond et mariage", "it": "Giunone — legame profondo e matrimonio",
            "de": "Juno — tiefe Bindung & Ehe", "ar": "جونو — الرابط العميق والزواج",
            "tr": "Juno — derin bağ ve evlilik hattı",
        },
        "hint": {
            "ru": "Сектор верности, серьёзных намерений и долгого союза.",
            "en": "A sector for loyalty, serious intentions, and long-term commitment.",
        },
    },
    "jupiter": {
        "title": {
            "ru": "Юпитер — расширение круга и новые компании",
            "en": "Jupiter — wider circles & social growth",
            "es": "Júpiter — nuevos círculos", "pt": "Júpiter — novos círculos",
            "fr": "Jupiter — élargissement du cercle", "it": "Giove — nuovi orizzonti sociali",
            "de": "Jupiter — größere Kreise & Chancen", "ar": "المشتري — توسّع الدائرة الاجتماعية",
            "tr": "Jüpiter — yeni çevreler ve fırsatlar",
        },
        "hint": {
            "ru": "Направление масштаба и оптимизма: конференции, обучение, спортивные сообщества и поездки.",
            "en": "An expansive social direction: workshops, conferences, sports communities, and travel routes.",
        },
    },
}

_ARCHETYPES: Dict[str, Dict[str, Any]] = {
    "fire": {
        "title": {
            "ru": "Импульс и прямое притяжение", "en": "Bold Spark & Direct Magnetism",
            "es": "Chispa directa", "pt": "Brilho direto", "fr": "Élan passionné",
            "it": "Slancio magnetico", "de": "Direkte Anziehung", "ar": "جاذبية مباشرة وحيوية", "tr": "Cesur ve Doğrudan Çekim",
        },
        "desc": {
            "ru": "Вы влюбляетесь через драйв, инициативу и ощущение жизни рядом с партнёром. Главное — не сжигать спокойную фазу ради эмоциональных качелей.",
            "en": "You bond through momentum, honesty, and shared energy. The key is not mistaking calm reliability for boredom.",
        },
    },
    "earth": {
        "title": {
            "ru": "Надёжный союз и опора", "en": "Steady Anchor & Real Trust",
            "es": "Ancla estable", "pt": "Base sólida", "fr": "Ancrage fiable",
            "it": "Ancora solida", "de": "Stabile Basis", "ar": "شراكة مستقرة وموثوقة", "tr": "Güvenilir ve Sağlam Bağ",
        },
        "desc": {
            "ru": "Для вас важны поступки, предсказуемость и общий быт, а не громкие обещания. При этом лёгкость и спонтанность помогают не превратить пару в график.",
            "en": "Actions, consistency, and shared reality matter more than grand promises. Keeping playfulness alive prevents routine from stiffening.",
        },
    },
    "air": {
        "title": {
            "ru": "Диалог, лёгкость и свобода ума", "en": "Mind Spark & Free Dialogue",
            "es": "Mente afín", "pt": "Sintonia mental", "fr": "Complicité d'esprit",
            "it": "Intesa mentale", "de": "Geistige Nähe", "ar": "انسجام فكري وحوار مفتوح", "tr": "Zihinsel Uyum ve Özgürlük",
        },
        "desc": {
            "ru": "Близость начинается с разговора, чувства юмора и уважения к личному пространству. Важно вовремя переводить интерес из переписки в реальное тепло.",
            "en": "Attraction starts with conversation, wit, and mutual breathing room. Remember to ground mental curiosity into real emotional presence.",
        },
    },
    "water": {
        "title": {
            "ru": "Глубина, эмпатия и тихий резонанс", "en": "Deep Empathy & Emotional Resonance",
            "es": "Resonancia emocional", "pt": "Ressonância emocional", "fr": "Profondeur sensible",
            "it": "Profondità empatica", "de": "Emotionale Tiefe", "ar": "عمق عاطفي وتعاطف صادق", "tr": "Derin Empati ve Duygusal Rezonans",
        },
        "desc": {
            "ru": "Вы тонко считываете настроение и ищете подлинную душевную связь. Ясные границы защищают вас от растворения в партнёре и тихих обид.",
            "en": "You sense unspoken moods and crave authentic closeness. Clear boundaries protect you from over-absorbing a partner's storms.",
        },
    },
}


def _load_partner_catalogs() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    global _PARTNER_TYPES, _PARTNER_PLACES
    if not _PARTNER_TYPES:
        p = CATALOG_DIR / "partner_types.json"
        if p.exists():
            _PARTNER_TYPES = json.loads(p.read_text(encoding="utf-8"))
    if not _PARTNER_PLACES:
        p = CATALOG_DIR / "partner_places.json"
        if p.exists():
            _PARTNER_PLACES = json.loads(p.read_text(encoding="utf-8"))
    return _PARTNER_TYPES, _PARTNER_PLACES


def _loc(mapping: Any, lang: str, fallback: str = "") -> str:
    if isinstance(mapping, dict):
        return str(mapping.get(lang) or mapping.get("en") or mapping.get("ru") or fallback)
    return str(mapping or fallback)


def _extract_sig_views(sig: Dict[str, Any]) -> Tuple[Dict[str, float], Dict[str, float], Dict[str, Any], Dict[str, int], List[Dict[str, Any]], Optional[str], Optional[int]]:
    has_time = bool(sig.get("has_birth_time"))
    el_dist = sig.get("elem_shares") or sig.get("elements") or {}
    mod_dist = sig.get("mod_shares") or sig.get("modalities") or {}
    planets = sig.get("planet_map") or sig.get("planets") or {}
    houses_map: Dict[str, int] = {}
    if isinstance(sig.get("planet_houses"), dict):
        houses_map = {k: int(v) for k, v in sig["planet_houses"].items() if v is not None}
    else:
        for k, v in planets.items():
            if isinstance(v, dict) and v.get("house") is not None:
                houses_map[k] = int(v["house"])
    aspects = sig.get("all_aspects") or sig.get("aspects") or []
    raw_r7 = (sig.get("house_rulers") or {}).get(7) if has_time else None
    ruler_7_planet = (sig.get("house_ruler_planets") or {}).get(7) if has_time else None
    if ruler_7_planet is None and isinstance(raw_r7, str):
        ruler_7_planet = raw_r7
    ruler_7_house = int(raw_r7) if (has_time and isinstance(raw_r7, int)) else (
        houses_map.get(ruler_7_planet) if (has_time and ruler_7_planet) else None
    )
    return el_dist, mod_dist, planets, houses_map, aspects, ruler_7_planet, ruler_7_house


def _score_two_contour(item: Dict[str, Any], sig: Dict[str, Any]) -> Tuple[float, float, float, float, List[str]]:
    """Returns (combined_raw, spark_pct, longterm_pct, anti_sig, reason_tags)."""
    weights = item.get("weights") or {}
    el_dist, mod_dist, planets, houses_map, aspects, _ruler_7_planet, ruler_7_house = _extract_sig_views(sig)
    has_time = bool(sig.get("has_birth_time"))

    spark_w = float((weights.get("spark_bias") or 0.5))
    long_w = 1.0 - spark_w

    el_score = sum(float(el_dist.get(k, 0.0)) * float(v) for k, v in (weights.get("elements") or {}).items())
    mod_score = sum(float(mod_dist.get(k, 0.0)) * float(v) for k, v in (weights.get("modalities") or {}).items())

    sign_score = 0.0
    tags: List[str] = []
    for pl, sign_map in (weights.get("planet_signs") or {}).items():
        p_sign = (planets.get(pl) or {}).get("sign")
        if p_sign and p_sign in sign_map:
            bonus = float(sign_map[p_sign])
            sign_score += bonus
            if bonus >= 0.65:
                tags.append(f"{_PLANET_RU.get(pl, pl)} ({_SIGN_NAMES_RU.get(p_sign, p_sign)})")

    house_score = 0.0
    if has_time:
        w_houses = weights.get("houses") or {}
        for pl in ("Venus", "Mars", "Moon", "Sun"):
            h = houses_map.get(pl)
            if h is not None and str(h) in w_houses:
                house_score += float(w_houses[str(h)]) * 0.45
        if ruler_7_house is not None and str(ruler_7_house) in w_houses:
            house_score += float(w_houses[str(ruler_7_house)]) * 0.75
            tags.append(f"Упр. 7 в {ruler_7_house}-м доме")

    # Aspect signals (spark: Venus/Mars/Pluto/Uranus; longterm: Moon/Saturn/Venus/Jupiter)
    asp_spark = 0.0
    asp_long = 0.0
    for a in aspects:
        pair = {a.get("p1"), a.get("p2")}
        atype = a.get("aspect")
        if pair == {"Venus", "Mars"}:
            asp_spark += 0.16 if atype in ("conjunction", "trine", "sextile") else 0.12
        if "Pluto" in pair and pair & {"Venus", "Mars"}:
            asp_spark += 0.15
        if "Uranus" in pair and pair & {"Venus", "Mars"}:
            asp_spark += 0.12
        if "Saturn" in pair and pair & {"Moon", "Venus", "Sun"}:
            asp_long += 0.14 if atype in ("trine", "sextile", "conjunction") else 0.05
        if "Jupiter" in pair and pair & {"Venus", "Moon", "Sun"}:
            asp_long += 0.14
        if pair == {"Moon", "Venus"}:
            asp_long += 0.15

    # Element-derived intrinsic spark (fire+air) vs longterm (earth+water)
    user_spark_nat = float(el_dist.get("fire", 0.0)) + float(el_dist.get("air", 0.0))
    user_long_nat = float(el_dist.get("earth", 0.0)) + float(el_dist.get("water", 0.0))

    raw_base = (el_score * 0.42) + (mod_score * 0.20) + (sign_score * 0.22) + (house_score * 0.28)
    spark_raw = (raw_base * 0.65) + (spark_w * user_spark_nat * 0.55) + asp_spark
    long_raw = (raw_base * 0.65) + (long_w * user_long_nat * 0.55) + asp_long

    # Explicit penalties (used strongly for anti_sig)
    penalty = 0.0
    pen_els = weights.get("penalty_elements") or {}
    for el, pv in pen_els.items():
        penalty += float(el_dist.get(el, 0.0)) * float(pv)

    combined = raw_base + (spark_raw * 0.35 + long_raw * 0.35) - (penalty * 0.55)
    anti_sig = raw_base - (penalty * 1.15) - abs(spark_w - user_spark_nat) * 0.35

    spark_pct = max(25, min(98, int(round(38 + spark_raw * 52))))
    long_pct = max(25, min(98, int(round(38 + long_raw * 52))))
    return round(combined, 5), spark_pct, long_pct, round(anti_sig, 5), tags[:3]


def _pick_diverse_top5_and_anti3(
    rows: List[Tuple[float, float, float, float, List[str], Dict[str, Any]]],
    lang: str,
    is_place: bool = False,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    sorted_best = sorted(rows, key=lambda r: (-r[0], str(r[5].get("id") or "")))
    top: List[Tuple[float, float, float, float, List[str], Dict[str, Any]]] = []
    sg_counts: Dict[str, int] = {}

    # Pass 1: strict max 1 per subgroup in Top-2, max 2 in Top-5
    for r in sorted_best:
        if len(top) >= 5:
            break
        sg = str(r[5].get("subgroup") or "general")
        if len(top) < 2 and sg_counts.get(sg, 0) >= 1:
            continue
        if sg_counts.get(sg, 0) >= 2:
            continue
        top.append(r)
        sg_counts[sg] = sg_counts.get(sg, 0) + 1

    if len(top) < 5:
        used = {r[5].get("id") for r in top}
        for r in sorted_best:
            if len(top) >= 5:
                break
            if r[5].get("id") not in used:
                top.append(r)
                used.add(r[5].get("id"))

    top_ids = {r[5].get("id") for r in top}
    anti_pool = [r for r in rows if r[5].get("id") not in top_ids]
    anti_sorted = sorted(anti_pool, key=lambda r: (r[3], str(r[5].get("id") or "")))
    anti = anti_sorted[:3]

    # Smooth display match_percent across Top-5 (72..96%) and Anti-3 (24..48%)
    raw_vals = [r[0] for r in top] or [0.5]
    rmn, rmx = min(raw_vals), max(raw_vals)
    rspan = max(rmx - rmn, 0.08)

    def _serialize(r, rank: int, is_anti: bool) -> Dict[str, Any]:
        combined, sp_pct, lg_pct, anti_sig, tags = r[0], r[1], r[2], r[3], r[4]
        it = r[5]
        if is_anti:
            pct = max(18, min(46, int(round(22 + (rank - 1) * 9 + max(0.0, anti_sig) * 14))))
        else:
            pct = max(72, min(97, int(round(76 + ((combined - rmn) / rspan) * 19 - (rank - 1) * 1.2))))

        contour = "balance"
        diff = sp_pct - lg_pct
        if diff >= 10:
            contour = "spark_first"
        elif diff <= -10:
            contour = "longterm_anchor"

        contour_labels = {
            "balance": {"ru": "Баланс: искра + быт", "en": "Balanced: spark + life", "tr": "Denge: kıvılcım + uyum"},
            "spark_first": {"ru": "Сильная искра на старте", "en": "High initial spark", "tr": "İlk kıvılcım güçlü"},
            "longterm_anchor": {"ru": "Опора в долгую", "en": "Long-term anchor", "tr": "Uzun vadeli güven"},
        }

        out: Dict[str, Any] = {
            "id": it.get("id"),
            "rank": rank,
            "subgroup": it.get("subgroup"),
            "icon_key": it.get("icon_key", "heart"),
            "name": _loc(it.get("name_i18n"), lang, it.get("id", "")),
            "short_hook": _loc(it.get("short_hook_i18n"), lang),
            "why": _loc(it.get("why_not_i18n" if is_anti else "why_fits_i18n"), lang),
            "match_percent": pct,
            "spark_score": int(sp_pct),
            "longterm_score": int(lg_pct),
            "astro_basis": tags,
        }
        if not is_place:
            out["contour"] = contour
            out["contour_label"] = _loc(contour_labels[contour], lang)
        return out

    return (
        [_serialize(r, i + 1, False) for i, r in enumerate(top)],
        [_serialize(r, i + 1, True) for i, r in enumerate(anti)],
    )


def _extract_relationship_blockers(sig: Dict[str, Any], lang: str) -> List[Dict[str, Any]]:
    blockers: List[Dict[str, Any]] = []
    el_dist, _mod_dist, planets, h_map, aspects, _r7p, _r7h = _extract_sig_views(sig)
    has_time = bool(sig.get("has_birth_time"))
    is_ru = lang == "ru"

    def _has_hard(p1: str, p2: str) -> Optional[Dict[str, Any]]:
        for a in aspects:
            if {a.get("p1"), a.get("p2")} == {p1, p2} and a.get("aspect") in ("square", "opposition"):
                return a
        return None

    # 1. Venus/Moon □/☍ Saturn -> fear of rejection / cold start
    sat_asp = _has_hard("Venus", "Saturn") or _has_hard("Moon", "Saturn")
    if sat_asp:
        p_label = f"{_PLANET_RU.get(sat_asp['p1'], sat_asp['p1'])} – {_PLANET_RU.get(sat_asp['p2'], sat_asp['p2'])}"
        blockers.append({
            "id": "saturn_cold_guard",
            "aspect": p_label,
            "orb": round(float(sat_asp.get("orb", 0.0)), 1),
            "title": "Страх отвержения и закрытость на старте" if is_ru else "Fear of rejection & guarded start",
            "pattern": (
                "Вы можете казаться сдержаннее, чем чувствуете на самом деле, и откладывать первый шаг из-за высокой внутренней планки."
                if is_ru
                else "You may come across cooler than you feel inside and hold back early warmth to avoid disappointment."
            ),
            "practice": (
                "Договоритесь с собой давать 2 спокойные встречи до выводов и обозначать симпатию простым действием."
                if is_ru
                else "Give new connections two calm low-stakes meetings before judging, and show interest through one clear small step."
            ),
            "tool_link": f"/{lang}/tests?aspect=venus_saturn_square",
            "tool_label": "Тесты аспектов" if is_ru else "Aspect Tests",
        })

    # 2. Moon/Venus □/☍ Pluto -> hypercontrol & loyalty tests
    plu_asp = _has_hard("Venus", "Pluto") or _has_hard("Moon", "Pluto")
    if plu_asp:
        p_label = f"{_PLANET_RU.get(plu_asp['p1'], plu_asp['p1'])} – {_PLANET_RU.get(plu_asp['p2'], plu_asp['p2'])}"
        blockers.append({
            "id": "pluto_hypercontrol",
            "aspect": p_label,
            "orb": round(float(plu_asp.get("orb", 0.0)), 1),
            "title": "Гиперконтроль и проверки на прочность" if is_ru else "Hyper-control & emotional tests",
            "pattern": (
                "В близости может включаться режим «всё или ничего» и желание заранее просчитать, не предаст ли человек."
                if is_ru
                else "Closeness can trigger all-or-nothing intensity and quiet urges to test whether a partner is truly safe."
            ),
            "practice": (
                "Заменяйте молчаливые проверки прямой просьбой: назовите, что сейчас важно, вместо угадывания намерений."
                if is_ru
                else "Swap silent tests for one direct request — state what reassures you instead of trying to mind-read."
            ),
            "tool_link": f"/{lang}/simulator?scenario=control_trust&source=partner",
            "tool_label": "Тренажёр конфликтов" if is_ru else "Conflict Simulator",
        })

    # 3. Uranus in 7th or hard to Venus -> flight from closeness
    ura_asp = _has_hard("Venus", "Uranus") or _has_hard("Moon", "Uranus")
    ura_in_7 = has_time and h_map.get("Uranus") == 7
    if ura_asp or ura_in_7:
        blockers.append({
            "id": "uranus_distance",
            "aspect": "Уран в 7-м доме" if (ura_in_7 and is_ru) else ("Uranus in 7th" if ura_in_7 else "Венера – Уран" if is_ru else "Venus – Uranus"),
            "orb": round(float(ura_asp.get("orb", 0.0)), 1) if ura_asp else 0.0,
            "title": "Резкое желание дистанции при сближении" if is_ru else "Sudden urge for distance when close",
            "pattern": (
                "Как только отношения становятся предсказуемыми или появляются рамки, включается импульс отдалиться ради свободы."
                if is_ru
                else "Once a bond feels predictable or structured, an instinct to pull away can kick in to protect autonomy."
            ),
            "practice": (
                "Сразу проговаривайте личные окна отдыха (1–2 вечера для себя в неделю) — тогда не придётся рвать контакт целиком."
                if is_ru
                else "Negotiate personal recharge windows early so freedom lives inside the relationship rather than outside it."
            ),
            "tool_link": f"/{lang}/simulator?scenario=distance_autonomy&source=partner",
            "tool_label": "Тренажёр конфликтов" if is_ru else "Conflict Simulator",
        })

    # 4. Fire or Air deficit -> low initiative / heavy start
    if (float(el_dist.get("fire", 0.0)) + float(el_dist.get("air", 0.0))) < 0.34:
        blockers.append({
            "id": "low_fire_air_initiative",
            "aspect": "Дефицит Огня / Воздуха" if is_ru else "Low Fire / Air balance",
            "orb": 0.0,
            "title": "Нехватка лёгкости и инициативы в первом контакте" if is_ru else "Low spark & ease in starting contact",
            "pattern": (
                "Перекос в Землю/Воду делает старт знакомства тяжёлым: трудно просто пофлиртовать без мысли «а точно ли это на всю жизнь»."
                if is_ru
                else "Strong Earth/Water weight makes early dating feel too heavy before trust is even built."
            ),
            "practice": (
                "Ставьте себе мини-цель не «найти партнёра», а «завести 2 лёгких разговора без ожиданий» в новой среде."
                if is_ru
                else "Aim for two light, zero-expectation conversations in a new setting instead of evaluating lifetime fit on day one."
            ),
            "tool_link": f"/{lang}/tests?planet=mars",
            "tool_label": "Тесты аспектов" if is_ru else "Aspect Tests",
        })

    # Fallback if chart is super harmonious so UI always shows 2 concrete reflection points
    if len(blockers) < 2:
        venus_sign = (planets.get("Venus") or {}).get("sign", "")
        blockers.append({
            "id": "expectations_clarity",
            "aspect": f"Венера ({_SIGN_NAMES_RU.get(venus_sign, venus_sign)})" if is_ru else f"Venus ({venus_sign})",
            "orb": 0.0,
            "title": "Несовпадение темпа сближения" if is_ru else "Mismatched pacing in early dating",
            "pattern": (
                "Даже при гармоничных аспектах пары распадаются на старте, когда один ждёт ясности сразу, а другой присматривается месяцами."
                if is_ru
                else "Even harmonious charts stall early when one person seeks clarity fast while the other warms up slowly."
            ),
            "practice": (
                "К 3–4 встрече спокойно сверьте ожидания по формату и ритму общения — это экономит месяцы."
                if is_ru
                else "By date three or four, gently align on pace and expectations — it saves months of guesswork."
            ),
            "tool_link": f"/{lang}/me/synastry",
            "tool_label": "Проверить в Синастрии" if is_ru else "Check in Synastry",
        })

    return blockers[:3]


def calculate_partner_match(
    *,
    sig: Dict[str, Any],
    lang: str,
    birth_date: str,
    birth_time: Optional[str],
    has_birth_time: bool,
    lat: float,
    lon: float,
    tz: Optional[str],
    tz_offset: Optional[float],
    house_system: Optional[str],
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    clean_lang = lang if lang in SUPPORTED_LANGS else "en"
    is_ru = clean_lang == "ru"

    types_cat, places_cat = _load_partner_catalogs()
    type_rows = [(*_score_two_contour(it, sig), it) for it in types_cat]
    place_rows = [(*_score_two_contour(it, sig), it) for it in places_cat]

    partner_top5, partner_anti3 = _pick_diverse_top5_and_anti3(type_rows, clean_lang, is_place=False)
    places_top5, places_anti3 = _pick_diverse_top5_and_anti3(place_rows, clean_lang, is_place=True)

    # Archetype & Choice Trap detection
    el_dist, mod_dist, _planets, _houses_map, _aspects, ruler_7_planet, ruler_7_house = _extract_sig_views(sig)
    dominant_el = max(el_dist, key=lambda k: float(el_dist.get(k, 0.0))) if el_dist else "earth"
    arch_raw = _ARCHETYPES.get(dominant_el, _ARCHETYPES["earth"])

    avg_spark = sum(x["spark_score"] for x in partner_top5) / max(1, len(partner_top5))
    avg_long = sum(x["longterm_score"] for x in partner_top5) / max(1, len(partner_top5))
    spark_gap = abs(avg_spark - avg_long)
    choice_trap = None
    if spark_gap >= 9.0 or (
        len(partner_top5) >= 2 and partner_top5[0].get("contour") != partner_top5[1].get("contour")
    ):
        leader_side = "spark" if avg_spark > avg_long else "longterm"
        choice_trap = {
            "active": True,
            "spark_avg": int(round(avg_spark)),
            "longterm_avg": int(round(avg_long)),
            "gap": int(round(spark_gap)),
            "leader": leader_side,
            "title": "Ловушка выбора: искра vs. спокойный быт" if is_ru else "Choice trap: spark vs. steady comfort",
            "message": (
                "В вашей карте заметно расходятся профили яркого притяжения и долгого комфорта: тянуть может к одним, а спокойно жить и договариваться — с другими."
                if is_ru
                else "Your chart splits between high-voltage attraction and steady day-to-day comfort — chemistry may pull you toward one type while peace thrives with another."
            ),
        }

    # Local Space romantic sectors (Venus, Juno/DSC, Jupiter + intensity companions ±4°)
    local_space_sectors: List[Dict[str, Any]] = []
    try:
        geo = GeoAstroEngine()
        inp = BirthInput(
            name="PartnerMatch",
            date=birth_date,
            time=(birth_time or "12:00").strip() or "12:00",
            lat=float(lat),
            lon=float(lon),
            tz=str(tz or "UTC"),
            utc_offset_override=tz_offset,
            house_system=house_system or "P",
        )
        raw_sectors = geo.get_romantic_local_space_azimuths(
            inp,
            ruler_7_planet=ruler_7_planet,
            include_angles=has_birth_time,
            companion_orb_deg=4.0,
        )
        for s in raw_sectors:
            sk = s["key"]
            c_dir = s["compass_dir"]
            meta_txt = _SECTOR_TEXT.get(sk, _SECTOR_TEXT["venus"])
            comp = s.get("intensity_companion")
            comp_note = None
            if comp:
                cp = comp["planet"]
                cp_label = _PLANET_RU.get(cp, cp) if is_ru else cp
                comp_note = (
                    f"Рядом линия высокой интенсивности ({cp_label}, Δ {comp['delta_deg']}°): сильное притяжение, требующее зрелых границ."
                    if is_ru
                    else f"High-intensity companion nearby ({cp_label}, Δ {comp['delta_deg']}°): magnetic pull that rewards mature boundaries."
                )
            local_space_sectors.append({
                **s,
                "compass_label": _loc(_COMPASS_LABELS.get(c_dir, {}), clean_lang, c_dir),
                "title": _loc(meta_txt["title"], clean_lang),
                "hint": _loc(meta_txt["hint"], clean_lang),
                "intensity_note": comp_note,
            })
    except Exception:
        logger.exception("Failed to compute romantic local space sectors")
        local_space_sectors = []

    highlight_list: List[str] = []
    for s in local_space_sectors:
        for hk in s.get("highlight_keys") or []:
            if hk not in highlight_list:
                highlight_list.append(hk)

    relationship_blockers = _extract_relationship_blockers(sig, clean_lang)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    return {
        "algo_version": "match_v7.2",
        "topic": "partner",
        "lang": clean_lang,
        "has_birth_time": has_birth_time,
        "chart_mode": "full" if has_birth_time else "cosmogram",
        "elapsed_ms": elapsed_ms,
        "dominant_element": dominant_el,
        "relationship_archetype": {
            "element": dominant_el,
            "title": _loc(arch_raw["title"], clean_lang),
            "description": _loc(arch_raw["desc"], clean_lang),
        },
        "choice_trap": choice_trap,
        "top_matches": partner_top5,
        "anti_matches": partner_anti3,
        "places_top": places_top5,
        "places_anti": places_anti3,
        "local_space_sectors": local_space_sectors,
        "local_space_highlight": ",".join(highlight_list or ["venus", "juno", "jupiter"]),
        "local_space_note": (
            None
            if has_birth_time
            else (
                "Укажите время рождения для расчёта линии брака (DSC) и управителя 7-го дома."
                if is_ru
                else "Add your birth time to unlock the DSC partnership line and 7th house ruler."
            )
        ),
        "relationship_blockers": relationship_blockers,
        "astro_summary": {
            "elements": el_dist,
            "modalities": mod_dist,
            "ruler_7": ruler_7_planet,
            "ruler_7_house": ruler_7_house,
        },
    }
