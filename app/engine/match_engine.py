from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from app.engine.analyzers.house_system_router import determine_house_system
from app.engine.calculators.progression_calc import CORE_PLANETS, MAJOR_ASPECT_ANGLES, _build_swe_chart
from app.engine.core.constants import SIGN_RULERS_BY_ID, SIGNS_SHORT
from app.engine.core.models import BirthInput, sanitize_house_system
from app.engine.core.utils import compute_tz_metadata, get_utc_jd_from_input, norm_date
from app.engine.match_growth import extract_career_blockers
from app.engine.partner_match import calculate_partner_match
from app.engine.star_twins import find_star_matches

MATCH_ALGO_VERSION = "match_v7.2"
SUPPORTED_TOPICS = ("career", "education", "sport", "pets", "partner")
SUPPORTED_LANGS = ("ru", "en", "es", "pt", "fr", "it", "de", "ar", "tr")

CATALOG_DIR = Path(__file__).resolve().parent.parent / "data" / "match_catalogs"

SIGN_TO_ELEMENT: Dict[str, str] = {
    "Ari": "fire", "Leo": "fire", "Sag": "fire",
    "Tau": "earth", "Vir": "earth", "Cap": "earth",
    "Gem": "air", "Lib": "air", "Aqu": "air",
    "Can": "water", "Sco": "water", "Pis": "water",
}

SIGN_TO_MODALITY: Dict[str, str] = {
    "Ari": "cardinal", "Can": "cardinal", "Lib": "cardinal", "Cap": "cardinal",
    "Tau": "fixed", "Leo": "fixed", "Sco": "fixed", "Aqu": "fixed",
    "Gem": "mutable", "Vir": "mutable", "Sag": "mutable", "Pis": "mutable",
}

PLANET_BASE_WEIGHTS: Dict[str, float] = {
    "Sun": 2.2,
    "Moon": 2.1,
    "Mercury": 1.45,
    "Venus": 1.45,
    "Mars": 1.5,
    "Jupiter": 1.05,
    "Saturn": 1.05,
    "Uranus": 0.75,
    "Neptune": 0.75,
    "Pluto": 0.75,
}

PERSONAL_SOCIAL_PLANETS = frozenset({"Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"})
OUTER_PLANETS = frozenset({"Uranus", "Neptune", "Pluto"})

MODERN_RULERS: Dict[str, str] = {
    "Ari": "Mars", "Tau": "Venus", "Gem": "Mercury", "Can": "Moon",
    "Leo": "Sun", "Vir": "Mercury", "Lib": "Venus", "Sco": "Pluto",
    "Sag": "Jupiter", "Cap": "Saturn", "Aqu": "Uranus", "Pis": "Neptune",
}

TRAD_RULERS: Dict[str, str] = {
    "Ari": "Mars", "Tau": "Venus", "Gem": "Mercury", "Can": "Moon",
    "Leo": "Sun", "Vir": "Mercury", "Lib": "Venus", "Sco": "Mars",
    "Sag": "Jupiter", "Cap": "Saturn", "Aqu": "Saturn", "Pis": "Jupiter",
}

# Matches PLANET_DIGNITIES in astroConstants.ts (personal & social planets only)
PERSONAL_DIGNITIES: Dict[str, Dict[str, frozenset]] = {
    "Sun": {"domicile": frozenset({"Leo"}), "exaltation": frozenset({"Ari"})},
    "Moon": {"domicile": frozenset({"Can"}), "exaltation": frozenset({"Tau"})},
    "Mercury": {"domicile": frozenset({"Gem", "Vir"}), "exaltation": frozenset({"Vir"})},
    "Venus": {"domicile": frozenset({"Tau", "Lib"}), "exaltation": frozenset({"Pis"})},
    "Mars": {"domicile": frozenset({"Ari", "Sco"}), "exaltation": frozenset({"Cap"})},
    "Jupiter": {"domicile": frozenset({"Sag", "Pis"}), "exaltation": frozenset({"Can"})},
    "Saturn": {"domicile": frozenset({"Cap", "Aqu"}), "exaltation": frozenset({"Lib"})},
}

VOCATION_LINK_PAIRS: Tuple[Tuple[int, int], ...] = (
    (2, 6), (2, 10), (6, 10),
    (10, 3), (10, 5), (10, 7), (10, 8), (10, 9), (10, 11), (10, 12),
    (6, 3), (6, 12), (2, 8),
    (4, 5), (2, 5), (4, 10), (4, 8), (6, 7), (6, 8), (6, 9), (6, 11),
    (1, 5), (1, 6), (1, 8), (2, 4), (2, 7), (4, 6),
)

TOPIC_KEY_PLANET: Dict[str, str] = {
    "career": "Saturn",
    "education": "Mercury",
    "sport": "Mars",
    "pets": "Moon",
}

SIGN_LABELS: Dict[str, Dict[str, str]] = {
    "Ari": {"ru": "Овен", "en": "Aries", "es": "Aries", "pt": "Áries", "fr": "Bélier", "it": "Ariete", "de": "Widder", "ar": "الحمل", "tr": "Koç"},
    "Tau": {"ru": "Телец", "en": "Taurus", "es": "Tauro", "pt": "Touro", "fr": "Taureau", "it": "Toro", "de": "Stier", "ar": "الثور", "tr": "Boğa"},
    "Gem": {"ru": "Близнецы", "en": "Gemini", "es": "Géminis", "pt": "Gêmeos", "fr": "Gémeaux", "it": "Gemelli", "de": "Zwillinge", "ar": "الجوزاء", "tr": "İkizler"},
    "Can": {"ru": "Рак", "en": "Cancer", "es": "Cáncer", "pt": "Câncer", "fr": "Cancer", "it": "Cancro", "de": "Krebs", "ar": "السرطان", "tr": "Yengeç"},
    "Leo": {"ru": "Лев", "en": "Leo", "es": "Leo", "pt": "Leão", "fr": "Lion", "it": "Leone", "de": "Löwe", "ar": "الأسد", "tr": "Aslan"},
    "Vir": {"ru": "Дева", "en": "Virgo", "es": "Virgo", "pt": "Virgem", "fr": "Vierge", "it": "Vergine", "de": "Jungfrau", "ar": "العذراء", "tr": "Başak"},
    "Lib": {"ru": "Весы", "en": "Libra", "es": "Libra", "pt": "Libra", "fr": "Balance", "it": "Bilancia", "de": "Waage", "ar": "الميزان", "tr": "Terazi"},
    "Sco": {"ru": "Скорпион", "en": "Scorpio", "es": "Escorpio", "pt": "Escorpião", "fr": "Scorpion", "it": "Scorpione", "de": "Skorpion", "ar": "العقرب", "tr": "Akrep"},
    "Sag": {"ru": "Стрелец", "en": "Sagittarius", "es": "Sagitario", "pt": "Sagitário", "fr": "Sagittaire", "it": "Sagittario", "de": "Schütze", "ar": "القوس", "tr": "Yay"},
    "Cap": {"ru": "Козерог", "en": "Capricorn", "es": "Capricornio", "pt": "Capricórnio", "fr": "Capricorne", "it": "Capricorno", "de": "Steinbock", "ar": "الجدي", "tr": "Oğlak"},
    "Aqu": {"ru": "Водолей", "en": "Aquarius", "es": "Acuario", "pt": "Aquário", "fr": "Verseau", "it": "Acquario", "de": "Wassermann", "ar": "الدلو", "tr": "Kova"},
    "Pis": {"ru": "Рыбы", "en": "Pisces", "es": "Piscis", "pt": "Peixes", "fr": "Poissons", "it": "Pesci", "de": "Fische", "ar": "الحوت", "tr": "Balık"},
}

PLANET_LABELS: Dict[str, Dict[str, str]] = {
    "Sun": {"ru": "Солнце", "en": "Sun", "es": "Sol", "pt": "Sol", "fr": "Soleil", "it": "Sole", "de": "Sonne", "ar": "الشمس", "tr": "Güneş"},
    "Moon": {"ru": "Луна", "en": "Moon", "es": "Luna", "pt": "Lua", "fr": "Lune", "it": "Luna", "de": "Mond", "ar": "القمر", "tr": "Ay"},
    "Mercury": {"ru": "Меркурий", "en": "Mercury", "es": "Mercurio", "pt": "Mercúrio", "fr": "Mercure", "it": "Mercurio", "de": "Merkur", "ar": "عطارد", "tr": "Merkür"},
    "Venus": {"ru": "Венера", "en": "Venus", "es": "Venus", "pt": "Vênus", "fr": "Vénus", "it": "Venere", "de": "Venus", "ar": "الزهرة", "tr": "Venüs"},
    "Mars": {"ru": "Марс", "en": "Mars", "es": "Marte", "pt": "Marte", "fr": "Mars", "it": "Marte", "de": "Mars", "ar": "المريخ", "tr": "Mars"},
    "Jupiter": {"ru": "Юпитер", "en": "Jupiter", "es": "Júpiter", "pt": "Júpiter", "fr": "Jupiter", "it": "Giove", "de": "Jupiter", "ar": "المشتري", "tr": "Jüpiter"},
    "Saturn": {"ru": "Сатурн", "en": "Saturn", "es": "Saturno", "pt": "Saturno", "fr": "Saturne", "it": "Saturno", "de": "Saturn", "ar": "زحل", "tr": "Satürn"},
    "Uranus": {"ru": "Уран", "en": "Uranus", "es": "Urano", "pt": "Urano", "fr": "Uranus", "it": "Urano", "de": "Uranus", "ar": "أورانوس", "tr": "Uranüs"},
    "Neptune": {"ru": "Нептун", "en": "Neptune", "es": "Neptuno", "pt": "Netuno", "fr": "Neptune", "it": "Nettuno", "de": "Neptun", "ar": "نبتون", "tr": "Neptün"},
    "Pluto": {"ru": "Плутон", "en": "Pluto", "es": "Plutón", "pt": "Plutão", "fr": "Pluton", "it": "Plutone", "de": "Pluto", "ar": "بلوتو", "tr": "Plüton"},
    "Ascendant": {"ru": "Асцендент", "en": "Ascendant", "es": "Ascendente", "pt": "Ascendente", "fr": "Ascendant", "it": "Ascendente", "de": "Aszendent", "ar": "الطالع", "tr": "Yükselen"},
    "Medium_Coeli": {"ru": "MC (Середина Неба)", "en": "Midheaven (MC)", "es": "Medio Cielo (MC)", "pt": "Meio do Céu (MC)", "fr": "Milieu du Ciel (MC)", "it": "Medio Cielo (MC)", "de": "Himmelsmitte (MC)", "ar": "وسط السماء (MC)", "tr": "Tepe Noktası (MC)"},
}

ELEMENT_LABELS: Dict[str, Dict[str, str]] = {
    "fire": {"ru": "Огонь", "en": "Fire", "es": "Fuego", "pt": "Fogo", "fr": "Feu", "it": "Fuoco", "de": "Feuer", "ar": "النار", "tr": "Ateş"},
    "earth": {"ru": "Земля", "en": "Earth", "es": "Tierra", "pt": "Terra", "fr": "Terre", "it": "Terra", "de": "Erde", "ar": "الأرض", "tr": "Toprak"},
    "air": {"ru": "Воздух", "en": "Air", "es": "Aire", "pt": "Ar", "fr": "Air", "it": "Aria", "de": "Luft", "ar": "الهواء", "tr": "Hava"},
    "water": {"ru": "Вода", "en": "Water", "es": "Agua", "pt": "Água", "fr": "Eau", "it": "Acqua", "de": "Wasser", "ar": "الماء", "tr": "Su"},
}

MODALITY_LABELS: Dict[str, Dict[str, str]] = {
    "cardinal": {"ru": "Кардинальный крест", "en": "Cardinal modality", "es": "Modalidad cardinal", "pt": "Modalidade cardinal", "fr": "Mode cardinal", "it": "Modalità cardinale", "de": "Kardinales Prinzip", "ar": "الطابع القيادي", "tr": "Öncü nitelik"},
    "fixed": {"ru": "Фиксированный крест", "en": "Fixed modality", "es": "Modalidad fija", "pt": "Modalidade fixa", "fr": "Mode fixe", "it": "Modalità fissa", "de": "Fixes Prinzip", "ar": "الطابع الثابت", "tr": "Sabit nitelik"},
    "mutable": {"ru": "Мутабельный крест", "en": "Mutable modality", "es": "Modalidad mutable", "pt": "Modalidade mutável", "fr": "Mode mutable", "it": "Modalità mutevole", "de": "Bewegliches Prinzip", "ar": "الطابع المتغير", "tr": "Değişken nitelik"},
}

ELEMENT_DETAILS_I18N: Dict[str, Dict[str, str]] = {
    "fire": {
        "ru": "Импульс к инициативе, личной проявленности и росту через смелые шаги и азарт задачи.",
        "en": "Fuelled by bold initiative, direct action, visible ownership, and creative momentum.",
        "es": "Te impulsa la iniciativa directa, la autonomía y los retos con ritmo ágil.",
        "pt": "Movido por iniciativa direta, coragem prática e ritmo dinâmico de conquista.",
        "fr": "Porté par l’initiative directe, l’élan créatif et le goût du défi concret.",
        "it": "Spinto da iniziativa diretta, coraggio creativo e ritmo dinamico.",
        "de": "Angetrieben von Eigeninitiative, Tatkraft und sichtbarer Gestaltung.",
        "ar": "يدفعك الشغف بالمبادرة المباشرة والجرأة الإبداعية والإنجاز السريع.",
        "tr": "Cesur inisiyatif, doğrudan aksiyon ve görünür liderlik enerjisi öne çıkar.",
    },
    "earth": {
        "ru": "Опора на измеримый результат, систему, качество процесса и устойчивое созидание вдолгую.",
        "en": "Grounded in tangible outcomes, structured execution, craft quality, and durable systems.",
        "es": "Apoyado en resultados medibles, método, calidad real y construcción sostenida.",
        "pt": "Apoiado em resultados concretos, método sólido, qualidade prática e constância.",
        "fr": "Ancré dans le concret, la méthode durable, la qualité d’exécution et la maîtrise.",
        "it": "Radicato in risultati concreti, metodo solido, qualità tecnica e continuità.",
        "de": "Verankert in messbaren Ergebnissen, Struktur, Handwerksqualität und langem Atem.",
        "ar": "يرتكز على النتائج الملموسة والمنهجية المنظمة والجودة العملية المستدامة.",
        "tr": "Somut sonuçlar, sistemli ilerleme, kalite ve uzun vadeli inşa gücü öne çıkar.",
    },
    "air": {
        "ru": "Сила в связях, скорости обмена идеями, концепциях, продуктовом мышлении и коммуникации.",
        "en": "Thrives on pattern synthesis, rapid communication, strategic networking, and product logic.",
        "es": "Destaca en ideas rápidas, comunicación estratégica, redes de contacto y análisis.",
        "pt": "Brilha em síntese de ideias, comunicação ágil, conexões e lógica estratégica.",
        "fr": "Excellant dans la synthèse d’idées, les échanges vifs, le réseau et l’analyse.",
        "it": "Eccelle nella sintesi concettuale, comunicazione agile, relazioni e strategia.",
        "de": "Stark in Ideenaustausch, schneller Analyse, Vernetzung und klarer Kommunikation.",
        "ar": "يتميز بسرعة ربط الأفكار والتواصل الاستراتيجي وبناء الشبكات والمنطق التحليلي.",
        "tr": "Fikir sentezi, hızlı iletişim, stratejik ağlar ve analitik akış gücünü besler.",
    },
    "water": {
        "ru": "Глубокая интуиция, считывание людей и скрытых мотивов, эмпатия и работа со смыслом.",
        "en": "Guided by sharp emotional intuition, human insight, subtle timing, and deep meaning.",
        "es": "Guiado por intuición profunda, lectura emocional fina y sentido humano genuino.",
        "pt": "Guiado por intuição aguda, leitura humana profunda, empatia e propósito real.",
        "fr": "Guidé par une intuition fine, l’écoute humaine profonde et le sens des ambiances.",
        "it": "Guidato da intuito sottile, lettura emotiva profonda, empatia e significato.",
        "de": "Geleitet von tiefem Gespür, Menschenkenntnis, Empathie und innerer Stimmigkeit.",
        "ar": "يسترشد بحدس عميق وقراءة دقيقة للمشاعر والدوافع والعمل ذي المعنى.",
        "tr": "Keskin duygusal sezgi, insan okuma becerisi, empati ve derin anlam arayışı yön verir.",
    },
}

TOPIC_ELEMENT_DETAILS_I18N: Dict[str, Dict[str, Dict[str, str]]] = {
    "sport": {
        "fire": {
            "ru": "Сила в мощном стартовом рывке, быстром разогреве, соревновательном азарте и высокой интенсивности нагрузки.",
            "en": "Driven by explosive starts, rapid warm-ups, competitive fire, and high-intensity exertion.",
            "es": "Impulsado por arrancadas explosivas, calentamiento rápido, empuje competitivo e intensidad alta.",
            "pt": "Movido por arranques explosivos, aquecimento rápido, garra competitiva e alta intensidade.",
            "fr": "Porté par des départs explosifs, un échauffement rapide, l’esprit de défi et la haute intensité.",
            "it": "Spinto da partenze esplosive, riscaldamento rapido, carica agonistica e alta intensità.",
            "de": "Angetrieben von explosivem Start, schnellem Aufwärmen, Wettkampfgeist und hoher Intensität.",
            "ar": "تعتمد قوتك على الانطلاقة السريعة والإحماء الخاطف وروح التحدي والأداء عالي الكثافة.",
            "tr": "Patlayıcı başlangıç, hızlı ısınma, rekabet ateşi ve yüksek yoğunluklu efor öne çıkar.",
        },
        "earth": {
            "ru": "Опора на ровную выносливость, устойчивую технику движений, силовой прогресс и регулярный ритм тренировок.",
            "en": "Built on steady physical endurance, clean movement technique, progressive strength, and reliable training rhythm.",
            "es": "Basado en resistencia constante, técnica limpia, progreso de fuerza y disciplina física regular.",
            "pt": "Baseado em resistência contínua, técnica firme, ganho progressivo de força e ritmo regular.",
            "fr": "Fondé sur l’endurance régulière, une gestuelle propre, la force progressive et la constance.",
            "it": "Fondato su resistenza costante, tecnica pulita, forza progressiva e ritmo regolare.",
            "de": "Gestützt auf lange Ausdauer, saubere Technik, stetigen Kraftaufbau und festen Trainingsrhythmus.",
            "ar": "يرتكز على التحمل المستمر والتقنية الدقيقة وتطور القوة البدنية وإيقاع التمرين المنتظم.",
            "tr": "Düzenli dayanıklılık, temiz hareket tekniği, kademeli güç artışı ve istikrarlı tempo öne çıkar.",
        },
        "air": {
            "ru": "Сила в быстрой координации, лёгкости движений, мгновенной реакции и смене игрового ритма.",
            "en": "Built for fast coordination, light footwork, split-second reaction speed, and agile rhythm changes.",
            "es": "Fuerte en coordinación veloz, agilidad corporal, reflejos rápidos y cambios constantes de ritmo.",
            "pt": "Forte em coordenação rápida, leveza de movimentos, reflexo ágil e trocas de ritmo.",
            "fr": "Axé sur la coordination vive, la légèreté des appuis, les réflexes rapides et les changements de rythme.",
            "it": "Forte in coordinazione rapida, leggerezza nei movimenti, riflessi pronti e cambi di ritmo.",
            "de": "Stark in schneller Koordination, leichtfüßiger Bewegung, blitzschneller Reaktion und Tempowechseln.",
            "ar": "تكمن قوتك في التناسق الحركي السريع وخفة الحركة وسرعة الاستجابة وتبديل الإيقاع بمرونة.",
            "tr": "Hızlı koordinasyon, hafif ayak hareketleri, anlık refleks ve akıcı tempo değişimleri öne çıkar.",
        },
        "water": {
            "ru": "Опора на глубокое дыхание, плавный телесный поток, пластичность суставов и выносливость без рывков.",
            "en": "Grounded in deep breathing rhythm, fluid full-body motion, joint elasticity, and low-shock stamina.",
            "es": "Apoyado en respiración profunda, flujo corporal suave, elasticidad articular y resistencia continua.",
            "pt": "Apoiado em respiração profunda, fluxo corporal fluido, elasticidade articular e resistência sem impacto.",
            "fr": "Ancré dans le souffle profond, la fluidité corporelle globale, la souplesse et l’endurance douce.",
            "it": "Ancorato al respiro profondo, fluidità corporea, elasticità articolare e resistenza dolce.",
            "de": "Getragen von tiefem Atemrhythmus, fließender Ganzkörperbewegung, Gelenkigkeit und sanfter Ausdauer.",
            "ar": "يرتكز على عمق التنفس والانسيابية الجسدية الكاملة ومرونة المفاصل والتحمل الهادئ.",
            "tr": "Derin nefes ritmi, akıcı beden hareketi, eklem esnekliği ve sarsıntısız dayanıklılık öne çıkar.",
        },
    },
    "pets": {
        "fire": {
            "ru": "Сила в живом контакте дома, активных прогулках, азарте совместных игр и яркой энергии рядом.",
            "en": "Thrives on lively companionship at home, energetic walks, interactive play, and warm vitality.",
            "es": "Brilla con compañía viva en casa, paseos dinámicos, juego activo y entusiasmo compartido.",
            "pt": "Brilha com companhia vibrante em casa, passeios ativos, brincadeiras e energia contagiante.",
            "fr": "S’épanouit dans une présence vivante au foyer, des balades actives et des jeux stimulants.",
            "it": "Vive di compagnia vivace in casa, passeggiate dinamiche, gioco attivo ed energia calda.",
            "de": "Lebt von lebendiger Präsenz daheim, aktiven Spaziergängen, Spieltrieb und herzlicher Energie.",
            "ar": "يزدهر بالتفاعل الحي في المنزل والنزهات النشطة واللعب الحركي المشترك.",
            "tr": "Evde canlı eşlik, enerjik yürüyüşler, hareketli oyun ve sıcak enerjiyle beslenir.",
        },
        "earth": {
            "ru": "Опора на спокойный домашний уют, предсказуемый режим прогулок и кормления и тёплый тактильный комфорт.",
            "en": "Rooted in calm domestic coziness, predictable daily care routines, and grounding tactile comfort.",
            "es": "Arraigado en calma doméstica, rutinas predecibles de cuidado y confort táctil tranquilo.",
            "pt": "Baseado em aconchego tranquilo em casa, rotina previsível de cuidados e conforto tátil.",
            "fr": "Ancré dans un foyer paisible, des rituels quotidiens réguliers et un confort tactile rassurant.",
            "it": "Radicato nel calore domestico sereno, routine di cura prevedibili e contatto rilassante.",
            "de": "Verankert in ruhiger Gemütlichkeit, verlässlichen Pflegeroutinen und entspannter Nähe.",
            "ar": "يرتكز على الهدوء المنزلي وروتين الرعاية المستقر والراحة اللمسية الدافئة.",
            "tr": "Sakin ev konforu, öngörülebilir bakım düzeni ve sıcak dokunsal temas öne çıkar.",
        },
        "air": {
            "ru": "Сила в лёгком ненавязчивом общении, любопытстве к новым маршрутам и комфортной доле личного пространства.",
            "en": "Built around light easygoing companionship, playful curiosity, and relaxed personal space at home.",
            "es": "Basado en cercanía ligera, curiosidad juguetona y espacio propio sin agobios en casa.",
            "pt": "Baseado em companhia leve, curiosidade alegre e respeito ao espaço pessoal em casa.",
            "fr": "Fondé sur une complicité légère, une curiosité joueuse et un bel espace de liberté à la maison.",
            "it": "Basato su compagnia leggera, curiosità giocosa e libertà serena negli spazi di casa.",
            "de": "Geprägt von lockerem Austausch, verspielter Neugier und viel Freiraum im gemeinsamen Alltag.",
            "ar": "يقوم على رفقة خفيفة وغير متطفلة وفضول مرح ومساحة شخصية مريحة في البيت.",
            "tr": "Hafif iletişim, neşeli merak ve evde bunaltmayan kişisel alan dengesiyle uyumludur.",
        },
        "water": {
            "ru": "Опора на тихое душевное созвучие, тактильную нежность, уют дома и бережный контакт «душа к душе».",
            "en": "Guided by quiet emotional attunement, soft tactile warmth, cozy nesting, and gentle loyalty.",
            "es": "Guiado por sintonía silenciosa, ternura táctil, refugio tranquilo y apego sereno.",
            "pt": "Guiado por sintonia afetiva calma, carinho tátil, lar acolhedor e lealdade suave.",
            "fr": "Guidé par une douce écoute émotionnelle, la tendresse tactile et un cocon apaisant.",
            "it": "Guidato da sintonia silenziosa, dolcezza tattile, rifugio calmo e affetto fedele.",
            "de": "Geleitet von stillem Einklang, sanfter Zärtlichkeit, Geborgenheit und tiefer Treue.",
            "ar": "يستمد قوته من الانسجام الهادئ والحنان اللمسي والدفء المنزلي والوفاء الرقيق.",
            "tr": "Sessiz duygu uyumu, yumuşak şefkat, sıcak yuva hissi ve sadık bağ öne çıkar.",
        },
    },
}

SIGN_TRAITS_I18N: Dict[str, Dict[str, str]] = {
    "Ari": {"ru": "быстрый старт, смелость первопроходца и работа в режиме вызова", "en": "fast ignition, pioneering initiative, and bold direct challenges", "es": "arranque rápido, iniciativa pionera y retos directos", "pt": "início ágil, postura pioneira e desafios diretos", "fr": "démarrage vif, audace pionnière et défi direct", "it": "avvio rapido, spirito pioniere e sfide dirette", "de": "schneller Start, Pioniergeist und direkte Herausforderung", "ar": "المبادرة السريعة وروح الريادة والتحديات المباشرة", "tr": "hızlı başlangıç, öncü cesaret ve doğrudan mücadele"},
    "Tau": {"ru": "терпеливое накопление ценности, осязаемый продукт и вкус к качеству", "en": "steady value building, tangible craft, and sensory quality", "es": "construcción paciente de valor, calidad tangible y solidez", "pt": "construção sólida de valor, qualidade real e constância", "fr": "création de valeur durable, qualité tangible et constance", "it": "costruzione paziente di valore, qualità concreta e tenuta", "de": "solider Wertaufbau, greifbare Qualität und Beständigkeit", "ar": "بناء القيمة بثبات وجودة ملموسة واستمرارية", "tr": "sabırlı değer inşası, somut kalite ve süreklilik"},
    "Gem": {"ru": "гибкость на стыке смыслов, живые коммуникации, продукты и поток данных", "en": "agile synthesis across ideas, live communication, products, and data flow", "es": "síntesis ágil de ideas, comunicación viva, producto y datos", "pt": "síntese ágil de ideias, comunicação viva, produto e fluxo de dados", "fr": "agilité mentale, communication fluide, produit et flux d’idées", "it": "sintesi agile di idee, comunicazione viva, prodotto e flussi di dati", "de": "wendiger Austausch, Produktdenken, Kommunikation und Datenfluss", "ar": "ربط الأفكار بسرعة والتواصل الحي وإدارة المنتجات وتدفق البيانات", "tr": "fikirler arası çevik sentez, canlı iletişim, ürün ve veri akışı"},
    "Can": {"ru": "создание защищённой среды, забота о людях и тонкое чутьё на атмосферу", "en": "protective care, emotional radar, and building trusted safe environments", "es": "cuidado cercano, radar emocional y construcción de entornos seguros", "pt": "cuidado genuíno, radar emocional e ambientes de confiança", "fr": "écoute protectrice, radar émotionnel et création d’espaces de confiance", "it": "cura protettiva, radar emotivo e creazione di ambienti sicuri", "de": "fürsorglicher Schutz, feines Gespür und verlässliche Umgebung", "ar": "الرعاية الحامية والحدس العاطفي وبناء بيئات آمنة وموثوقة", "tr": "koruyucu özen, duygusal radar ve güven veren ortamlar kurma"},
    "Leo": {"ru": "яркое авторство, харизматичное лидерство и умение вести за собой", "en": "expressive authorship, warm leadership, and inspiring visibility", "es": "autoría expresiva, liderazgo cálido y presencia inspiradora", "pt": "autoria marcante, liderança calorosa e presença inspiradora", "fr": "signature créative forte, leadership chaleureux et rayonnement", "it": "stile personale forte, leadership calorosa e visibilità autentica", "de": "ausdrucksstarke Handschrift, präsente Führung und Strahlkraft", "ar": "القيادة الملهمة والحضور الإبداعي الواضح والتأثير الشخصي", "tr": "özgün imza, sıcak liderlik ve ilham veren görünürlük"},
    "Vir": {"ru": "чистая архитектура процессов, точность в деталях и доведение до идеала", "en": "clean systems architecture, analytical precision, and methodical mastery", "es": "arquitectura limpia de procesos, rigor analítico y mejora continua", "pt": "arquitetura limpa de processos, precisão analítica e domínio prático", "fr": "architecture de processus nette, précision analytique et rigueur", "it": "architettura pulita dei processi, precisione analitica e cura pratica", "de": "saubere Prozessarchitektur, Detailgenauigkeit und methodische Reife", "ar": "هندسة العمليات الدقيقة والتحليل المنهجي والإتقان العملي", "tr": "temiz süreç mimarisi, detay hassasiyeti ve metodik ustalık"},
    "Lib": {"ru": "дипломатия, баланс интересов, эстетика и партнёрские союзы", "en": "diplomatic negotiation, refined aesthetics, balance, and strategic alliances", "es": "negociación diplomática, estética cuidada y alianzas equilibradas", "pt": "diplomacia estratégica, senso estético, equilíbrio e parcerias", "fr": "diplomatie fine, sens esthétique, arbitrage et alliances", "it": "diplomazia equilibrata, estetica raffinata e alleanze strategiche", "de": "Verhandlungsgeschick, Stilgefühl, Ausgleich und Partnerschaften", "ar": "الدبلوماسية الراقية والتوازن الجمالي وبناء التحالفات", "tr": "diplomatik müzakere, estetik denge ve stratejik ortaklıklar"},
    "Sco": {"ru": "глубокий аудит сути, стрессоустойчивость и управление крупными ресурсами", "en": "deep root-cause analysis, crisis composure, and high-stakes leverage", "es": "análisis profundo, temple en crisis y gestión de alto impacto", "pt": "análise profunda, sangue frio em crises e decisões de alto impacto", "fr": "analyse en profondeur, sang-froid en crise et leviers stratégiques", "it": "analisi profonda, tenuta nelle crisi e gestione di risorse chiave", "de": "Tiefenanalyse, Krisenfestigkeit und strategischer Umgang mit Macht", "ar": "التحليل العميق للجوهر والثبات في الأزمات وإدارة الموارد الكبرى", "tr": "kök neden analizi, kriz anında soğukkanlılık ve yüksek stratejik kaldıraç"},
    "Sag": {"ru": "стратегический масштаб, наставничество, рынки и широкое видение", "en": "wide strategic horizon, mentoring, scaling markets, and vision", "es": "escala estratégica, mentoría, expansión y visión amplia", "pt": "visão estratégica ampla, mentoria e expansão de horizontes", "fr": "vision stratégique large, transmission, ouverture et mise à l’échelle", "it": "respiro strategico, mentoring, espansione e visione d’insieme", "de": "strategischer Weitblick, Mentoring, Wachstum und neue Horizonte", "ar": "الرؤية الاستراتيجية الواسعة والإرشاد والتوسع نحو آفاق جديدة", "tr": "geniş stratejik vizyon, mentorluk, ölçekleme ve yeni ufuklar"},
    "Cap": {"ru": "структурная опора, системный масштаб, ответственность и игра вдолгую", "en": "structural resilience, long-term systems ownership, and executive discipline", "es": "estructura sólida, responsabilidad ejecutiva y construcción a largo plazo", "pt": "estrutura firme, responsabilidade executiva e visão de longo prazo", "fr": "ossature solide, gouvernance exigeante et maîtrise sur le long terme", "it": "struttura solida, responsabilità esecutiva e costruzione duratura", "de": "strukturelle Standfestigkeit, Verantwortung und langfristiger Aufbau", "ar": "الصلابة الهيكلية والانضباط التنفيذي وبناء الأنظمة طويلة الأمد", "tr": "yapısal sağlamlık, uzun vadeli sistem kuruculuğu ve yönetici disiplini"},
    "Aqu": {"ru": "нестандартная инженерия, технологии, сообщества и опережение трендов", "en": "inventive systems thinking, technology, communities, and future trends", "es": "ingeniería innovadora, tecnología, comunidades y visión de futuro", "pt": "engenharia criativa, tecnologia, comunidades e visão de futuro", "fr": "ingénierie inventive, technologie, collectifs et vision d’avenir", "it": "ingegneria innovativa, tecnologia, community e sguardo sul futuro", "de": "originelles Systemdenken, Tech-Affinität, Netzwerke und Weitblick", "ar": "الهندسة الابتكارية والتقنية وبناء المجتمعات واستشراف المستقبل", "tr": "yenilikçi sistem mühendisliği, teknoloji, topluluklar ve gelecek öngörüsü"},
    "Pis": {"ru": "тонкое чувство образов, интуитивный синтез, эмпатия и атмосфера", "en": "visual empathy, intuitive synthesis, imagination, and subtle atmosphere", "es": "sensibilidad estética, síntesis intuitiva, imaginación y empatía", "pt": "sensibilidade criativa, síntese intuitiva, imaginação e empatia", "fr": "sensibilité artistique, synthèse intuitive, imaginaire et empathie", "it": "sensibilità espressiva, sintesi intuitiva, empatia e immaginazione", "de": "feines Gespür, intuitive Synthese, Bildkraft und Empathie", "ar": "الحس الفني والتركيب الحدسي والخيال الخصب والتعاطف العميق", "tr": "ince hayal gücü, sezgisel sentez, empati ve atmosfer yaratma"},
}

TOPIC_SIGN_TRAITS_I18N: Dict[str, Dict[str, Dict[str, str]]] = {
    "sport": {
        "Ari": {"ru": "взрывной старт, спринты, высокий пульс и соревновательный азарт", "en": "explosive ignition, short sprints, high heart rate, and competitive drive", "es": "arranque explosivo, sprints cortos, pulso alto y empuje competitivo", "pt": "arranque explosivo, tiros curtos, pulso alto e espírito competitivo", "fr": "démarrage explosif, sprints courts, cardio intense et goût du duel", "it": "partenza esplosiva, scatti brevi, battito alto e grinta agonistica", "de": "explosiver Antritt, kurze Sprints, hoher Puls und Wettkampflust", "ar": "انطلاقة متفجرة، سباقات قصيرة، نبض مرتفع وحماس تنافسي", "tr": "patlayıcı başlangıç, kısa sprintler, yüksek nabız ve rekabet ateşi"},
        "Tau": {"ru": "ровный темп, силовая база, выносливость тела и прочная техника", "en": "steady pacing, strength base, physical endurance, and grounded technique", "es": "ritmo parejo, base de fuerza, resistencia corporal y técnica sólida", "pt": "ritmo constante, base de força, resistência física e técnica firme", "fr": "tempo régulier, force de fond, endurance physique et technique posée", "it": "ritmo costante, base di forza, resistenza fisica e tecnica solida", "de": "gleichmäßiges Tempo, Kraftbasis, körperliche Ausdauer und saubere Technik", "ar": "إيقاع متزن، قاعدة قوة، تحمل بدني وتقنية ثابتة", "tr": "dengeli tempo, kuvvet temeli, fiziksel dayanıklılık ve sağlam teknik"},
        "Gem": {"ru": "быстрая координация, рваный игровой ритм, ловкость и смена темпа", "en": "quick coordination, agile game rhythm, dexterity, and rapid pace shifts", "es": "coordinación veloz, ritmo lúdico, agilidad y cambios de paso", "pt": "coordenação rápida, ritmo dinâmico de jogo, agilidade e trocas de passo", "fr": "coordination vive, rythme ludique, agilité et changements d’allure", "it": "coordinazione rapida, ritmo di gioco agile, destrezza e cambi di passo", "de": "flinke Koordination, spielerischer Rhythmus, Geschick und Tempowechsel", "ar": "تناسق سريع، إيقاع لعب مرن، رشاقة وتبديل متواصل للسرعة", "tr": "hızlı koordinasyon, çevik oyun ritmi, beceri ve ani tempo değişimleri"},
        "Can": {"ru": "мягкое вхождение в нагрузку, плавный ритм дыхания и водно-телесный поток", "en": "gradual warm-ups, steady breathing rhythm, and fluid full-body movement", "es": "entrada suave al esfuerzo, respiración acompasada y flujo corporal continuo", "pt": "aquecimento gradual, ritmo respiratório fluido e movimento contínuo", "fr": "mise en train douce, souffle posé et fluidité corporelle globale", "it": "riscaldamento graduale, respiro regolare e movimento fluido del corpo", "de": "sanfter Einstieg, ruhiger Atemrhythmus und fließende Ganzkörperbewegung", "ar": "إحماء تدريجي، إيقاع تنفس هادئ وحركة جسدية انسيابية", "tr": "yumuşak ısınma, akıcı nefes ritmi ve bütünsel beden hareketi"},
        "Leo": {"ru": "мощная подача, амплитудные движения, драйв и яркий выброс энергии", "en": "bold power output, full-range motion, high drive, and expressive exertion", "es": "potencia expresiva, movimientos amplios, empuje y descarga intensa", "pt": "potência expressiva, movimentos amplos, garra e energia vibrante", "fr": "puissance affirmée, gestes amples, panache et décharge d’énergie franche", "it": "potenza espressiva, gesti ampi, carica e rilascio energetico pieno", "de": "kraftvoller Einsatz, große Bewegungsamplitude, Elan und volle Präsenz", "ar": "اندفاع قوي، حركات واسعة النطاق، حماس وتفريغ طاقة واضح", "tr": "güçlü çıkış, geniş hareket açıklığı, yüksek motivasyon ve dinamik efor"},
        "Vir": {"ru": "точная биомеханика, дозированная нагрузка, техника движений и дисциплина", "en": "clean biomechanics, measured load, movement precision, and training discipline", "es": "biomecánica precisa, carga dosificada, técnica limpia y disciplina", "pt": "biomecânica exata, carga dosada, precisão técnica e disciplina", "fr": "biomécanique précise, charge dosée, justesse du geste et régularité", "it": "biomeccanica precisa, carico dosato, pulizia tecnica e disciplina", "de": "saubere Biomechanik, dosierte Belastung, Technikpräzision und Disziplin", "ar": "ميكانيكا حيوية دقيقة، أحمال مدروسة، دقة حركة وانضباط تدريبي", "tr": "net biyomekanik, ölçülü yüklenme, teknik hassasiyet ve antrenman disiplini"},
        "Lib": {"ru": "баланс тела, симметрия движений, парный спарринг и эстетика пластики", "en": "body balance, symmetrical motion, partner rhythm, and fluid coordination", "es": "equilibrio corporal, simetría del gesto, ritmo en pareja y fluidez", "pt": "equilíbrio corporal, simetria de movimentos, treino em dupla e fluidez", "fr": "équilibre corporel, symétrie du geste, rythme à deux et grâce fluide", "it": "equilibrio corporeo, simmetria del gesto, ritmo di coppia e fluidità", "de": "Körperbalance, symmetrische Bewegung, Partnerrhythmus und elegante Linie", "ar": "توازن جسدي، تناسق الحركة، إيقاع ثنائي ومرونة متزنة", "tr": "beden dengesi, simetrik hareket, eşli uyum ve estetik akış"},
        "Sco": {"ru": "предельная концентрация, выносливость на характере и пиковые усилия", "en": "intense focus, grit-driven endurance, and controlled peak exertion", "es": "concentración extrema, resistencia de fondo y picos de esfuerzo intenso", "pt": "foco intenso, resistência mental no limite e picos de força controlada", "fr": "concentration totale, endurance mentale et pics d’effort maîtrisés", "it": "concentrazione estrema, resistenza tenace e picchi di sforzo mirati", "de": "tiefe Fokussierung, zähe Ausdauer und kontrollierte Spitzenbelastung", "ar": "تركيز حاد، قوة تحمل عميقة وبذل جهد مركز في الذروة", "tr": "yoğun odak, irade temelli dayanıklılık ve kontrollü zirve eforu"},
        "Sag": {"ru": "длинные дистанции, простор для движения, игровой задор и смена локаций", "en": "long distances, open-space movement, playful energy, and outdoor range", "es": "largas distancias, movimiento al aire libre, ímpetu y variedad", "pt": "longas distâncias, amplitude ao ar livre, energia solta e variedade", "fr": "longues distances, grands espaces, élan joueur et mouvement ouvert", "it": "lunghe distanze, movimento all’aperto, slancio vivo e varietà", "de": "weite Distanzen, Bewegungsfreiheit draußen, Schwung und Abwechslung", "ar": "مسافات طويلة، حركة في المساحات المفتوحة، حيوية وتنوع مكاني", "tr": "uzun mesafeler, açık alan hareketi, canlı enerji ve değişken rotalar"},
        "Cap": {"ru": "долгая стайерская выносливость, работа на результат и железная регулярность", "en": "marathon stamina, structured progression, and ironclad training consistency", "es": "resistencia de fondo, progreso medido y constancia férrea", "pt": "resistência de maratona, evolução estruturada e consistência firme", "fr": "endurance de fond, progression structurée et régularité sans faille", "it": "resistenza di fondo, progressione strutturata e costanza ferrea", "de": "lange Ausdauer, strukturierter Aufbau und eiserne Trainingskonstanz", "ar": "تحمل الماراثون، تدرج منظم واستمرارية صارمة في التمرين", "tr": "uzun soluklu dayanıklılık, planlı gelişim ve sarsılmaz antrenman düzeni"},
        "Aqu": {"ru": "нестандартные интервалы, свободный график, технологичный трекинг и лёгкость", "en": "unconventional intervals, flexible pacing, tech-tracked progress, and light agility", "es": "intervalos versátiles, ritmo libre, métricas modernas y agilidad ligera", "pt": "intervalos criativos, ritmo flexível, métricas tech e agilidade leve", "fr": "fractionnés originaux, rythme libre, suivi connecté et légèreté vive", "it": "intervalli originali, ritmo libero, tracciamento smart e agilità leggera", "de": "freie Intervalle, flexibles Tempo, smartes Tracking und leichte Dynamik", "ar": "فترات تدريب غير تقليدية، وتيرة مرنة، تتبع ذكي وخفة حركة", "tr": "alışılmışın dışında intervaller, esnek tempo, akıllı takip ve hafif çeviklik"},
        "Pis": {"ru": "мягкий телесный поток, плавание и растяжка без жёсткого насилия над телом", "en": "fluid body flow, low-impact endurance, water rhythm, and restorative stretch", "es": "flujo corporal suave, agua o estiramiento y ritmo sin sobrecarga brusca", "pt": "fluxo corporal suave, resistência leve na água e alongamento fluido", "fr": "mouvement fluide sans chocs, rythme aquatique et étirement apaisant", "it": "flusso corporeo dolce, resistenza fluida in acqua e allungamento armonico", "de": "weicher Bewegungsfluss, gelenkschonendes Training, Wasser und Dehnung", "ar": "انسيابية جسدية لطيفة، سباحة وتمدد بإيقاع متناغم دون إجهاد قاسٍ", "tr": "yumuşak beden akışı, eklemi yormayan su ve esneme ritmi"},
    },
    "pets": {
        "Ari": {"ru": "живая энергия дома, быстрый отклик на контакт и потребность в активных играх", "en": "lively home energy, spontaneous affection, and need for active play", "es": "energía viva en casa, respuesta rápida y necesidad de juego activo", "pt": "energia viva em casa, afeto espontâneo e vontade de brincar", "fr": "énergie vive à la maison, élan spontané et besoin de jeux actifs", "it": "energia vivace in casa, slancio spontaneo e bisogno di gioco attivo", "de": "lebhafte Hausenergie, spontane Nähe und Freude an aktivem Spiel", "ar": "حيوية نشطة في المنزل، تفاعل عفوي وحاجة إلى اللعب الحركي", "tr": "evde canlı enerji, anlık temas isteği ve hareketli oyun ihtiyacı"},
        "Tau": {"ru": "тёплый бытовой уют, тишина, тактильная нежность и предсказуемый режим", "en": "warm domestic coziness, calm quiet, tactile cuddles, and steady routine", "es": "calidez de hogar, calma silenciosa, mimos táctiles y rutina estable", "pt": "aconchego doméstico, silêncio calmo, carinho tátil e rotina estável", "fr": "douceur du foyer, calme apaisant, câlins tactiles et routine stable", "it": "calore domestico, quiete calma, contatto affettuoso e routine stabile", "de": "warme Gemütlichkeit, ruhige Stille, viel Kuscheln und fester Alltag", "ar": "دفء منزلي مريح، هدوء، مودة لمسية وروتين يومي مستقر", "tr": "sıcak ev huzuru, sakin sessizlik, dokunsal şefkat ve öngörülebilir düzen"},
        "Gem": {"ru": "лёгкое общение, любопытство к звукам и переменам без тяжёлой привязанности", "en": "playful curiosity, responsive chatter, and light adaptable bonding", "es": "curiosidad ligera, interacción ágil y vínculo adaptable en casa", "pt": "curiosidade leve, troca rápida de estímulos e vínculo adaptável", "fr": "curiosité enjouée, échanges vifs et complicité légère à la maison", "it": "curiosità vivace, scambio leggero e legame domestico flessibile", "de": "leichte Neugier, wacher Austausch und unkomplizierte Alltagsnähe", "ar": "فضول لطيف، تفاعل سريع مع الأصوات وتقارب مرن في المنزل", "tr": "hafif iletişim, seslere merak ve evde esnek, neşeli bağ kurma"},
        "Can": {"ru": "глубокая домашняя нежность, тихая забота, тактильность и чувство своего гнезда", "en": "deep home tenderness, protective care, tactile closeness, and cozy nesting", "es": "ternura de hogar, cuidado atento, contacto cercano y refugio cálido", "pt": "ternura caseira, cuidado protetor, carinho tátil e clima de ninho", "fr": "tendresse du foyer, soin attentif, proximité tactile et cocon rassurant", "it": "tenerezza domestica, cura protettiva, contatto dolce e nido sicuro", "de": "tiefe Häuslichkeit, fürsorgliche Nähe, Geborgenheit und viel Zärtlichkeit", "ar": "حنان منزلي عميق، رعاية حانية، قرب لمسي ودفء عائلي هادئ", "tr": "derin ev şefkati, koruyucu özen, dokunsal yakınlık ve yuva sıcaklığı"},
        "Leo": {"ru": "тёплое присутствие рядом, выразительная ласка и радость общего отдыха", "en": "warm loyal presence, expressive affection, and shared lounge time", "es": "compañía cálida, afecto expresivo y disfrute compartido en casa", "pt": "presença calorosa, carinho expressivo e alegria nos momentos juntos", "fr": "présence chaleureuse, tendresse généreuse et joie de partager le foyer", "it": "presenza calorosa, affetto espressivo e piacere di stare insieme", "de": "herzliche Präsenz, offene Zuneigung und gemeinsame Entspannung", "ar": "حضور دافئ ومحب، مودة معبرة ومتعة في الاسترخاء المشترك", "tr": "sıcak yol arkadaşlığı, coşkulu sevgi ve birlikte dinlenme keyfi"},
        "Vir": {"ru": "чистый спокойный быт, тишина, понятные ритуалы ухода и аккуратный контакт", "en": "tidy calm home rhythm, quiet comfort, clear care rituals, and gentle contact", "es": "hogar ordenado y sereno, silencio, rutinas claras y trato suave", "pt": "rotina doméstica limpa e calma, silêncio e cuidado bem organizado", "fr": "foyer calme et ordonné, douceur discrète et rituels de soin clairs", "it": "casa ordinata e quieta, silenzio, gesti di cura chiari e contatto delicato", "de": "ruhiger gepflegter Alltag, Stille, klare Pflegerituale und sanfte Nähe", "ar": "نظام منزلي هادئ ومرتب، سكون، عناية واضحة وتواصل لطيف", "tr": "sakin ve düzenli ev ritmi, sessizlik, net bakım rutinleri ve nazik temas"},
        "Lib": {"ru": "мирная атмосфера без шума, мягкая дипломатия и гармоничное соседство", "en": "peaceful quiet atmosphere, gentle balance, and harmonious companionship", "es": "ambiente pacífico, suavidad en el trato y convivencia armoniosa", "pt": "ambiente tranquilo, trato gentil e convivência harmoniosa em casa", "fr": "atmosphère paisible, douceur partagée et cohabitation harmonieuse", "it": "atmosfera serena, dolcezza di modi e convivenza armoniosa", "de": "friedliche Wohnstimmung, sanftes Miteinander und ruhige Harmonie", "ar": "أجواء منزلية مسالمة، لطف هادئ وتعايش متناغم بعيد عن الضجيج", "tr": "gürültüsüz huzurlu ortam, yumuşak uyum ve dengeli ev arkadaşlığı"},
        "Sco": {"ru": "глубокая верная привязанность, тихая близость «свой для своих» и чуткость", "en": "deep loyal bond, quiet one-on-one closeness, and strong emotional radar", "es": "apego fiel y profundo, intimidad tranquila y gran sensibilidad mutua", "pt": "vínculo profundo e leal, intimidade silenciosa e sintonia fina", "fr": "attachement profond et fidèle, intimité calme et écoute silencieuse", "it": "legame profondo e fedele, intimità silenziosa e grande sensibilità", "de": "tiefe treue Bindung, stille Vertrautheit und feines Gespür füreinander", "ar": "تعلق مخلص وعميق، قرب هادئ وحساسية عاطفية متبادلة", "tr": "derin sadık bağ, sessiz özel yakınlık ve güçlü sezgisel uyum"},
        "Sag": {"ru": "просторный живой быт, прогулочная лёгкость и жизнерадостный контакт", "en": "open lively home feel, cheerful outdoor bonding, and easy warmth", "es": "hogar abierto y alegre, paseos amplios y calidez sin rigidez", "pt": "casa leve e alegre, passeios abertos e convivência bem-humorada", "fr": "foyer ouvert et joyeux, balades spontanées et chaleur naturelle", "it": "casa aperta e gioiosa, passeggiate libere e calore spontaneo", "de": "offene Wohnfreude, fröhliche Spaziergänge und unkomplizierte Wärme", "ar": "أجواء منزلية رحبة ومرحة، نزهات مبهجة وتواصل دافئ بسيط", "tr": "ferah ve neşeli ev havası, keyifli yürüyüşler ve sıcak arkadaşlık"},
        "Cap": {"ru": "спокойный предсказуемый дом, сдержанная нежность и уважение к границам", "en": "calm structured home, quiet loyalty, and respect for personal space", "es": "hogar tranquilo y estable, afecto sobrio y respeto por los límites", "pt": "casa calma e previsível, carinho discreto e respeito ao espaço", "fr": "foyer calme et structuré, tendresse posée et respect des limites", "it": "casa quieta e prevedibile, affetto discreto e rispetto degli spazi", "de": "ruhiger verlässlicher Alltag, dezente Nähe und Respekt vor Grenzen", "ar": "منزل هادئ ومنظم، مودة رصينة واحترام للمساحة الشخصية", "tr": "sakin ve öngörülebilir ev, ölçülü şefkat ve kişisel alana saygı"},
        "Aqu": {"ru": "воздух и личное пространство дома, ненавязчивый контакт и тихая независимость", "en": "light space at home, unhurried companionship, and relaxed independence", "es": "espacio propio en casa, cercanía sin agobios e independencia tranquila", "pt": "espaço livre em casa, companhia leve e independência serena", "fr": "espace respirant au foyer, proximité douce et indépendance apaisée", "it": "respiro e spazio in casa, compagnia leggera e indipendenza serena", "de": "viel Freiraum daheim, unaufdringliche Nähe und entspannte Eigenständigkeit", "ar": "مساحة هادئة في البيت، رفقة غير متطفلة واستقلالية مريحة", "tr": "evde ferah kişisel alan, bunaltmayan temas ve sakin bağımsızlık"},
        "Pis": {"ru": "тихий мягкий кокон, тактильное тепло, сон рядом и тонкое чувство настроения", "en": "soft quiet cocoon, gentle warmth, cozy naps together, and emotional attunement", "es": "refugio suave y silencioso, calidez táctil y sintonía emocional calma", "pt": "casulo calmo e acolhedor, calor tátil e sintonia afetiva silenciosa", "fr": "cocon calme et doux, chaleur tactile et grande finesse émotionnelle", "it": "rifugio dolce e silenzioso, calore tattile e sintonia emotiva calma", "de": "weicher stiller Rückzugsort, sanfte Wärme und feines Mitschwingen", "ar": "هدوء دافئ ومريح، حنان لمسي وتناغم عاطفي لطيف في السكون", "tr": "sessiz yumuşak koza, dokunsal sıcaklık ve derin duygu uyumu"},
    },
}

_SPORT_MC_GOAL_STYLE_I18N: Dict[str, Dict[str, str]] = {
    "Ari": {"ru": "соревновательный характер, победа в личных дуэлях и драйв рекордов", "en": "competitive fire, head-to-head duels, and chasing personal records", "es": "carácter competitivo, duelos directos y búsqueda de récords", "pt": "espírito competitivo, duelos diretos e busca de recordes", "fr": "goût du défi, duels directs et recherche de records", "it": "spirito competitivo, sfide dirette e caccia ai record", "de": "Wettkampfgeist, direkte Duelle und Rekordjagd", "ar": "روح تنافسية عالية وخوض التحديات المباشرة وكسر الأرقام", "tr": "rekabetçi ruh, birebir mücadele ve rekor peşinde koşma"},
    "Tau": {"ru": "накопительный прогресс, крепкая физическая форма и долгая дистанция без травм", "en": "compound physical gains, rock-solid conditioning, and injury-free longevity", "es": "progreso constante, base física sólida y longevidad deportiva", "pt": "evolução sólida, condicionamento firme e longevidade física", "fr": "progrès cumulatif, condition solide et longévité sans blessure", "it": "progresso costante, tenuta fisica solida e longevità", "de": "stetiger Aufbau, robuste Kondition und verletzungsfreie Ausdauer", "ar": "تقدم تراكمي، لياقة بدنية متينة واستمرارية طويلة دون إصابات", "tr": "istikrarlı gelişim, sağlam kondisyon ve sakatlıksız uzun ömürlülük"},
    "Gem": {"ru": "игровая смекалка, тактическая реакция и победа за счёт скорости решений", "en": "tactical agility, split-second reads, and outsmarting opponents", "es": "agilidad táctica, reflejos rápidos y ventaja por estrategia", "pt": "agilidade tática, reflexo rápido e vitória pela inteligência", "fr": "vivacité tactique, lecture rapide et victoire par l’adaptation", "it": "agilità tattica, riflessi pronti e vittoria strategica", "de": "taktische Wendigkeit, schnelle Reaktion und kluges Spiel", "ar": "ذكاء تكتيكي وردة فعل سريعة وحسم المنافسة بالمرونة", "tr": "taktiksel çeviklik, hızlı refleks ve oyun zekasıyla üstünlük"},
    "Can": {"ru": "командная поддержка, чуткий ритм восстановления и спокойный рост результата", "en": "supportive team atmosphere, smart recovery pacing, and steady gains", "es": "entorno cercano, recuperación cuidada y avance constante", "pt": "apoio em grupo, recuperação bem cuidada e evolução serena", "fr": "ambiance soudée, récupération juste et montée régulière", "it": "spirito di squadra, recupero attento e crescita costante", "de": "starker Teamrückhalt, kluge Regeneration und ruhiger Fortschritt", "ar": "دعم جماعي، إيقاع استشفاء ذكي وتصاعد هادئ في المستوى", "tr": "takım dayanışması, dengeli toparlanma ve istikrarlı yükseliş"},
    "Leo": {"ru": "соревновательный блеск, выступление на публике и амбиция лидера команды", "en": "stage-ready performance, public spotlight, and leading from the front", "es": "protagonismo deportivo, brillo competitivo y liderazgo visible", "pt": "protagonismo em quadra, presença forte e liderança natural", "fr": "performance spectaculaire, goût du public et rôle de capitaine", "it": "presenza scenica sportiva, grinta e leadership naturale", "de": "starker Auftritt, Wettkampfbühne und natürliche Führungsrolle", "ar": "أداء لافت أمام الجمهور وطموح القيادة وحصد التميز", "tr": "sahne enerjisi, görünür başarı ve takıma liderlik etme arzusu"},
    "Vir": {"ru": "работа по тренировочному плану, оттачивание техники и рост показателей в дневнике", "en": "structured training logs, technical mastery, and measurable splits", "es": "plan estructurado, técnica depurada y mejora de marcas", "pt": "planilha estruturada, técnica apurada e metas mensuráveis", "fr": "plan précis, maîtrise technique et progression mesurée", "it": "piano preciso, tecnica curata e tempi misurabili", "de": "Trainingsplan, Technikfeinschliff und messbare Leistungswerte", "ar": "التزام بخطة تدريب دقيقة وصقل التقنية وقياس الأرقام", "tr": "planlı antrenman, teknik kusursuzluk ve ölçülebilir derece artışı"},
    "Lib": {"ru": "эстетика движений, честная дуэль и слаженное взаимодействие с партнёром", "en": "clean aesthetics, fair rivalry, and seamless synergy with a partner", "es": "estética del movimiento, duelo limpio y sintonía en pareja", "pt": "estética no gesto, duelo justo e sintonia em dupla", "fr": "esthétique du geste, duel élégant et entente à deux", "it": "estetica del gesto, sfida leale e intesa con il partner", "de": "Bewegungsästhetik, faires Duell und feines Zusammenspiel", "ar": "جمال الحركة، تنافس نزيه وتناغم سلس مع الشريك", "tr": "hareket estetiği, adil rekabet ve eşli sporda kusursuz uyum"},
    "Sco": {"ru": "спортивный характер в решающий момент, самоконтроль и преодоление потолка", "en": "clutch composure under pressure, mental grit, and breaking personal limits", "es": "temple decisivo bajo presión, fortaleza mental y superación", "pt": "sangue frio decisivo, garra mental e superação de limites", "fr": "sang-froid décisif sous pression, mental d’acier et dépassement", "it": "lucidità nei momenti chiave, tenuta mentale e superamento", "de": "Nervenstärke im Ernstfall, mentale Zähigkeit und Grenzverschiebung", "ar": "ثبات تحت الضغط الحاسم وصلابة ذهنية لتجاوز الحدود", "tr": "kritik anlarda soğukkanlılık, mental direnç ve sınır aşımı"},
    "Sag": {"ru": "выездные старты, спортивный азарт открытых трасс и постоянный поиск новой планки", "en": "outdoor events, travel-ready competitions, and raising the bar", "es": "retos al aire libre, espíritu viajero y metas ambiciosas", "pt": "desafios ao ar livre, competições fora e busca por metas maiores", "fr": "compétitions en plein air, horizon ouvert et quête de paliers", "it": "gare all’aperto, spirito d’avventura e obiettivi sempre più alti", "de": "Wettkämpfe draußen, sportlicher Horizont und neue Bestmarken", "ar": "منافسات في الهواء الطلق وروح المغامرة ورفع سقف الطموح", "tr": "açık hava yarışları, keşif ruhu ve sürekli yükselen hedefler"},
    "Cap": {"ru": "поэтапная подготовка к разрядам, железная дисциплина и работа на длинный результат", "en": "step-by-step milestone prep, iron discipline, and long-horizon mastery", "es": "preparación metódica por objetivos, disciplina y resultado duradero", "pt": "preparo por metas, disciplina firme e resultado consistente", "fr": "préparation graduée, discipline stricte et résultats durables", "it": "preparazione a tappe, disciplina ferrea e risultati duraturi", "de": "etappenweise Vorbereitung, eiserne Disziplin und langfristiger Erfolg", "ar": "إعداد مرحلي منظم وانضباط حديدي لنتائج طويلة الأمد", "tr": "kademeli hedef hazırlığı, demir disiplin ve uzun vadeli başarı"},
    "Aqu": {"ru": "поиск собственного стиля, независимость от шаблонов и смелые эксперименты с форматом", "en": "forging a signature style, breaking rigid drills, and smart format experiments", "es": "estilo propio, libertad frente a moldes rígidos y formatos innovadores", "pt": "estilo próprio, autonomia diante de padrões e novos formatos", "fr": "style personnel, autonomie face aux codes et formats novateurs", "it": "stile personale, autonomia dagli schemi e formati originali", "de": "eigener Stil, Freiheit von starren Mustern und mutige Formate", "ar": "صناعة أسلوب خاص والتحرر من القوالب وتجربة أنماط حديثة", "tr": "özgün stil geliştirme, kalıplardan bağımsızlık ve yenilikçi formatlar"},
    "Pis": {"ru": "интуитивное чувство ритма, красивая пластика и перезагрузка головы в движении", "en": "intuitive flow control, graceful motion, and mental reset through movement", "es": "ritmo intuitivo, plasticidad fluida y desconexión mental en movimiento", "pt": "ritmo intuitivo, fluidez corporal e alívio mental em movimento", "fr": "justesse intuitive du rythme, fluidité et lâcher-prise actif", "it": "ritmo intuitivo, fluidità armonica e scarico mentale in moto", "de": "intuitives Rhythmusgefühl, geschmeidige Form und mentales Abschalten", "ar": "إحساس حدسي بالإيقاع وانسيابية جميلة وتجديد صفاء الذهن بالحركة", "tr": "sezgisel ritim hakimiyeti, akıcı form ve hareketle zihinsel arınma"},
}

ASPECT_LABELS: Dict[str, Dict[str, str]] = {
    "Conjunction": {"ru": "Соединение", "en": "Conjunction", "es": "Conjunción", "pt": "Conjunção", "fr": "Conjonction", "it": "Congiunzione", "de": "Konjunktion", "ar": "اقتران", "tr": "Kavuşum"},
    "Opposition": {"ru": "Оппозиция", "en": "Opposition", "es": "Oposición", "pt": "Oposição", "fr": "Opposition", "it": "Opposizione", "de": "Opposition", "ar": "مقابلة", "tr": "Karşıt"},
    "Trine": {"ru": "Трин", "en": "Trine", "es": "Trígono", "pt": "Trígono", "fr": "Trigone", "it": "Trigono", "de": "Trigon", "ar": "تثليث", "tr": "Üçgen"},
    "Square": {"ru": "Квадрат", "en": "Square", "es": "Cuadratura", "pt": "Quadratura", "fr": "Carré", "it": "Quadratura", "de": "Quadrat", "ar": "تربيع", "tr": "Kare"},
    "Sextile": {"ru": "Секстиль", "en": "Sextile", "es": "Sextil", "pt": "Sextil", "fr": "Sextile", "it": "Sestile", "de": "Sextil", "ar": "تسديس", "tr": "Altmışlık"},
}

ARCHETYPES: Dict[Tuple[str, str], Dict[str, Dict[str, str]]] = {
    ("fire", "cardinal"): {
        "title": {"ru": "Инициатор прорыва", "en": "Breakthrough Pioneer", "es": "Pionero de Impacto", "pt": "Pioneiro de Ação", "fr": "Pionnier d’Élan", "it": "Pioniere d’Azione", "de": "Impulsgeber & Pionier", "ar": "رائد الانطلاقة", "tr": "Atılım Öncüsü"},
        "sub": {"ru": "Быстрый старт, смелость брать ответственность и зажигать динамику.", "en": "Fast ignition, decisive leadership, and contagious forward momentum.", "es": "Arranque rápido, decisión firme y energía que abre camino.", "pt": "Iniciativa rápida, coragem para decidir e ritmo intenso.", "fr": "Démarrage vif, audace décisionnelle et élan entraînant.", "it": "Avvio rapido, coraggio decisionale e spinta travolgente.", "de": "Schneller Start, Entscheidungsmut und mitreißender Vorwärtsdrang.", "ar": "بداية سريعة وجرأة في القيادة وطاقة متجددة.", "tr": "Hızlı başlangıç, cesur liderlik ve güçlü ileri ivme."},
    },
    ("fire", "fixed"): {
        "title": {"ru": "Магнит харизмы", "en": "Charismatic Anchor", "es": "Faro de Carisma", "pt": "Farol de Carisma", "fr": "Rayonnement Stable", "it": "Faro di Carisma", "de": "Charismatischer Gestalter", "ar": "محور الكاريزما", "tr": "Karizma Odağı"},
        "sub": {"ru": "Сильная воля, яркий стиль и верность своим амбициям.", "en": "Steadfast willpower, expressive presence, and sustained creative pride.", "es": "Voluntad firme, presencia magnética y fidelidad a tus metas.", "pt": "Vontade firme, presença marcante e foco criativo constante.", "fr": "Volonté tenace, présence lumineuse et constance créative.", "it": "Volontà salda, presenza luminosa e fedeltà ai propri ideali.", "de": "Starker Wille, ausdrucksvolle Präsenz und verlässlicher Stolz.", "ar": "إرادة صلبة وحضور لافت وثبات على الطموح.", "tr": "Güçlü irade, etkileyici duruş ve kararlı yaratıcı tutku."},
    },
    ("fire", "mutable"): {
        "title": {"ru": "Исследователь горизонтов", "en": "Horizon Explorer", "es": "Explorador de Horizontes", "pt": "Explorador de Horizontes", "fr": "Explorateur d’Horizons", "it": "Esploratore d’Orizzonti", "de": "Horizont-Entdecker", "ar": "مستكشف الآفاق", "tr": "Ufuk Kaşifi"},
        "sub": {"ru": "Азарт новизны, широта взгляда и движение к смыслу.", "en": "Hunger for discovery, wide perspective, and agile enthusiasm.", "es": "Sed de aventura, visión amplia y entusiasmo adaptable.", "pt": "Sede de descobertas, visão ampla e entusiasmo ágil.", "fr": "Soif de découverte, vue large et enthousiasme mobile.", "it": "Sete di scoperta, visione ampia ed entusiasmo agile.", "de": "Entdeckergeist, Weitblick und begeisterungsfähige Wendigkeit.", "ar": "شغف بالتجديد ورؤية واسعة وحماس متكيف.", "tr": "Keşif açlığı, geniş vizyon ve esnek coşku."},
    },
    ("earth", "cardinal"): {
        "title": {"ru": "Архитектор результата", "en": "Outcome Architect", "es": "Arquitecto de Logros", "pt": "Arquiteto de Metas", "fr": "Architecte du Résultat", "it": "Architetto del Risultato", "de": "Ergebnis-Architekt", "ar": "مهندس الإنجاز", "tr": "Sonuç Mimarı"},
        "sub": {"ru": "Стратегическая выдержка, порядок и опора на реальные вершины.", "en": "Strategic endurance, structured ambition, and tangible milestones.", "es": "Disciplina estratégica, orden claro y metas tangibles.", "pt": "Disciplina estratégica, estrutura e foco em conquistas reais.", "fr": "Rigueur stratégique, structure nette et objectifs tangibles.", "it": "Disciplina strategica, struttura chiara e traguardi concreti.", "de": "Strategische Ausdauer, klare Ordnung und greifbare Erfolge.", "ar": "انضباط استراتيجي وتنظيم واضح وإنجازات ملموسة.", "tr": "Stratejik dayanıklılık, net düzen ve somut hedefler."},
    },
    ("earth", "fixed"): {
        "title": {"ru": "Хранитель мастерства", "en": "Steadfast Craftsman", "es": "Maestro de la Constancia", "pt": "Mestre da Constância", "fr": "Gardien de Maîtrise", "it": "Custode della Maestria", "de": "Meister der Beständigkeit", "ar": "حارس الإتقان", "tr": "Ustalık Bekçisi"},
        "sub": {"ru": "Глубокая устойчивость, качество без суеты и чувство ценности.", "en": "Calm durability, sensory quality, and unshakeable follow-through.", "es": "Solidez serena, sentido de calidad y constancia inquebrantable.", "pt": "Solidez calma, senso estético prático e persistência firme.", "fr": "Solidité sereine, goût de la qualité et ténacité tranquille.", "it": "Solidità serena, senso della qualità e tenacia incrollabile.", "de": "Ruhige Standfestigkeit, Qualitätsbewusstsein und langer Atem.", "ar": "ثبات رصين وحس جودة عالٍ واستمرارية لا تتزعزع.", "tr": "Sakin sağlamlık, kalite duygusu ve sarsılmaz devamlılık."},
    },
    ("earth", "mutable"): {
        "title": {"ru": "Ювелир точности", "en": "Precision Specialist", "es": "Estratega del Detalle", "pt": "Especialista em Precisão", "fr": "Orfèvre du Détail", "it": "Maestro della Precisione", "de": "Präzisions-Spezialist", "ar": "خبير الدقة", "tr": "Hassasiyet Uzmanı"},
        "sub": {"ru": "Системный ум, умение оттачивать мастерство и видеть мелочи.", "en": "Analytical clarity, practical refinement, and sharp pattern mastery.", "es": "Mente analítica, mejora continua y dominio práctico del detalle.", "pt": "Mente analítica, refinamento prático e domínio dos detalhes.", "fr": "Esprit analytique, sens pratique affiné et maîtrise du détail.", "it": "Mente analitica, miglioramento continuo e cura del dettaglio.", "de": "Analytische Klarheit, praktische Feinabstimmung und Detailblick.", "ar": "ذهن تحليلي وقدرة عالية على صقل المهارات وإتقان التفاصيل.", "tr": "Analitik netlik, pratik incelik ve detay hakimiyeti."},
    },
    ("air", "cardinal"): {
        "title": {"ru": "Дипломат связей", "en": "Strategic Connector", "es": "Conector Estratégico", "pt": "Articulador Estratégico", "fr": "Stratège Relationnel", "it": "Connettore Strategico", "de": "Strategischer Verbinder", "ar": "صانع التحالفات", "tr": "Stratejik Bağlayıcı"},
        "sub": {"ru": "Живой ум, баланс интересов и умение договариваться красиво.", "en": "Social intelligence, graceful balance, and initiative through people.", "es": "Inteligencia social, equilibrio y talento para crear acuerdos.", "pt": "Inteligência social, equilíbrio elegante e iniciativa em parcerias.", "fr": "Intelligence sociale, sens de l’équilibre et initiative relationnelle.", "it": "Intelligenza sociale, equilibrio e talento nelle alleanze.", "de": "Soziale Intelligenz, Balancegefühl und Initiative durch Austausch.", "ar": "ذكاء اجتماعي وتوازن راقٍ ومبادرة عبر الشراكات.", "tr": "Sosyal zeka, zarif denge ve insanlarla güçlü uyum."},
    },
    ("air", "fixed"): {
        "title": {"ru": "Новатор систем", "en": "Systems Visionary", "es": "Visionario Independiente", "pt": "Visionário de Sistemas", "fr": "Visionnaire Systémique", "it": "Visionario Indipendente", "de": "System-Visionär", "ar": "مبتكر الأنظمة", "tr": "Sistem Vizyoneri"},
        "sub": {"ru": "Независимость мышления, нестандартные решения и взгляд в будущее.", "en": "Independent mind, inventive logic, and original long-term perspective.", "es": "Mente independiente, lógica original y mirada adelantada.", "pt": "Pensamento autônomo, lógica inventiva e visão de futuro.", "fr": "Esprit libre, logique inventive et regard tourné vers demain.", "it": "Mente autonoma, logica originale e sguardo sul futuro.", "de": "Unabhängiger Geist, originelle Logik und klarer Weitblick.", "ar": "تفكير مستقل ومنطق ابتكاري ونظرة مستقبلية متفردة.", "tr": "Bağımsız düşünce, özgün mantık ve geleceğe odaklı vizyon."},
    },
    ("air", "mutable"): {
        "title": {"ru": "Мастер потока идей", "en": "Agile Communicator", "es": "Mente en Movimiento", "pt": "Comunicador Versátil", "fr": "Esprit Mobile & Curieux", "it": "Mente Agile & Curiosa", "de": "Ideen-Jongleur", "ar": "سريع البديهة", "tr": "Çevik İletişimci"},
        "sub": {"ru": "Молниеносная реакция, любознательность и лёгкость переключения.", "en": "Rapid curiosity, mental agility, and effortless versatility.", "es": "Curiosidad veloz, agilidad mental y versatilidad natural.", "pt": "Curiosidade ágil, raciocínio leve e versatilidade natural.", "fr": "Curiosité vive, agilité mentale et polyvalence fluide.", "it": "Curiosità rapida, prontezza mentale e versatilità naturale.", "de": "Schnelle Neugier, geistige Wendigkeit und mühelose Vielseitigkeit.", "ar": "فضول سريع وخفة ذهنية وقدرة فائقة على التنقل بين الأفكار.", "tr": "Hızlı merak, zihinsel çeviklik ve zahmetsiz çok yönlülük."},
    },
    ("water", "cardinal"): {
        "title": {"ru": "Защитник и созидатель", "en": "Intuitive Protector", "es": "Guardián Intuitivo", "pt": "Guardião Intuitivo", "fr": "Protecteur Intuitif", "it": "Custode Intuitivo", "de": "Intuitiver Beschützer", "ar": "الحامي الحدسي", "tr": "Sezgisel Koruyucu"},
        "sub": {"ru": "Глубокое чутьё, забота о своих и верность внутренним ценностям.", "en": "Protective instinct, emotional radar, and loyal care for inner peace.", "es": "Instinto protector, radar emocional y lealtad hacia tu entorno.", "pt": "Instinto protetor, radar emocional e cuidado fiel com os seus.", "fr": "Instinct protecteur, radar affectif fin et fidélité profonde.", "it": "Istinto protettivo, radar emotivo e cura fedele degli affetti.", "de": "Schutzinstinkt, feines Bauchgefühl und loyale Fürsorge.", "ar": "حدس وقائي قوي واهتمام مخلص بالمحيط القريب.", "tr": "Koruyucu içgüdü, güçlü duygu radarı ve yakınlarına derin sadakat."},
    },
    ("water", "fixed"): {
        "title": {"ru": "Глубокий трансформатор", "en": "Deep Transformer", "es": "Alquimista Profundo", "pt": "Estrategista Profundo", "fr": "Alchimiste Intense", "it": "Alchimista Profondo", "de": "Tiefen-Stratege", "ar": "صانع التحول العميق", "tr": "Derin Dönüştürücü"},
        "sub": {"ru": "Мощная концентрация, интуиция сути и готовность идти до конца.", "en": "Laser concentration, X-ray intuition, and fearless emotional depth.", "es": "Concentración total, intuición penetrante y entrega sin medias tintas.", "pt": "Concentração intensa, intuição cirúrgica e profundidade emocional.", "fr": "Concentration intense, intuition perçante et profondeur sans concession.", "it": "Concentrazione totale, intuito acuto e profondità autentica.", "de": "Hohe Konzentration, scharfe Intuition und unerschrockene Tiefe.", "ar": "تركيز عميق وحدس نافذ وشغف لا يقبل الحلول الوسط.", "tr": "Lazer odak, keskin sezgi ve cesur duygusal derinlik."},
    },
    ("water", "mutable"): {
        "title": {"ru": "Эмпат-творец", "en": "Intuitive Creator", "es": "Creador Empático", "pt": "Criador Intuitivo", "fr": "Créateur Sensible", "it": "Creatore Empatico", "de": "Feinfühliger Gestalter", "ar": "المبدع المرهف", "tr": "Empatik Yaratıcı"},
        "sub": {"ru": "Тонкое воображение, пластичность ритма и чувство атмосферы.", "en": "Rich imagination, subtle emotional flow, and natural atmospheric sense.", "es": "Imaginación viva, fluidez sensible y percepción sutil del entorno.", "pt": "Imaginação rica, fluidez sensível e percepção sutil de ritmos.", "fr": "Imagination riche, fluidité sensible et perception fine des ambiances.", "it": "Immaginazione viva, fluidità emotiva e senso raffinato dell’atmosfera.", "de": "Lebhafte Fantasie, fließende Anpassung und feines Gespür für Stimmungen.", "ar": "خيال خصب وانسيابية عاطفية وإحساس مرهف بالأجواء.", "tr": "Zengin hayal gücü, akıcı uyum ve güçlü atmosfer hissi."},
    },
}


def _load_catalogs() -> Dict[str, List[Dict[str, Any]]]:
    loaded: Dict[str, List[Dict[str, Any]]] = {}
    for topic in SUPPORTED_TOPICS:
        path = CATALOG_DIR / f"{topic}.json"
        if path.exists():
            with open(path, "r", encoding="utf-8") as fh:
                loaded[topic] = json.load(fh)
        else:
            loaded[topic] = []
    return loaded


_CATALOGS: Dict[str, List[Dict[str, Any]]] = _load_catalogs()


def _load_vocation_lift() -> Dict[str, Any]:
    path = CATALOG_DIR / "vocation_lift_v6.json"
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            pass
    return {}


_VOCATION_LIFT: Dict[str, Any] = _load_vocation_lift()


def _extract_chart_lift_features(sig: Dict[str, Any]) -> Set[str]:
    feats: Set[str] = set()
    pmap = sig.get("planet_map") or {}
    for pn in PERSONAL_SOCIAL_PLANETS:
        p = pmap.get(pn)
        if p:
            feats.add(f"PS:{pn}:{p.get('sign')}")
    feats.add(f"EL:{sig.get('dominant_element')}")
    feats.add(f"MD:{sig.get('dominant_modality')}")
    has_time = bool(sig.get("has_birth_time"))
    for asp in (sig.get("all_aspects") or []):
        if float(asp.get("orb") or 99.0) <= 5.0:
            a, b = sorted((str(asp["p1"]), str(asp["p2"])))
            if not has_time and ("Ascendant" in (a, b) or "Medium_Coeli" in (a, b)):
                continue
            feats.add(f"ASP:{a}:{asp['aspect']}:{b}")
    voc = sig.get("vocation") or {}
    for pn, (dt, _) in (voc.get("dignity_map") or {}).items():
        if pn in PERSONAL_SOCIAL_PLANETS:
            feats.add(f"DIG:{pn}:{dt}")
    if has_time:
        feats.add(f"MC:{sig.get('mc_sign')}")
        feats.add(f"ASC:{sig.get('asc_sign')}")
        feats.add(f"RMC_H:{voc.get('r_mc_house')}")
        feats.add(f"RMC_P:{voc.get('r_mc_mod')}")
        feats.add(f"R1_H:{voc.get('r1_house')}")
        feats.add(f"R2_H:{voc.get('r2_house')}")
        feats.add(f"R6_H:{voc.get('r6_house')}")
        for hn, plist in (voc.get("planets_in_house") or {}).items():
            for pn in plist:
                feats.add(f"PIH:{pn}:H{hn}")
        for lk in (voc.get("house_links") or {}).keys():
            feats.add(f"HL:{lk}")
        for sh in (voc.get("stellium_houses") or []):
            feats.add(f"ST:H{sh}")
        for cp, _ in (voc.get("mc_conj") or []):
            feats.add(f"MCC:{cp}")
        for ap, _ in (voc.get("asc_conj") or []):
            feats.add(f"ASCC:{ap}")
    return feats


def _compute_cluster_lift_norm(sig: Dict[str, Any], lift_src: Optional[Dict[str, Any]] = None) -> Dict[str, float]:
    src = lift_src if lift_src is not None else _VOCATION_LIFT
    mode = "full" if sig.get("has_birth_time") else "cosmo"
    block = src.get(mode) or {}
    priors = block.get("priors") or {}
    wmaps = block.get("weights") or {}
    if not priors or not wmaps:
        return {}
    feats = _extract_chart_lift_features(sig)
    raw_cl: Dict[str, float] = {}
    for cl, pr in priors.items():
        wm = wmaps.get(cl) or {}
        raw_cl[cl] = float(pr) + sum(float(wm.get(ft, 0.0)) for ft in feats)
    mn, mx = min(raw_cl.values()), max(raw_cl.values())
    span = max(mx - mn, 1e-6)
    return {cl: (val - mn) / span for cl, val in raw_cl.items()}


def _pick_lang(i18n_map: Optional[Dict[str, str]], lang: str) -> str:
    if not isinstance(i18n_map, dict):
        return ""
    if lang in i18n_map and i18n_map[lang]:
        return str(i18n_map[lang])
    if "en" in i18n_map and i18n_map["en"]:
        return str(i18n_map["en"])
    for val in i18n_map.values():
        if val:
            return str(val)
    return ""


def _aspect_diff(lon1: float, lon2: float) -> float:
    d = abs((lon1 - lon2) % 360.0)
    return 360.0 - d if d > 180.0 else d


def _compute_chart_signature(
    birth_date: str,
    birth_time: Optional[str],
    has_birth_time: bool,
    lat: float,
    lon: float,
    tz: Optional[str],
    tz_offset: Optional[float],
    house_system: Optional[str],
    node_type: Optional[str],
) -> Dict[str, Any]:
    effective_time = birth_time.strip() if (has_birth_time and birth_time and birth_time.strip()) else "12:00"
    if tz_offset is not None:
        tz_val = str(round(float(tz_offset), 4))
    else:
        tz_val = (tz or "UTC").strip() or "UTC"

    hsys_cfg = determine_house_system(lat, sanitize_house_system(house_system or "P"))
    hsys_code = hsys_cfg.house_system_code

    inp = BirthInput(
        name="MatchUser",
        date=norm_date(birth_date),
        time=effective_time,
        tz=tz_val,
        lat=float(lat),
        lon=float(lon),
        house_system=hsys_code,
        node_type=(node_type or "true"),
    )
    jd_utc = get_utc_jd_from_input(inp)
    tz_meta = compute_tz_metadata(
        date_str=norm_date(birth_date),
        time_str=effective_time,
        tz_str=tz,
        lat=float(lat),
        lon=float(lon),
        utc_offset_override=tz_offset,
    )
    planets_list, houses_list, _ = _build_swe_chart(jd_utc, float(lat), float(lon), hsys_code, inp.node_type)

    planet_map: Dict[str, Dict[str, Any]] = {
        str(p["name"]): p for p in planets_list if p.get("name") in CORE_PLANETS or p.get("name") in ("Ascendant", "Medium_Coeli")
    }

    elem_totals: Dict[str, float] = {"fire": 0.0, "earth": 0.0, "air": 0.0, "water": 0.0}
    mod_totals: Dict[str, float] = {"cardinal": 0.0, "fixed": 0.0, "mutable": 0.0}
    sign_counts: Dict[str, int] = {}

    for pname, base_w in PLANET_BASE_WEIGHTS.items():
        p = planet_map.get(pname)
        if not p:
            continue
        sgn = str(p.get("sign") or "Ari")
        elem = SIGN_TO_ELEMENT.get(sgn, "fire")
        mod = SIGN_TO_MODALITY.get(sgn, "cardinal")
        elem_totals[elem] += base_w
        mod_totals[mod] += base_w
        sign_counts[sgn] = sign_counts.get(sgn, 0) + 1

    if has_birth_time:
        for angle_name, angle_w in (("Ascendant", 1.6), ("Medium_Coeli", 1.0)):
            p = planet_map.get(angle_name)
            if p:
                sgn = str(p.get("sign") or "Ari")
                elem_totals[SIGN_TO_ELEMENT.get(sgn, "fire")] += angle_w
                mod_totals[SIGN_TO_MODALITY.get(sgn, "cardinal")] += angle_w

    elem_sum = sum(elem_totals.values()) or 1.0
    mod_sum = sum(mod_totals.values()) or 1.0
    elem_shares = {k: round(v / elem_sum, 4) for k, v in elem_totals.items()}
    mod_shares = {k: round(v / mod_sum, 4) for k, v in mod_totals.items()}

    # Stelliums (3+ core planets in a sign)
    stellium_signs = [s for s, c in sign_counts.items() if c >= 3]

    # House activations & rulers (ONLY when has_birth_time is True!)
    house_scores: Dict[int, float] = {h: 0.0 for h in range(1, 13)}
    house_planet_counts: Dict[int, int] = {h: 0 for h in range(1, 13)}
    house_rulers: Dict[int, int] = {}
    house_ruler_planets: Dict[int, str] = {}
    mc_sign = "Ari"
    asc_sign = "Ari"

    if has_birth_time:
        for pname, base_w in PLANET_BASE_WEIGHTS.items():
            p = planet_map.get(pname)
            if not p:
                continue
            h_num = int(p.get("house") or 1)
            house_scores[h_num] = house_scores.get(h_num, 0.0) + base_w
            house_planet_counts[h_num] = house_planet_counts.get(h_num, 0) + 1

        asc_p = planet_map.get("Ascendant")
        mc_p = planet_map.get("Medium_Coeli")
        if asc_p:
            asc_sign = str(asc_p.get("sign") or "Ari")
        if mc_p:
            mc_sign = str(mc_p.get("sign") or "Ari")

        for h in houses_list:
            h_num = int(h.get("house") or 1)
            s_id = int(h.get("sign_id") or 0)
            ruler_name = SIGN_RULERS_BY_ID.get(s_id, "Mars")
            ruler_p = planet_map.get(ruler_name)
            if ruler_p:
                house_rulers[h_num] = int(ruler_p.get("house") or 1)
                house_ruler_planets[h_num] = ruler_name

    # Pairwise aspects (strict <= 6.0 deg orb among CORE_PLANETS; include ASC/MC only if has_birth_time)
    aspect_names = sorted(CORE_PLANETS)
    if has_birth_time:
        aspect_names = aspect_names + ["Ascendant", "Medium_Coeli"]

    aspects_lookup: Dict[Tuple[str, str], Dict[str, Any]] = {}
    all_aspects: List[Dict[str, Any]] = []

    for i in range(len(aspect_names)):
        p1_name = aspect_names[i]
        p1 = planet_map.get(p1_name)
        if not p1:
            continue
        lon1 = float(p1.get("abs_pos") or 0.0)
        for j in range(i + 1, len(aspect_names)):
            p2_name = aspect_names[j]
            p2 = planet_map.get(p2_name)
            if not p2:
                continue
            lon2 = float(p2.get("abs_pos") or 0.0)
            sep = _aspect_diff(lon1, lon2)
            best_asp: Optional[Tuple[str, float]] = None
            for asp_name, target_deg in MAJOR_ASPECT_ANGLES.items():
                orb = abs(sep - target_deg)
                if orb <= 6.0:
                    if best_asp is None or orb < best_asp[1]:
                        best_asp = (asp_name, orb)
            if best_asp is not None:
                asp_name, orb = best_asp
                rec = {
                    "p1": p1_name,
                    "p2": p2_name,
                    "aspect": asp_name,
                    "orb": round(orb, 2),
                }
                aspects_lookup[(p1_name, p2_name)] = rec
                aspects_lookup[(p2_name, p1_name)] = rec
                all_aspects.append(rec)

    all_aspects.sort(key=lambda a: (0 if (a["p1"] in ("Sun", "Moon") or a["p2"] in ("Sun", "Moon")) else 1, a["orb"]))

    vocation_profile = extract_vocation_profile(
        planet_map=planet_map,
        houses_list=houses_list,
        all_aspects=all_aspects,
        mc_sign=mc_sign,
        asc_sign=asc_sign,
        has_birth_time=has_birth_time,
    )

    return {
        "precision_level": "full" if has_birth_time else "cosmogram",
        "has_birth_time": has_birth_time,
        "house_system_used": hsys_cfg.system_name,
        "house_system_code": hsys_code,
        "is_system_auto_switched": bool(hsys_cfg.is_auto_switched),
        "resolved_utc_offset": tz_meta["resolved_utc_offset"],
        "utc_source": tz_meta["utc_source"],
        "tz_warning": tz_meta["tz_warning"],
        "planet_map": planet_map,
        "elem_shares": elem_shares,
        "mod_shares": mod_shares,
        "dominant_element": max(elem_shares.items(), key=lambda kv: kv[1])[0],
        "dominant_modality": max(mod_shares.items(), key=lambda kv: kv[1])[0],
        "stellium_signs": stellium_signs,
        "house_scores": house_scores,
        "house_planet_counts": house_planet_counts,
        "house_rulers": house_rulers,
        "house_ruler_planets": house_ruler_planets,
        "asc_sign": asc_sign,
        "mc_sign": mc_sign,
        "aspects_lookup": aspects_lookup,
        "all_aspects": all_aspects,
        "vocation": vocation_profile,
    }


def extract_vocation_profile(
    *,
    planet_map: Dict[str, Dict[str, Any]],
    houses_list: List[Dict[str, Any]],
    all_aspects: List[Dict[str, Any]],
    mc_sign: str,
    asc_sign: str,
    has_birth_time: bool,
) -> Dict[str, Any]:
    """Extracts deep structural vocation signals (< 2 ms) from SWE planets/houses."""
    # Personal & social dignities ONLY (strictly excludes Uranus, Neptune, Pluto)
    domiciles: List[Dict[str, Any]] = []
    exaltations: List[Dict[str, Any]] = []
    dignity_map: Dict[str, Tuple[str, int]] = {}
    for pname in PERSONAL_SOCIAL_PLANETS:
        p = planet_map.get(pname)
        if not p:
            continue
        sgn = str(p.get("sign") or "")
        h_num = int(p.get("house") or 1)
        digs = PERSONAL_DIGNITIES.get(pname) or {}
        if sgn in digs.get("domicile", ()):
            domiciles.append({"planet": pname, "sign": sgn, "house": h_num})
            dignity_map[pname] = ("domicile", h_num)
        elif sgn in digs.get("exaltation", ()):
            exaltations.append({"planet": pname, "sign": sgn, "house": h_num})
            dignity_map[pname] = ("exaltation", h_num)

    aspects_5_lookup: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for asp in all_aspects:
        if float(asp.get("orb", 99.0)) <= 5.0:
            p1, p2 = asp["p1"], asp["p2"]
            prev = aspects_5_lookup.get((p1, p2))
            if prev is None or asp["orb"] < prev["orb"]:
                aspects_5_lookup[(p1, p2)] = asp
                aspects_5_lookup[(p2, p1)] = asp

    if not has_birth_time:
        return {
            "domiciles": domiciles,
            "exaltations": exaltations,
            "dignity_map": dignity_map,
            "aspects_5_lookup": aspects_5_lookup,
            "house_links": {},
            "house_link_reasons": {},
            "planets_in_house": {},
            "stellium_houses": [],
            "paired_personal_houses": [],
            "mc_conj": [],
            "asc_conj": [],
            "mc_aspects": [],
            "r_mc_aspects": [],
            "r_mc_mod": None,
            "r_mc_house": None,
            "r10_house": None,
            "r6_house": None,
            "r2_house": None,
            "r1_house": None,
            "tyl_chain": [],
            "final_dispositor": None,
            "mutual_receptions": [],
        }

    houses_by_num: Dict[int, Dict[str, Any]] = {}
    for h in houses_list:
        hn = int(h.get("house") or 0)
        if 1 <= hn <= 12:
            houses_by_num[hn] = h

    house_mod_ruler: Dict[int, str] = {}
    house_trad_ruler: Dict[int, str] = {}
    ruler_houses_mod: Dict[int, Optional[int]] = {}
    ruler_houses_trad: Dict[int, Optional[int]] = {}
    for hn in range(1, 13):
        csign = str((houses_by_num.get(hn) or {}).get("sign") or "Ari")[:3]
        mr = MODERN_RULERS.get(csign, "Mars")
        tr = TRAD_RULERS.get(csign, mr)
        house_mod_ruler[hn] = mr
        house_trad_ruler[hn] = tr
        ruler_houses_mod[hn] = int((planet_map.get(mr) or {}).get("house") or 0) or None
        ruler_houses_trad[hn] = int((planet_map.get(tr) or {}).get("house") or 0) or None

    mc_obj = planet_map.get("Medium_Coeli") or {}
    asc_obj = planet_map.get("Ascendant") or {}
    mc_house = int(mc_obj.get("house") or 10)
    r_mc_mod = MODERN_RULERS.get(mc_sign[:3], "Saturn")
    r_mc_trad = TRAD_RULERS.get(mc_sign[:3], r_mc_mod)
    r_mc_house = int((planet_map.get(r_mc_mod) or {}).get("house") or 0) or None

    # Noel Tyl MC dispositor chain & mutual receptions
    tyl_chain: List[Dict[str, Any]] = []
    visited: Set[str] = set()
    curr = r_mc_mod
    final_dispositor: Optional[str] = None
    mutual_receptions: List[Tuple[str, str]] = []
    for _ in range(10):
        po = planet_map.get(curr)
        if not po:
            break
        sgn = str(po.get("sign") or "Ari")[:3]
        hn = int(po.get("house") or 1)
        tyl_chain.append({"planet": curr, "sign": sgn, "house": hn})
        nxt = MODERN_RULERS.get(sgn, curr)
        if nxt == curr:
            final_dispositor = curr
            break
        nxt_o = planet_map.get(nxt)
        if nxt_o and MODERN_RULERS.get(str(nxt_o.get("sign") or "Ari")[:3]) == curr:
            pair = tuple(sorted((curr, nxt)))
            if pair not in mutual_receptions:
                mutual_receptions.append(pair)  # type: ignore[arg-type]
        if curr in visited:
            break
        visited.add(curr)
        curr = nxt

    # Planets in houses & stelliums (CORE_PLANETS)
    planets_in_house: Dict[int, List[str]] = {h: [] for h in range(1, 13)}
    for pname in CORE_PLANETS:
        po = planet_map.get(pname)
        if not po:
            continue
        hn = int(po.get("house") or 0)
        if 1 <= hn <= 12:
            planets_in_house[hn].append(pname)

    stellium_houses = [h for h, pls in planets_in_house.items() if len(pls) >= 3]
    personal_5 = {"Sun", "Moon", "Mercury", "Venus", "Mars"}
    paired_personal_houses = [
        h for h, pls in planets_in_house.items() if sum(1 for p in pls if p in personal_5) >= 2
    ]

    # Angular conjunctions <= 8.0 deg (with linear orb decay)
    mc_lon = float(mc_obj.get("abs_pos") or 0.0)
    asc_lon = float(asc_obj.get("abs_pos") or 0.0)
    mc_conj: List[Tuple[str, float]] = []
    asc_conj: List[Tuple[str, float]] = []
    mc_aspects: List[Dict[str, Any]] = []
    r_mc_aspects: List[Dict[str, Any]] = []

    angle_defs = (
        ("conjunction", 0.0),
        ("sextile", 60.0),
        ("square", 90.0),
        ("trine", 120.0),
        ("opposition", 180.0),
    )
    for pname in CORE_PLANETS:
        po = planet_map.get(pname)
        if not po:
            continue
        plon = float(po.get("abs_pos") or 0.0)
        sep_mc = _aspect_diff(plon, mc_lon)
        if sep_mc <= 8.0:
            mc_conj.append((pname, round(sep_mc, 2)))
        for aname, tdeg in angle_defs:
            orb = abs(sep_mc - tdeg)
            if orb <= 5.0:
                mc_aspects.append({"planet": pname, "aspect": aname, "orb": round(orb, 2)})
        sep_asc = _aspect_diff(plon, asc_lon)
        if sep_asc <= 8.0:
            asc_conj.append((pname, round(sep_asc, 2)))

    if mc_obj and asc_obj:
        sep_ma = _aspect_diff(mc_lon, asc_lon)
        for aname, tdeg in angle_defs:
            orb = abs(sep_ma - tdeg)
            if orb <= 5.0:
                mc_aspects.append({"planet": "Ascendant", "aspect": aname, "orb": round(orb, 2)})

    for asp in all_aspects:
        if float(asp.get("orb", 99.0)) <= 6.0:
            if asp["p1"] == r_mc_mod or asp["p2"] == r_mc_mod:
                other = asp["p2"] if asp["p1"] == r_mc_mod else asp["p1"]
                r_mc_aspects.append({"planet": other, "aspect": asp["aspect"], "orb": asp["orb"]})

    mc_conj.sort(key=lambda x: x[1])
    asc_conj.sort(key=lambda x: x[1])
    mc_aspects.sort(key=lambda x: x["orb"])
    r_mc_aspects.sort(key=lambda x: x["orb"])

    # House linkage matrix (rulers + <=5 deg aspects between rulers)
    def _rulers_set(h: int) -> Tuple[Set[str], Set[str]]:
        mods = {house_mod_ruler[h]}
        trads = {house_trad_ruler[h]}
        if h == 10:
            mods.add(r_mc_mod)
            trads.add(r_mc_trad)
        return mods, trads

    house_links: Dict[str, float] = {}
    house_link_reasons: Dict[str, List[Dict[str, Any]]] = {}

    for a, b in VOCATION_LINK_PAIRS:
        ma, ta = _rulers_set(a)
        mb, tb = _rulers_set(b)
        all_a = ma | ta
        all_b = mb | tb
        best_w = 0.0
        reasons: List[Dict[str, Any]] = []

        for r in all_a:
            rh = int((planet_map.get(r) or {}).get("house") or 0)
            if rh == b:
                w = 1.0 if r in ma else 0.78
                best_w = max(best_w, w)
                reasons.append({"kind": "ruler_in", "from": a, "to": b, "planet": r})
        for r in all_b:
            rh = int((planet_map.get(r) or {}).get("house") or 0)
            if rh == a:
                w = 1.0 if r in mb else 0.78
                best_w = max(best_w, w)
                reasons.append({"kind": "ruler_in", "from": b, "to": a, "planet": r})

        for r1 in all_a:
            for r2 in all_b:
                if r1 == r2:
                    w = 0.85 if (r1 in ma and r2 in mb) else 0.7
                    best_w = max(best_w, w)
                    real_h = int((planet_map.get(r1) or {}).get("house") or 0)
                    reasons.append({"kind": "co_ruler", "from": a, "to": b, "planet": r1, "real_house": real_h})
                else:
                    asp = aspects_5_lookup.get((r1, r2))
                    if asp:
                        orb = float(asp["orb"])
                        w = (0.95 if orb <= 3.0 else 0.82) * (1.0 if (r1 in ma and r2 in mb) else 0.8)
                        best_w = max(best_w, w)
                        reasons.append({
                            "kind": "aspect",
                            "p1": r1,
                            "p2": r2,
                            "aspect": asp["aspect"],
                            "orb": orb,
                        })

        if best_w > 0.0:
            key = f"{a}-{b}"
            house_links[key] = round(best_w, 3)
            house_link_reasons[key] = reasons

    has_2_6_10_chain = sum(1 for k in ("2-6", "2-10", "6-10") if k in house_links) >= 2
    has_2_6_10_triad = all(k in house_links for k in ("2-6", "2-10", "6-10"))

    return {
        "domiciles": domiciles,
        "exaltations": exaltations,
        "dignity_map": dignity_map,
        "aspects_5_lookup": aspects_5_lookup,
        "house_links": house_links,
        "house_link_reasons": house_link_reasons,
        "has_2_6_10_chain": has_2_6_10_chain,
        "has_2_6_10_triad": has_2_6_10_triad,
        "planets_in_house": planets_in_house,
        "stellium_houses": stellium_houses,
        "paired_personal_houses": paired_personal_houses,
        "mc_conj": mc_conj,
        "asc_conj": asc_conj,
        "mc_aspects": mc_aspects,
        "r_mc_aspects": r_mc_aspects,
        "mc_house": mc_house,
        "r_mc_mod": r_mc_mod,
        "r_mc_trad": r_mc_trad,
        "r_mc_house": r_mc_house,
        "r10_mod": house_mod_ruler[10],
        "r10_house": ruler_houses_mod[10],
        "r6_house": ruler_houses_mod[6],
        "r2_house": ruler_houses_mod[2],
        "r1_house": ruler_houses_mod[1],
        "tyl_chain": tyl_chain,
        "final_dispositor": final_dispositor,
        "mutual_receptions": mutual_receptions,
    }


def _score_catalog_item(item: Dict[str, Any], sig: Dict[str, Any]) -> Tuple[float, float, List[str]]:
    """
    Returns (total_score, friction_score, matched_factor_tags).
    Strictly disables house_focus / MC / ASC in cosmogram mode!
    """
    weights = item.get("weights") or {}
    elem_w = weights.get("elements") or {}
    mod_w = weights.get("modalities") or {}
    ps_w = weights.get("planet_signs") or {}
    hf_w = weights.get("house_focus") or {}
    bonuses = weights.get("aspect_bonuses") or []
    penalties = weights.get("aspect_penalties") or []

    has_time = sig["has_birth_time"]
    elem_shares = sig["elem_shares"]
    mod_shares = sig["mod_shares"]
    planet_map = sig["planet_map"]
    aspects_lookup = sig["aspects_lookup"]

    matched_tags: List[str] = []

    # 1. Element alignment (capped at 0.88 so single factor cannot run away)
    elem_raw = sum(float(elem_shares.get(e, 0.0)) * float(elem_w.get(e, 0.3)) for e in ("fire", "earth", "air", "water"))
    max_elem_w = max((float(elem_w.get(e, 0.3)) for e in ("fire", "earth", "air", "water")), default=1.0) or 1.0
    elem_norm = min(0.88, elem_raw / max_elem_w)

    # 2. Modality alignment (capped at 0.88)
    mod_raw = sum(float(mod_shares.get(m, 0.0)) * float(mod_w.get(m, 0.3)) for m in ("cardinal", "fixed", "mutable"))
    max_mod_w = max((float(mod_w.get(m, 0.3)) for m in ("cardinal", "fixed", "mutable")), default=1.0) or 1.0
    mod_norm = min(0.88, mod_raw / max_mod_w)

    # 3. Planet in Sign alignment (ONLY personal & social planets — never outer generational signs!)
    ps_total = 0.0
    eligible_ps = [(pn, ss) for pn, ss in ps_w.items() if pn not in OUTER_PLANETS and isinstance(ss, dict)]
    ps_possible = max(float(len(eligible_ps)), 1.5)
    for pname, sign_scores in eligible_ps:
        p = planet_map.get(pname)
        if not p:
            continue
        sgn = str(p.get("sign") or "")
        if sgn in sign_scores:
            val = float(sign_scores[sgn])
            if sgn in sig["stellium_signs"]:
                val = min(1.08, val + 0.10)
            ps_total += val
            matched_tags.append(f"{pname}:{sgn}")
        else:
            p_elem = SIGN_TO_ELEMENT.get(sgn)
            if p_elem and any(SIGN_TO_ELEMENT.get(ts) == p_elem for ts in sign_scores.keys()):
                ps_total += 0.25
    ps_norm = min(0.88, ps_total / ps_possible)

    # 4. House focus, rulers, MC & ASC signs (ONLY when has_birth_time is True)
    house_norm = 0.0
    if has_time and isinstance(hf_w, dict):
        target_houses = [int(h) for h in (hf_w.get("houses") or []) if isinstance(h, int)]
        h_scores = sig["house_scores"]
        h_total = sum(h_scores.values()) or 1.0
        house_share = sum(float(h_scores.get(h, 0.0)) for h in target_houses) / h_total
        rulers_boost_w = float(hf_w.get("rulers_boost") or 0.5)
        ruler_hits = 0
        for th in target_houses:
            r_house = sig["house_rulers"].get(th)
            if r_house and r_house in target_houses:
                ruler_hits += 1
                matched_tags.append(f"RulerH{th}->H{r_house}")
        ruler_score = min(1.0, ruler_hits / max(len(target_houses), 1)) * rulers_boost_w

        mc_signs = hf_w.get("mc_signs") or {}
        mc_score = float(mc_signs.get(sig["mc_sign"], 0.0))
        if mc_score > 0:
            matched_tags.append(f"MC:{sig['mc_sign']}")

        asc_signs = hf_w.get("asc_signs") or {}
        asc_score = float(asc_signs.get(sig["asc_sign"], 0.0))
        if asc_score > 0:
            matched_tags.append(f"ASC:{sig['asc_sign']}")

        house_norm = min(0.88, house_share * 1.35 + ruler_score * 0.35 + mc_score * 0.30 + asc_score * 0.25)

    # 5. Aspect bonuses & penalties (denominator min 2 prevents single-aspect spike)
    bonus_acc = 0.0
    for b in bonuses:
        p1, p2 = str(b.get("p1") or ""), str(b.get("p2") or "")
        if not has_time and (p1 in ("Ascendant", "Medium_Coeli") or p2 in ("Ascendant", "Medium_Coeli")):
            continue
        rec = aspects_lookup.get((p1, p2))
        if rec and rec["aspect"] in (b.get("aspects") or []):
            orb_factor = max(0.55, 1.0 - (rec["orb"] / 7.5))
            if float(rec["orb"]) <= 1.0:
                orb_factor *= 1.35
            bonus_acc += float(b.get("weight") or 0.7) * orb_factor
            matched_tags.append(f"{p1}-{rec['aspect']}-{p2}")
    aspect_bonus_norm = min(0.88, bonus_acc / max(float(len(bonuses)), 2.0)) if bonuses else 0.32

    penalty_acc = 0.0
    for pen in penalties:
        p1, p2 = str(pen.get("p1") or ""), str(pen.get("p2") or "")
        if not has_time and (p1 in ("Ascendant", "Medium_Coeli") or p2 in ("Ascendant", "Medium_Coeli")):
            continue
        rec = aspects_lookup.get((p1, p2))
        if rec and rec["aspect"] in (pen.get("aspects") or []):
            orb_factor = max(0.5, 1.0 - (rec["orb"] / 7.5))
            penalty_acc += float(pen.get("weight") or 0.5) * orb_factor
    aspect_penalty_norm = min(1.0, penalty_acc / max(len(penalties), 1)) if penalties else 0.0

    if has_time:
        # Full natal chart weighting (sums to 1.00 before penalty subtraction)
        raw = (
            0.24 * elem_norm
            + 0.14 * mod_norm
            + 0.22 * ps_norm
            + 0.22 * house_norm
            + 0.18 * aspect_bonus_norm
            - 0.14 * aspect_penalty_norm
        )
    else:
        # Cosmogram mode: 0% weight on houses/rulers/MC, 100% redistributed to planets, signs, elements, modalities, aspects
        raw = (
            0.32 * elem_norm
            + 0.18 * mod_norm
            + 0.28 * ps_norm
            + 0.22 * aspect_bonus_norm
            - 0.14 * aspect_penalty_norm
        )

    # Anti-fit signal combines low raw alignment + active aspect friction + opposite element weight
    anti_signal = (1.0 - max(0.0, min(1.0, raw))) + 0.45 * aspect_penalty_norm
    return round(raw, 5), round(anti_signal, 5), matched_tags[:4]


def _compute_vocation_anti_signal(
    raw: float,
    elem_shares: Dict[str, float],
    mod_shares: Dict[str, float],
    elem_w: Dict[str, Any],
    mod_w: Dict[str, Any],
    aspect_penalty_norm: float,
) -> float:
    """Absolute anti-fit from un-debiased raw score, explicit aspect conflicts, and element/modality deficit."""
    req_elems = [e for e, w in elem_w.items() if float(w) >= 0.70]
    elem_covered = sum(float(elem_shares.get(e, 0.0)) for e in req_elems) if req_elems else 0.50
    elem_deficit = max(0.0, 0.36 - elem_covered)

    req_mods = [m for m, w in mod_w.items() if float(w) >= 0.70]
    mod_covered = sum(float(mod_shares.get(m, 0.0)) for m in req_mods) if req_mods else 0.50
    mod_deficit = max(0.0, 0.34 - mod_covered)

    return (
        (1.0 - max(0.0, min(1.0, raw)))
        + 0.65 * aspect_penalty_norm
        + 0.45 * elem_deficit
        + 0.25 * mod_deficit
    )


def _score_vocation_item(
    item: Dict[str, Any],
    sig: Dict[str, Any],
    use_calibration: bool = True,
) -> Tuple[float, float, List[str]]:
    """
    2-contour vocation scoring for `career` & `education`:
    - `has_birth_time=True`: 65% structural vocation (25% MC/H10 + 22% house_links + 10% house_pop + 8% dignities)
                             + 35% cosmogram temperament (elements, modalities, Sun..Saturn signs, <=5 deg aspects)
    - `has_birth_time=False`: 100% cosmogram temperament (no houses/MC/ASC, no outer-planet signs)
    """
    weights = item.get("weights") or {}
    elem_w = weights.get("elements") or {}
    mod_w = weights.get("modalities") or {}
    ps_w = weights.get("planet_signs") or {}
    hf_w = weights.get("house_focus") or {}
    bonuses = weights.get("aspect_bonuses") or []
    penalties = weights.get("aspect_penalties") or []
    vrules = item.get("vocation_rules") or {}

    has_time = sig["has_birth_time"]
    elem_shares = sig["elem_shares"]
    mod_shares = sig["mod_shares"]
    planet_map = sig["planet_map"]
    voc = sig["vocation"]
    aspects_5 = voc["aspects_5_lookup"]
    dignity_map = voc["dignity_map"]

    matched_tags: List[str] = []

    # --- Cosmogram Contour (elements, modalities, Sun..Saturn signs, <=5 deg aspects) ---
    elem_raw = sum(float(elem_shares.get(e, 0.0)) * float(elem_w.get(e, 0.3)) for e in ("fire", "earth", "air", "water"))
    elem_norm = max(0.0, min(1.0, elem_raw))

    mod_raw = sum(float(mod_shares.get(m, 0.0)) * float(mod_w.get(m, 0.3)) for m in ("cardinal", "fixed", "mutable"))
    mod_norm = max(0.0, min(1.0, mod_raw))

    eligible_ps = [(pn, ss) for pn, ss in ps_w.items() if pn in PERSONAL_SOCIAL_PLANETS and isinstance(ss, dict)]
    ps_total = 0.0
    for pname, sign_scores in eligible_ps:
        p = planet_map.get(pname)
        if not p:
            continue
        sgn = str(p.get("sign") or "")
        if sgn in sign_scores:
            val = float(sign_scores[sgn])
            if sgn in sig["stellium_signs"]:
                val = min(1.08, val + 0.08)
            ps_total += val
            matched_tags.append(f"{pname}:{sgn}")
        else:
            p_elem = SIGN_TO_ELEMENT.get(sgn)
            if p_elem and any(SIGN_TO_ELEMENT.get(ts) == p_elem for ts in sign_scores.keys()):
                ps_total += 0.16
    ps_denom = max(float(len(eligible_ps)), 3.2) if not has_time else max(min(float(len(eligible_ps)), 4.0), 2.4)
    ps_norm = min(1.0, ps_total / ps_denom)

    # Strict <= 5.0 deg major aspects
    bonus_acc = 0.0
    for b in bonuses:
        p1, p2 = str(b.get("p1") or ""), str(b.get("p2") or "")
        if not has_time and (p1 in ("Ascendant", "Medium_Coeli") or p2 in ("Ascendant", "Medium_Coeli")):
            continue
        rec = aspects_5.get((p1, p2))
        if rec and rec["aspect"] in [str(a).lower() for a in (b.get("aspects") or [])]:
            orb_factor = max(0.4, 1.0 - (rec["orb"] / 6.2))
            if float(rec["orb"]) <= 1.0:
                orb_factor *= 1.35
            bonus_acc += float(b.get("weight") or 0.7) * orb_factor
            matched_tags.append(f"{p1}-{rec['aspect']}-{p2}")
    aspect_bonus_norm = min(1.0, bonus_acc / max(float(len(bonuses)), 2.2)) if bonuses else 0.18

    penalty_acc = 0.0
    for pen in penalties:
        p1, p2 = str(pen.get("p1") or ""), str(pen.get("p2") or "")
        if not has_time and (p1 in ("Ascendant", "Medium_Coeli") or p2 in ("Ascendant", "Medium_Coeli")):
            continue
        rec = aspects_5.get((p1, p2))
        if rec and rec["aspect"] in [str(a).lower() for a in (pen.get("aspects") or [])]:
            orb_factor = max(0.4, 1.0 - (rec["orb"] / 6.2))
            penalty_acc += float(pen.get("weight") or 0.5) * orb_factor
    aspect_penalty_norm = min(1.0, penalty_acc / max(float(len(penalties)), 1.2)) if penalties else 0.0

    # Personal & social dignities ONLY
    dig_rules = vrules.get("dignity_boost") or {}
    dig_acc = 0.0
    for dp, d_w in dig_rules.items():
        if dp not in PERSONAL_SOCIAL_PLANETS:
            continue
        dinfo = dignity_map.get(dp)
        if not dinfo:
            continue
        dtype, dhouse = dinfo
        mult = 1.0 if dtype == "domicile" else 0.85
        if has_time and dhouse in (1, 2, 6, 7, 10):
            mult *= 1.25
        dig_acc += float(d_w) * mult
        matched_tags.append(f"{dp}:{dtype}")
    dignity_norm = min(1.0, dig_acc / max(sum(float(v) for v in dig_rules.values()) * 0.55, 1.3)) if dig_rules else 0.10

    if not has_time:
        # Contrast-normalize elements & modalities by each item's own peak weight so broad items cannot coast on default high weights
        max_ew = max((float(elem_w.get(e, 0.3)) for e in ("fire", "earth", "air", "water")), default=1.0) or 1.0
        cosmo_elem = min(1.0, elem_raw / max_ew)
        max_mw = max((float(mod_w.get(m, 0.3)) for m in ("cardinal", "fixed", "mutable")), default=1.0) or 1.0
        cosmo_mod = min(1.0, mod_raw / max_mw)
        cosmo_asp = min(1.0, bonus_acc / min(max(float(len(bonuses)), 1.5), 2.4)) if bonuses else 0.18
        raw = (
            0.31 * cosmo_elem
            + 0.14 * cosmo_mod
            + 0.34 * ps_norm
            + 0.14 * cosmo_asp
            + 0.07 * dignity_norm
            - 0.14 * aspect_penalty_norm
        )
        cal = item.get("calibration_cosmo")
        score_val = raw
        if use_calibration and isinstance(cal, dict) and cal.get("std"):
            std_eff = max(float(cal["std"]), 0.085)
            z = (raw - float(cal["mean"])) / std_eff
            z_norm = max(0.02, min(0.99, 0.50 + 0.14 * z))
            score_val = max(0.02, min(0.99, 0.42 * z_norm + 0.58 * min(0.99, raw * 1.25)))
        anti_sig = _compute_vocation_anti_signal(raw, elem_shares, mod_shares, elem_w, mod_w, aspect_penalty_norm)
        return round(score_val, 5), round(anti_sig, 5), matched_tags[:4]

    # --- Structural Vocation Contour (65% total when has_birth_time=True) ---
    # 1. MC Axis & 10th House (25%)
    key_p_in_h = vrules.get("key_planets_in_houses") or {}
    h10_targets = key_p_in_h.get("10") or []
    h10_planets = voc["planets_in_house"].get(10) or []
    h10_match = sum(1.0 for p in h10_planets if p in h10_targets)
    h10_p_score = min(1.0, h10_match / max(min(len(h10_targets), 2), 1.0)) if h10_targets else 0.0
    if h10_match > 0:
        matched_tags.append("H10Planets")

    mc_conj_targets = vrules.get("mc_conjunct_planets") or []
    mc_conj_score = 0.0
    for cp, curb_orb in voc["mc_conj"]:
        if cp in mc_conj_targets:
            decay = max(0.0, 1.0 - (curb_orb / 8.5))
            mc_conj_score = max(mc_conj_score, decay)
            matched_tags.append(f"{cp}☌MC")

    r_mc_houses = [int(h) for h in (vrules.get("r_mc_houses") or [])]
    rmc_h = voc.get("r_mc_house")
    r10_h = voc.get("r10_house")
    r_mc_h_score = 0.0
    if rmc_h and rmc_h in r_mc_houses:
        r_mc_h_score = 1.0
        matched_tags.append(f"RMC->H{rmc_h}")
    elif r10_h and r10_h in r_mc_houses:
        r_mc_h_score = 0.85
        matched_tags.append(f"R10->H{r10_h}")

    r_mc_planets = vrules.get("r_mc_planets") or []
    rmc_p_score = 1.0 if voc.get("r_mc_mod") in r_mc_planets else 0.0

    mc_asp_score = 0.0
    for ma_rule in (vrules.get("mc_aspects") or []):
        mp = str(ma_rule.get("planet") or "")
        m_types = {str(x).lower() for x in (ma_rule.get("aspects") or [])}
        for ma in voc["mc_aspects"]:
            if ma["planet"] == mp and ma["aspect"] in m_types:
                orb_mult = 1.35 if float(ma["orb"]) <= 1.0 else 1.0
                mc_asp_score = max(mc_asp_score, float(ma_rule.get("weight") or 0.8) * max(0.45, 1.0 - ma["orb"] / 6.0) * orb_mult)
                matched_tags.append(f"MC-{ma['aspect']}-{mp}")

    for ra_rule in (vrules.get("r_mc_aspects") or []):
        rp = str(ra_rule.get("planet") or "")
        r_types = {str(x).lower() for x in (ra_rule.get("aspects") or [])}
        for ra in voc["r_mc_aspects"]:
            if ra["planet"] == rp and ra["aspect"] in r_types:
                orb_mult = 1.35 if float(ra["orb"]) <= 1.0 else 1.0
                mc_asp_score = max(mc_asp_score, float(ra_rule.get("weight") or 0.8) * max(0.45, 1.0 - ra["orb"] / 6.5) * orb_mult)
                matched_tags.append(f"RMC-{ra['aspect']}-{rp}")

    mc_signs = (hf_w.get("mc_signs") or {}) if isinstance(hf_w, dict) else {}
    mc_sign_score = float(mc_signs.get(sig["mc_sign"], 0.0))
    if mc_sign_score > 0:
        matched_tags.append(f"MC:{sig['mc_sign']}")

    mc_axis_score = min(
        1.0,
        0.24 * h10_p_score
        + 0.22 * mc_conj_score
        + 0.24 * r_mc_h_score
        + 0.10 * rmc_p_score
        + 0.12 * mc_asp_score
        + 0.08 * mc_sign_score
        + (0.14 if (h10_p_score > 0 or mc_conj_score > 0 or r_mc_h_score > 0) and mc_asp_score > 0 else 0.0),
    )

    # 2. House Linkages Matrix (22%) — top-3 strongest matched links so broader alternative rules don't dilute!
    hl_rules = vrules.get("house_links") or {}
    chart_links = voc["house_links"]
    matched_hl_scores: List[float] = []
    for lkey, lw in hl_rules.items():
        if lkey in chart_links:
            matched_hl_scores.append(float(lw) * float(chart_links[lkey]))
            matched_tags.append(f"Link:{lkey}")
    matched_hl_scores.sort(reverse=True)
    hl_acc = sum(matched_hl_scores[:3])
    hl_core = min(1.0, hl_acc / 1.95) if hl_rules else 0.0

    r6_targets = [int(h) for h in (vrules.get("r6_houses") or [])]
    r2_targets = [int(h) for h in (vrules.get("r2_houses") or [])]
    r1_targets = [int(h) for h in (vrules.get("r1_houses") or [])]
    ruler_extra = 0.0
    ruler_checks = 0
    if r6_targets:
        ruler_checks += 1
        if voc.get("r6_house") in r6_targets:
            ruler_extra += 1.0
            matched_tags.append(f"R6->H{voc.get('r6_house')}")
    if r2_targets:
        ruler_checks += 1
        if voc.get("r2_house") in r2_targets:
            ruler_extra += 1.0
            matched_tags.append(f"R2->H{voc.get('r2_house')}")
    if r1_targets:
        ruler_checks += 1
        if voc.get("r1_house") in r1_targets:
            ruler_extra += 1.0
            matched_tags.append(f"R1->H{voc.get('r1_house')}")
    ruler_extra_norm = (ruler_extra / ruler_checks) if ruler_checks else 0.0
    house_links_score = min(1.0, 0.80 * hl_core + 0.20 * ruler_extra_norm) if ruler_checks else hl_core

    # 3. Key Planets in Houses & Stelliums (10%)
    hp_hits = 0.0
    hp_possible = 0.0
    for h_str, targets in key_p_in_h.items():
        if h_str == "10" or not targets:
            continue
        hn = int(h_str)
        hp_possible += 1.0
        in_h = voc["planets_in_house"].get(hn) or []
        cnt = sum(1 for p in in_h if p in targets)
        if cnt > 0:
            hp_hits += min(1.0, cnt / 1.5)
            matched_tags.append(f"H{hn}")

    asc_conj_targets = vrules.get("asc_conjunct_planets") or []
    asc_conj_score = 0.0
    for ap, aorb in voc["asc_conj"]:
        if ap in asc_conj_targets:
            asc_conj_score = max(asc_conj_score, max(0.0, 1.0 - aorb / 8.5))
            matched_tags.append(f"{ap}☌ASC")

    st_targets = [int(h) for h in (vrules.get("stellium_houses") or [])]
    st_score = 1.0 if any(sh in st_targets for sh in voc["stellium_houses"]) else 0.0

    target_houses = [int(h) for h in (hf_w.get("houses") or []) if isinstance(h, int)] if isinstance(hf_w, dict) else []
    h_scores = sig["house_scores"]
    h_total = sum(h_scores.values()) or 1.0
    house_share = min(1.0, (sum(float(h_scores.get(h, 0.0)) for h in target_houses) / h_total) * 1.4) if target_houses else 0.0

    kp_norm = min(1.0, hp_hits / max(min(hp_possible * 0.50, 2.2), 1.2)) if hp_possible else house_share
    house_pop_score = min(1.0, 0.52 * kp_norm + 0.22 * house_share + 0.14 * asc_conj_score + 0.12 * st_score)

    # 4. Essential Strength (8%) -> dignity_norm computed above

    # 5. Cosmogram (35%)
    cosmo_score = (
        0.28 * elem_norm
        + 0.17 * mod_norm
        + 0.32 * ps_norm
        + 0.23 * aspect_bonus_norm
    )

    # Dual confirmation synergy when both MC axis and House Links strongly align
    synergy = 0.04 if (mc_axis_score >= 0.35 and house_links_score >= 0.45) else 0.0

    raw = (
        0.25 * mc_axis_score
        + 0.22 * house_links_score
        + 0.10 * house_pop_score
        + 0.08 * dignity_norm
        + 0.35 * cosmo_score
        + synergy
        - 0.14 * aspect_penalty_norm
    )

    # Cosmogram-prior debiasing + capped calibration so comprehensive structural rules are never penalized for high recall
    cal_c = item.get("calibration_cosmo")
    cal_f = item.get("calibration_full")
    score_val = raw
    if use_calibration and isinstance(cal_f, dict) and cal_f.get("std"):
        cosmo_bias = (float(cal_c.get("mean", 0.36)) - 0.36) * 0.40 if isinstance(cal_c, dict) else 0.0
        mean_adj = max(-0.030, min(0.030, (float(cal_f["mean"]) - 0.38) * 0.25))
        debiased = raw - cosmo_bias - mean_adj
        std_eff = max(float(cal_f["std"]), 0.085)
        z = (debiased - 0.38) / std_eff
        z_norm = max(0.02, min(0.99, 0.50 + 0.14 * z))
        score_val = max(0.02, min(0.99, 0.30 * z_norm + 0.70 * min(0.99, debiased * 1.35)))

    anti_signal = _compute_vocation_anti_signal(raw, elem_shares, mod_shares, elem_w, mod_w, aspect_penalty_norm)
    return round(score_val, 5), round(anti_signal, 5), matched_tags[:5]


_SPORT_SUBGROUP_HOUSES: Dict[str, List[int]] = {
    "martial": [1, 6, 8, 10],
    "strength": [1, 6, 8, 10],
    "team": [5, 11, 1, 7],
    "racket": [3, 5, 7, 11],
    "endurance": [6, 9, 10, 1],
    "water": [8, 12, 4, 10],
    "mind_body": [12, 6, 4, 8],
    "dance_acrobatics": [5, 10, 12, 1],
}

_SPORT_SUBGROUP_KEY_PLANETS: Dict[str, Dict[int, List[str]]] = {
    "martial": {1: ["Mars", "Sun", "Pluto"], 6: ["Mars", "Saturn"], 8: ["Mars", "Pluto"]},
    "strength": {1: ["Mars", "Saturn", "Sun"], 6: ["Saturn", "Mars"], 8: ["Pluto", "Mars"]},
    "team": {5: ["Sun", "Jupiter", "Mars", "Venus"], 11: ["Uranus", "Jupiter", "Mars", "Mercury"]},
    "racket": {3: ["Mercury", "Mars"], 5: ["Sun", "Mercury", "Venus"], 11: ["Mercury", "Uranus"]},
    "endurance": {6: ["Saturn", "Mars", "Sun"], 10: ["Saturn", "Mars", "Sun"], 9: ["Jupiter", "Mars"]},
    "water": {8: ["Neptune", "Pluto", "Moon"], 12: ["Neptune", "Moon", "Venus", "Mars"], 10: ["Neptune", "Moon", "Jupiter"], 4: ["Moon", "Neptune"]},
    "mind_body": {12: ["Neptune", "Moon", "Venus"], 6: ["Saturn", "Moon", "Venus"], 4: ["Moon", "Neptune"]},
    "dance_acrobatics": {5: ["Venus", "Sun", "Mars"], 10: ["Mars", "Saturn", "Sun"], 12: ["Sun", "Venus", "Neptune"], 1: ["Venus", "Mars", "Sun"], 8: ["Pluto", "Mars", "Saturn"]},
}


def _score_sport_item(
    item: Dict[str, Any],
    sig: Dict[str, Any],
    use_calibration: bool = True,
) -> Tuple[float, float, List[str]]:
    """
    2-contour scoring for `sport` (`match_v6`):
    - `has_birth_time=True`: 50% houses/angles (H1/ASC, H5/H11, H6/H10, H8/H12 + rulers + MC/ASC)
                             + 50% temperament (elements, modalities, Sun..Saturn signs ONLY, aspects, dignities)
    - `has_birth_time=False`: 100% temperament (no houses/angles, no outer-planet signs)
    """
    weights = item.get("weights") or {}
    elem_w = weights.get("elements") or {}
    mod_w = weights.get("modalities") or {}
    ps_w = weights.get("planet_signs") or {}
    hf_w = weights.get("house_focus") or {}
    bonuses = weights.get("aspect_bonuses") or []
    penalties = weights.get("aspect_penalties") or []
    sg = str(item.get("subgroup") or "endurance")

    has_time = sig["has_birth_time"]
    elem_shares = sig["elem_shares"]
    mod_shares = sig["mod_shares"]
    planet_map = sig["planet_map"]
    aspects_lookup = sig["aspects_lookup"]
    voc = sig["vocation"]
    dignity_map = voc["dignity_map"]

    matched_tags: List[str] = []

    # --- Temperament Contour (Sun..Saturn ONLY for planet_signs) ---
    elem_raw = sum(float(elem_shares.get(e, 0.0)) * float(elem_w.get(e, 0.3)) for e in ("fire", "earth", "air", "water"))
    max_ew = max((float(elem_w.get(e, 0.3)) for e in ("fire", "earth", "air", "water")), default=1.0) or 1.0
    elem_norm = min(0.92, elem_raw / max_ew)

    mod_raw = sum(float(mod_shares.get(m, 0.0)) * float(mod_w.get(m, 0.3)) for m in ("cardinal", "fixed", "mutable"))
    max_mw = max((float(mod_w.get(m, 0.3)) for m in ("cardinal", "fixed", "mutable")), default=1.0) or 1.0
    mod_norm = min(0.92, mod_raw / max_mw)

    eligible_ps = [(pn, ss) for pn, ss in ps_w.items() if pn in PERSONAL_SOCIAL_PLANETS and isinstance(ss, dict)]
    ps_total = 0.0
    ps_possible = max(float(len(eligible_ps)), 2.2)
    for pname, sign_scores in eligible_ps:
        p = planet_map.get(pname)
        if not p:
            continue
        sgn = str(p.get("sign") or "")
        if sgn in sign_scores:
            val = float(sign_scores[sgn])
            if sgn in sig["stellium_signs"]:
                val = min(1.08, val + 0.08)
            ps_total += val
            matched_tags.append(f"{pname}:{sgn}")
        else:
            p_elem = SIGN_TO_ELEMENT.get(sgn)
            if p_elem and any(SIGN_TO_ELEMENT.get(ts) == p_elem for ts in sign_scores.keys()):
                ps_total += 0.22
    ps_norm = min(0.95, ps_total / ps_possible)

    bonus_acc = 0.0
    for b in bonuses:
        p1, p2 = str(b.get("p1") or ""), str(b.get("p2") or "")
        if not has_time and (p1 in ("Ascendant", "Medium_Coeli") or p2 in ("Ascendant", "Medium_Coeli")):
            continue
        rec = aspects_lookup.get((p1, p2))
        if rec and rec["aspect"] in [str(a).lower() for a in (b.get("aspects") or [])]:
            orb_factor = max(0.5, 1.0 - (rec["orb"] / 7.0))
            if float(rec["orb"]) <= 1.0:
                orb_factor *= 1.35
            bonus_acc += float(b.get("weight") or 0.7) * orb_factor
            matched_tags.append(f"{p1}-{rec['aspect']}-{p2}")
    aspect_bonus_norm = min(0.98, bonus_acc / max(min(float(len(bonuses)), 1.4), 1.3)) if bonuses else 0.25

    # Physical dignities & planetary-environment resonance (Mars/Sun/Saturn/Moon/Venus)
    dig_acc = 0.0
    if "Mars" in dignity_map:
        dig_acc += 0.55 if sg in ("martial", "strength", "endurance") else 0.25
    if "Saturn" in dignity_map and sg in ("endurance", "strength", "mind_body", "dance_acrobatics"):
        dig_acc += 0.50
    if "Venus" in dignity_map and sg in ("mind_body", "dance_acrobatics", "racket"):
        dig_acc += 0.45
    if "Moon" in dignity_map and sg in ("water", "mind_body"):
        dig_acc += 0.65
    # Water-Neptune resonance in water disciplines (Moon/Sun/Mars tight aspect <=3.5 deg with Neptune)
    water_res = 0.0
    if sg == "water":
        for wp in ("Moon", "Sun", "Mars"):
            wrec = aspects_lookup.get((wp, "Neptune"))
            if wrec and float(wrec["orb"]) <= 3.5:
                water_res = max(water_res, 0.08 if wp == "Moon" else 0.06)
                break
        if has_time:
            nep_h = int((planet_map.get("Neptune") or {}).get("house") or 0)
            if nep_h in (1, 4, 8, 10, 12) and sig["mc_sign"] in ("Can", "Sco", "Pis"):
                water_res += 0.06
    dig_norm = min(1.0, dig_acc)

    penalty_acc = 0.0
    for pen in penalties:
        p1, p2 = str(pen.get("p1") or ""), str(pen.get("p2") or "")
        if not has_time and (p1 in ("Ascendant", "Medium_Coeli") or p2 in ("Ascendant", "Medium_Coeli")):
            continue
        rec = aspects_lookup.get((p1, p2))
        if rec and rec["aspect"] in [str(a).lower() for a in (pen.get("aspects") or [])]:
            orb_factor = max(0.5, 1.0 - (rec["orb"] / 7.0))
            penalty_acc += float(pen.get("weight") or 0.5) * orb_factor
    aspect_penalty_norm = min(1.0, penalty_acc / max(len(penalties), 1)) if penalties else 0.0

    # Declarative sport anti_rules (e.g. preventing slow meditation from winning fiery/fast-Mars charts)
    anti_rule_pen = 0.0
    anti_rules = weights.get("anti_rules") or {}
    if isinstance(anti_rules, dict) and anti_rules:
        max_fire = anti_rules.get("max_fire")
        if max_fire is not None and float(elem_shares.get("fire", 0.0)) > float(max_fire):
            anti_rule_pen += 0.16
        sun_obj = planet_map.get("Sun") or {}
        if str(sun_obj.get("sign") or "") in (anti_rules.get("bad_sun_signs") or ()):
            anti_rule_pen += 0.10
        mars_obj = planet_map.get("Mars") or {}
        if str(mars_obj.get("sign") or "") in (anti_rules.get("bad_mars_signs") or ()):
            anti_rule_pen += 0.12
        if has_time and int(mars_obj.get("house") or 0) in (anti_rules.get("bad_mars_houses") or ()):
            anti_rule_pen += 0.12

    temperament_score = (
        0.28 * elem_norm
        + 0.14 * mod_norm
        + 0.28 * ps_norm
        + 0.21 * aspect_bonus_norm
        + 0.09 * dig_norm
        + water_res
    )

    if not has_time:
        raw = max(0.01, temperament_score - 0.14 * aspect_penalty_norm - anti_rule_pen)
        cal_c = item.get("calibration_cosmo")
        score_val = raw
        if use_calibration and isinstance(cal_c, dict) and cal_c.get("std"):
            std_eff = max(float(cal_c["std"]), 0.070)
            z = (raw - float(cal_c["mean"])) / std_eff
            z_norm = max(0.02, min(0.99, 0.50 + 0.14 * z))
            score_val = max(0.02, min(0.99, 0.72 * z_norm + 0.28 * min(0.99, raw * 1.20)))
        anti_sig = _compute_vocation_anti_signal(raw, elem_shares, mod_shares, elem_w, mod_w, aspect_penalty_norm)
        return round(score_val, 5), round(anti_sig, 5), matched_tags[:4]

    # --- Structural Sport House & Angle Contour (50%) ---
    target_houses = [int(h) for h in (hf_w.get("houses") or []) if isinstance(h, int)] if isinstance(hf_w, dict) else []
    if not target_houses:
        target_houses = _SPORT_SUBGROUP_HOUSES.get(sg, [1, 6, 10])
    h_scores = sig["house_scores"]
    h_total = sum(h_scores.values()) or 1.0
    house_share = min(1.0, (sum(float(h_scores.get(h, 0.0)) for h in target_houses) / h_total) * 1.45)

    # Physical planets in target athletic houses (H1/ASC, H5/H11, H6/H10, H8/H12)
    sg_hp_map = _SPORT_SUBGROUP_KEY_PLANETS.get(sg, {})
    kp_hits = 0.0
    for hn, pl_list in sg_hp_map.items():
        in_h = voc["planets_in_house"].get(hn) or []
        if any(p in in_h for p in pl_list):
            kp_hits += 0.65
            matched_tags.append(f"H{hn}")
    # Bodily ASC conjunctions (Mars/Sun/Pluto/Venus/Neptune)
    for ap, aorb in voc["asc_conj"]:
        if sg in ("martial", "strength") and ap in ("Mars", "Sun", "Pluto"):
            kp_hits += max(0.3, 0.8 * (1.0 - aorb / 8.5))
            matched_tags.append(f"{ap}☌ASC")
        elif sg in ("water", "mind_body") and ap in ("Neptune", "Venus", "Moon"):
            kp_hits += max(0.3, 0.8 * (1.0 - aorb / 8.5))
            matched_tags.append(f"{ap}☌ASC")
        elif sg == "dance_acrobatics" and ap in ("Venus", "Mars", "Sun", "Neptune"):
            kp_hits += max(0.3, 0.8 * (1.0 - aorb / 8.5))
            matched_tags.append(f"{ap}☌ASC")
        elif sg in ("team", "racket", "endurance") and ap in ("Mars", "Jupiter", "Mercury", "Saturn"):
            kp_hits += max(0.3, 0.7 * (1.0 - aorb / 8.5))
            matched_tags.append(f"{ap}☌ASC")
    kp_norm = min(1.0, kp_hits / 1.4)

    ruler_hits = 0
    for th in target_houses:
        rh = sig["house_rulers"].get(th)
        if rh and rh in target_houses:
            ruler_hits += 1
    ruler_norm = min(1.0, ruler_hits / max(len(target_houses) * 0.5, 1.0)) * float(hf_w.get("rulers_boost") or 0.6)

    mc_signs = (hf_w.get("mc_signs") or {}) if isinstance(hf_w, dict) else {}
    asc_signs = (hf_w.get("asc_signs") or {}) if isinstance(hf_w, dict) else {}
    mc_score = float(mc_signs.get(sig["mc_sign"], 0.0))
    asc_score = float(asc_signs.get(sig["asc_sign"], 0.0))
    if asc_score > 0:
        matched_tags.append(f"ASC:{sig['asc_sign']}")

    hl_bonus = 0.0
    if isinstance(hf_w, dict) and isinstance(hf_w.get("house_links"), dict):
        hl_map = voc.get("house_links") or {}
        best_hl = 0.0
        for link_k, link_w in hf_w["house_links"].items():
            if link_k in hl_map:
                best_hl = max(best_hl, min(1.0, float(hl_map[link_k])) * float(link_w))
                matched_tags.append(link_k)
        hl_bonus = 0.09 * best_hl
    if isinstance(hf_w, dict) and isinstance(hf_w.get("emphasis_houses"), list):
        hc = sig.get("house_planet_counts") or {}
        for eh in hf_w["emphasis_houses"]:
            if int(hc.get(int(eh), 0)) >= 2:
                hl_bonus += 0.06
                matched_tags.append(f"H{int(eh)}x{int(hc[int(eh)])}")
                break

    sport_house_score = min(
        1.0,
        0.34 * house_share
        + 0.30 * kp_norm
        + 0.16 * ruler_norm
        + 0.12 * asc_score
        + 0.08 * mc_score
        + hl_bonus,
    )

    raw = max(0.01, 0.50 * sport_house_score + 0.50 * temperament_score - 0.14 * aspect_penalty_norm - anti_rule_pen)
    cal_c = item.get("calibration_cosmo")
    cal_f = item.get("calibration_full")
    score_val = raw
    if use_calibration and isinstance(cal_f, dict) and cal_f.get("std"):
        cosmo_bias = (float(cal_c.get("mean", 0.35)) - 0.35) * 0.35 if isinstance(cal_c, dict) else 0.0
        mean_adj = max(-0.08, min(0.08, (float(cal_f["mean"]) - 0.42) * 0.72))
        debiased = raw - cosmo_bias - mean_adj
        std_eff = max(float(cal_f["std"]), 0.070)
        z = (raw - float(cal_f["mean"])) / std_eff
        z_norm = max(0.02, min(0.99, 0.50 + 0.14 * z))
        score_val = max(0.02, min(0.99, 0.72 * z_norm + 0.28 * min(0.99, debiased * 1.20)))

    anti_sig = (1.0 - max(0.0, min(1.0, score_val))) + 0.45 * aspect_penalty_norm
    return round(score_val, 5), round(anti_sig, 5), matched_tags[:5]


R_MC_HOUSE_CHANNEL_I18N: Dict[int, Dict[str, str]] = {
    1: {"ru": "личный бренд, инициативу и опору на собственную волю", "en": "personal leadership, direct initiative, and strong self-branding", "es": "liderazgo personal e iniciativa directa", "pt": "liderança pessoal e iniciativa própria", "fr": "leadership personnel et initiative directe", "it": "leadership personale e iniziativa diretta", "de": "persönliche Führung und direkte Eigeninitiative", "ar": "المبادرة الفردية والحضور الشخصي", "tr": "kişisel liderlik ve doğrudan inisiyatif"},
    2: {"ru": "создание активов, финансовую экспертизу и осязаемый продукт", "en": "asset creation, financial mastery, and tangible value", "es": "creación de valor tangible y gestión financiera", "pt": "construção de ativos e valor tangível", "fr": "création de valeur tangible et maîtrise financière", "it": "creazione di valore concreto e finanza", "de": "Wertschöpfung, Finanzkompetenz und greifbare Ergebnisse", "ar": "بناء الموارد والقيمة المالية الملموسة", "tr": "değer üretimi ve finansal ustalık"},
    3: {"ru": "коммуникации, аналитику, технологии, обучение и работу с данными", "en": "communication, research, technology, teaching, and data flow", "es": "comunicación, análisis, datos y enseñanza", "pt": "comunicação, análise, dados e ensino", "fr": "communication, analyse, données et transmission", "it": "comunicazione, ricerca, dati e didattica", "de": "Kommunikation, Forschung, Daten und Wissenstransfer", "ar": "التحليل والتواصل والبيانات ونقل المعرفة", "tr": "iletişim, analiz, teknoloji ve bilgi aktarımı"},
    4: {"ru": "недвижимость, архитектуру, семейное дело и фундаментальные системы", "en": "architecture, real estate, roots, and foundational systems", "es": "arquitectura, patrimonio y sistemas de base sólida", "pt": "arquitetura, patrimônio e estruturas sólidas", "fr": "architecture, patrimoine et fondations durables", "it": "architettura, patrimonio e basi solide", "de": "Architektur, Immobilien und tragfähige Fundamente", "ar": "العقار والعمارة وبناء الأسس المستدامة", "tr": "mimari, gayrimenkul ve köklü yapılar"},
    5: {"ru": "авторство, сцену, продюсирование, брендинг и творческие проекты", "en": "authorship, stage presence, creative direction, and original projects", "es": "autoría, escenario, dirección creativa y proyectos propios", "pt": "autoria, palco, direção criativa e projetos originais", "fr": "création d’auteur, scène, direction artistique et rayonnement", "it": "autorialità, palco, direzione creativa e progetti propri", "de": "Autorschaft, Bühne, Kreativdirektion und eigene Projekte", "ar": "الإبداع الأصيل والقيادة الفنية والمشاريع الخاصة", "tr": "özgün üretim, sahne ve yaratıcı projeler"},
    6: {"ru": "отточенное мастерство, методику, диагностику и управление процессами", "en": "specialized craft, diagnostics, systems hygiene, and methodical service", "es": "maestría técnica, método, diagnóstico y gestión de procesos", "pt": "precisão técnica, método, diagnóstico e processos", "fr": "maîtrise technique, méthode, diagnostic et organisation", "it": "maestria tecnica, metodo, diagnosi e processi", "de": "Methodik, Diagnostik, Präzision und Prozessqualität", "ar": "الإتقان المنهجي والتشخيص وإدارة العمليات", "tr": "teknik ustalık, yöntem ve süreç yönetimi"},
    7: {"ru": "независимую экспертизу, работу с клиентами, консалтинг и партнёрства", "en": "independent expertise, client advisory, consulting, and strategic alliances", "es": "consultoría, trato directo con clientes y alianzas estratégicas", "pt": "consultoria, atendimento a clientes e parcerias estratégicas", "fr": "expertise indépendante, conseil client et alliances stratégiques", "it": "consulenza indipendente, clienti e alleanze strategiche", "de": "unabhängige Expertise, Kundenberatung und strategische Partnerschaften", "ar": "الاستشارات المستقلة والعمل مع العملاء والشراكات", "tr": "bağımsız uzmanlık, danışmanlık ve stratejik ortaklıklar"},
    8: {"ru": "инвестиции, управление капиталом, кризис-менеджмент и глубинную психологию", "en": "capital management, crisis leverage, research depth, and transformation", "es": "gestión de capital, crisis, psicología profunda e investigación", "pt": "gestão de capital, crises, psicologia profunda e estratégia", "fr": "gestion de capitaux, stratégie de crise et psychologie profonde", "it": "gestione di capitali, crisi e psicologia profonda", "de": "Kapitalsteuerung, Krisenmanagement und Tiefenpsychologie", "ar": "إدارة رؤوس الأموال والأزمات والتحليل النفسي العميق", "tr": "sermaye yönetimi, kriz stratejisi ve derin psikoloji"},
    9: {"ru": "стратегию, международные рынки, право, науку и наставничество", "en": "high-level strategy, law, academia, international markets, and mentoring", "es": "estrategia, derecho, ciencia, mercados globales y mentoría", "pt": "estratégia, direito, pesquisa, expansão global e mentoria", "fr": "stratégie, droit, recherche, international et transmission", "it": "strategia, diritto, ricerca, estero e mentoring", "de": "Strategie, Recht, Wissenschaft, Internationalität und Mentoring", "ar": "الاستراتيجية والقانون والبحث العلمي والأسواق العالمية", "tr": "strateji, hukuk, akademi ve uluslararası açılım"},
    10: {"ru": "прямое управление, статус, публичную ответственность и вершину иерархии", "en": "direct executive authority, public standing, and top-level leadership", "es": "dirección ejecutiva, autoridad pública y liderazgo visible", "pt": "gestão executiva, autoridade pública e liderança direta", "fr": "direction exécutive, statut public et responsabilité directe", "it": "guida esecutiva, autorevolezza e responsabilità diretta", "de": "direkte Führung, öffentliche Autorität und Spitzenverantwortung", "ar": "القيادة التنفيذية المباشرة والمكانة العامة", "tr": "doğrudan yöneticilik, statü ve üst düzey liderlik"},
    11: {"ru": "технологии, сообщества, масштабирование, медиа и проекты будущего", "en": "technology, communities, scalable platforms, media, and innovation", "es": "tecnología, comunidades, innovación y proyectos escalables", "pt": "tecnologia, comunidades, inovação e escala", "fr": "technologie, communautés, innovation et projets d’avenir", "it": "tecnologia, community, innovazione e progetti scalabili", "de": "Technologie, Netzwerke, Innovation und skalierbare Ideen", "ar": "التقنية والمجتمعات والابتكار والمشاريع المستقبلية", "tr": "teknoloji, topluluklar, medya ve yenilikçi ölçekleme"},
    12: {"ru": "глубинный анализ, закрытые исследования, интуицию, кино и помощь людям", "en": "deep research, behind-the-scenes mastery, intuition, cinema, and healing", "es": "investigación profunda, trabajo tras bambalinas, cine y sanación", "pt": "pesquisa profunda, bastidores estratégicos, arte e cura", "fr": "recherche approfondie, coulisses, création sensible et soin", "it": "ricerca profonda, lavoro dietro le quinte, arte e cura", "de": "Tiefenforschung, Hintergrundstrategie, Film und Heilkunst", "ar": "البحث العميق والعمل خلف الكواليس والفن والاستشفاء", "tr": "derin araştırma, sahne arkası strateji, sanat ve şifa"},
}

VOCATION_LINK_MEANING_I18N: Dict[str, Dict[str, str]] = {
    "6-3": {"ru": "ежедневная работа с информацией, анализом, текстами и передачей смыслов", "en": "daily work with information, structured analysis, communication, and systems", "es": "trabajo diario con análisis, datos y comunicación clara", "pt": "rotina focada em análise, dados e comunicação prática", "fr": "travail quotidien avec l’information, l’analyse et la transmission", "it": "lavoro quotidiano su analisi, dati e comunicazione", "de": "tägliche Arbeit mit Information, Analyse und Vermittlung", "ar": "عمل يومي قائم على التحليل والمعلومات والتواصل", "tr": "bilgi, analiz ve iletişim odaklı günlük çalışma"},
    "2-6": {"ru": "прямая монетизация профессионального мастерства, методик и экспертного труда", "en": "direct monetization of craft mastery, routines, and specialized expertise", "es": "monetización directa del oficio técnico y la pericia diaria", "pt": "monetização direta de técnica, rotina e especialização", "fr": "monétisation directe du savoir-faire et de la rigueur métier", "it": "monetizzazione diretta della maestria tecnica e del metodo", "de": "direkte Monetarisierung von Fachkompetenz und Routine", "ar": "تحويل الإتقان المهني والخبرة اليومية إلى دخل مباشر", "tr": "uzmanlık ve günlük ustalığın doğrudan gelire dönüşümü"},
    "2-10": {"ru": "доход напрямую связан со статусом, должностью и собственными результатами", "en": "income tied directly to visible status, leadership, and career milestones", "es": "ingresos ligados directamente al estatus y logros profesionales", "pt": "renda ligada diretamente ao cargo, status e conquistas", "fr": "revenus directement liés au statut et à la réussite professionnelle", "it": "guadagni legati direttamente a ruolo, status e traguardi", "de": "Einkommen direkt gekoppelt an Status, Position und Karriereerfolg", "ar": "ارتباط الدخل مباشرة بالمكانة المهنية والقيادة", "tr": "gelirin doğrudan statü ve kariyer başarısına bağlı olması"},
    "6-10": {"ru": "рост карьеры через дисциплину, профессионализм, службу и отладку процессов", "en": "career rise through discipline, clinical/technical skill, and process ownership", "es": "ascenso mediante disciplina, técnica y responsabilidad operativa", "pt": "crescimento por disciplina, técnica e gestão de processos", "fr": "élévation par la rigueur, la compétence métier et l’organisation", "it": "crescita tramite disciplina, competenza e gestione operativa", "de": "Karriereaufstieg durch Fachdisziplin und Prozessverantwortung", "ar": "التدرج المهني عبر الانضباط وإتقان العمل المؤسسي", "tr": "disiplin, uzmanlık ve süreç hakimiyetiyle kariyer yükselişi"},
    "10-3": {"ru": "призвание в технологиях, R&D, медиа, преподавании или аналитике данных", "en": "vocation anchored in research, IT, data systems, media, or teaching", "es": "vocación en tecnología, investigación, datos, medios o docencia", "pt": "vocação ligada a tecnologia, pesquisa, dados ou comunicação", "fr": "vocation centrée sur la recherche, la tech, les données ou les médias", "it": "vocazione in tecnologia, ricerca, dati, media o insegnamento", "de": "Berufung in Forschung, IT, Datenanalyse, Medien oder Lehre", "ar": "رسالة مهنية في التقنية والبحث العلمي والإعلام والتحليل", "tr": "teknoloji, araştırma, veri ve medya odaklı kariyer"},
    "10-7": {"ru": "успех через консалтинг, публичность, клиентов, право и стратегические союзы", "en": "success through advisory, public visibility, law, clients, and partnerships", "es": "éxito mediante consultoría, clientes, derecho y alianzas clave", "pt": "sucesso por consultoria, clientes, direito e alianzas", "fr": "réussite par le conseil, le public, le droit et les partenariats", "it": "successo tramite consulenza, clienti, diritto e partnership", "de": "Erfolg durch Beratung, Öffentlichkeit, Recht und Partnerschaften", "ar": "نجاح عبر الاستشارات والعملاء والقانون والشراكات", "tr": "danışmanlık, hukuk, müşteriler ve ortaklıklarla başarı"},
    "10-8": {"ru": "работа с крупным капиталом, кризис-менеджментом, наукой или психологией", "en": "work involving capital leverage, crisis leadership, deep research, or psychology", "es": "gestión de capital, crisis, investigación profunda o psicología", "pt": "atuação com capital, crises, pesquisa profunda ou psicologia", "fr": "gestion de capitaux, crises, recherche poussée ou psychologie", "it": "gestione di capitali, crisi, ricerca profonda o psicologia", "de": "Steuerung großer Ressourcen, Krisenführung oder Tiefenpsychologie", "ar": "العمل برأس المال وإدارة الأزمات أو علم النفس العميق", "tr": "büyük sermaye, kriz yönetimi, derin araştırma veya psikoloji"},
    "10-5": {"ru": "карьера через авторские проекты, сцену, продукт, брендинг и творчество", "en": "career built through original products, stage presence, creative direction, or leadership", "es": "carrera basada en autoría, escenario, producto y liderazgo creativo", "pt": "carreira guiada por projetos autorais, palco e direção criativa", "fr": "carrière fondée sur la création, la scène, le produit et le rayonnement", "it": "carriera basata su progetti originali, palco e leadership creativa", "de": "Karriere durch eigene Projekte, Bühne, Produktgestaltung und Kreativität", "ar": "مسار مهني عبر المشاريع الإبداعية والإخراج والقيادة الفنية", "tr": "özgün projeler, sahne ve yaratıcı liderlikle kariyer"},
    "10-9": {"ru": "масштаб через науку, философию, право, зарубежные рынки и преподавание", "en": "scale through science, philosophy, law, global markets, and mentoring", "es": "expansión mediante ciencia, derecho, enseñanza e internacionalización", "pt": "alcance via ciência, direito, mercados globais e mentoria", "fr": "envergure par la science, le droit, l’international et la transmission", "it": "respiro tramite scienza, diritto, estero e mentoring", "de": "Wachstum durch Wissenschaft, Recht, Ausland und Mentoring", "ar": "توسع مهني عبر العلم والقانون والأسواق الدولية والإرشاد", "tr": "bilim, hukuk, uluslararası alan ve mentorlukla büyüme"},
    "10-11": {"ru": "реализация через IT-платформы, инновации, аудитории и командные проекты", "en": "fulfillment through tech ecosystems, innovation, audiences, and collective impact", "es": "desarrollo en ecosistemas tecnológicos, innovación y comunidades", "pt": "realização em tecnologia, inovação, audiências e redes", "fr": "épanouissement via la tech, l’innovation, les communautés et l’échelle", "it": "realizzazione tramite tech, innovazione, community e grandi reti", "de": "Entfaltung durch Tech-Plattformen, Innovation und Netzwerke", "ar": "تحقق عبر المنصات التقنية والابتكار وبناء المجتمعات", "tr": "teknoloji, inovasyon ve topluluk projeleriyle yükseliş"},
    "10-12": {"ru": "работа в психологии, кино, медицине, закрытых исследованиях и стратегическом тылу", "en": "strength in psychology, cinema, medicine, stealth strategy, or deep insight", "es": "fortaleza en psicología, cine, medicina o estrategia reservada", "pt": "força em psicologia, cinema, saúde ou estratégia nos bastidores", "fr": "force en psychologie, cinéma, santé ou recherche confidentielle", "it": "forza in psicologia, cinema, cura o ricerca riservata", "de": "Stärke in Psychologie, Film, Medizin oder verdeckter Strategie", "ar": "قوة في علم النفس أو السينما أو الطب أو البحث السري", "tr": "psikoloji, sinema, sağlık veya derin araştırmada güç"},
    "2-8": {"ru": "приумножение ресурсов через инвестиции, финансы, сделки и чужой капитал", "en": "resource growth through investments, finance, M&A, and shared capital", "es": "crecimiento de recursos mediante inversión, finanzas y capital compartido", "pt": "crescimento via investimentos, finanças e gestão de capital", "fr": "croissance financière via l’investissement, la finance et le capital partagé", "it": "crescita economica tramite investimenti, finanza e capitali terzi", "de": "Ressourcenaufbau über Investments, Finanzen und Fremdkapital", "ar": "تنمية الموارد عبر الاستثمار والتمويل والصفقات الكبرى", "tr": "yatırım, finans ve ortak sermaye yönetimiyle büyüme"},
    "6-12": {"ru": "глубинная диагностика, терапия, медицина, исследования и помощь в кризисах", "en": "deep diagnostics, therapy, healthcare, research, and restorative guidance", "es": "diagnóstico profundo, terapia, salud e investigación", "pt": "diagnóstico profundo, terapia, saúde e pesquisa aplicada", "fr": "diagnostic fin, thérapie, santé et recherche approfondie", "it": "diagnosi profonda, terapia, salute e ricerca", "de": "Tiefendiagnostik, Therapie, Gesundheit und Forschung", "ar": "التشخيص العميق والعلاج والطب والبحث الدقيق", "tr": "derin teşhis, terapi, sağlık ve araştırma"},
}

DIGNITY_LABEL_I18N: Dict[str, Dict[str, str]] = {
    "domicile": {"ru": "в Обители", "en": "in Domicile", "es": "en Domicilio", "pt": "em Domicílio", "fr": "en Domicile", "it": "in Domicilio", "de": "im Domizil", "ar": "في بيته", "tr": "Yöneticisi olduğu burçta"},
    "exaltation": {"ru": "в Экзальтации", "en": "in Exaltation", "es": "en Exaltación", "pt": "em Exaltação", "fr": "en Exaltation", "it": "in Esaltazione", "de": "in Erhöhung", "ar": "في شرفه", "tr": "Yüceldiği burçta"},
}


def _house_fmt(h: Optional[int], lang: str) -> str:
    hn = int(h or 1)
    if lang == "ru":
        return f"{hn}-м доме"
    if lang == "en":
        return f"House {hn}"
    if lang == "fr":
        return f"Maison {hn}"
    if lang == "de":
        return f"Haus {hn}"
    if lang == "ar":
        return f"البيت {hn}"
    if lang == "tr":
        return f"{hn}. Ev"
    return f"Casa {hn}"


def _in_house_fmt(h: Optional[int], lang: str) -> str:
    hn = int(h or 1)
    if lang == "ru":
        return f"в {hn}-м доме"
    if lang == "en":
        return f"in House {hn}"
    if lang == "es":
        return f"en Casa {hn}"
    if lang == "pt":
        return f"na Casa {hn}"
    if lang == "fr":
        return f"en Maison {hn}"
    if lang == "it":
        return f"in Casa {hn}"
    if lang == "de":
        return f"in Haus {hn}"
    if lang == "ar":
        return f"في البيت {hn}"
    if lang == "tr":
        return f"{hn}. Evde"
    return f"in House {hn}"


ANGLE_ACCENT_LABELS: Dict[str, Dict[str, str]] = {
    "Ascendant": {"ru": "точкой Асцендента", "en": "your Ascendant point", "es": "el punto del Ascendente", "pt": "o ponto do Ascendente", "fr": "le point de l’Ascendant", "it": "il punto dell’Ascendente", "de": "dem Punkt des Aszendenten", "ar": "نقطة الطالع", "tr": "Yükselen noktasıyla"},
    "Medium_Coeli": {"ru": "Серединой Неба (MC)", "en": "your Midheaven (MC)", "es": "el Medio Cielo (MC)", "pt": "o Meio do Céu (MC)", "fr": "le Milieu du Ciel (MC)", "it": "il Medio Cielo (MC)", "de": "der Himmelsmitte (MC)", "ar": "نقطة وسط السماء (MC)", "tr": "Tepe Noktasıyla (MC)"},
    "Descendant": {"ru": "точкой Десцендента", "en": "your Descendant point", "es": "el punto del Descendente", "pt": "o ponto do Descendente", "fr": "le point du Descendant", "it": "il punto del Discendente", "de": "dem Punkt des Deszendenten", "ar": "نقطة الغارب", "tr": "Alçalan noktasıyla"},
    "Imum_Coeli": {"ru": "точкой Надира (IC)", "en": "your Imum Coeli (IC)", "es": "el Fondo del Cielo (IC)", "pt": "o Fundo do Céu (IC)", "fr": "le Fond du Ciel (IC)", "it": "il Fondo Cielo (IC)", "de": "dem Imum Coeli (IC)", "ar": "نقطة وتد الأرض (IC)", "tr": "Dip Noktasıyla (IC)"},
}


_BURNOUT_TRIGGER_PRIORITY = ("Saturn", "Uranus", "Pluto", "Neptune", "Mars", "Moon", "Venus", "Mercury", "Jupiter", "Sun")

_BURNOUT_CAUSE_I18N: Dict[str, Dict[str, str]] = {
    "Saturn": {
        "ru": "выгорание от жёсткого микроменеджмента, бюрократии или ощущения потолка",
        "en": "burnout from rigid micromanagement, bureaucracy, or hitting a hard ceiling",
        "es": "desgaste por microgestión rígida, burocracia o falta de proyección",
        "pt": "esgotamento por microgestão rígida, burocracia ou teto de crescimento",
        "fr": "épuisement face au micro-management rigide, à la bureaucratie ou aux blocages",
        "it": "esaurimento da micromanagement rigido, burocrazia o limiti gerarchici",
        "de": "Erschöpfung durch starres Mikromanagement, Bürokratie oder fehlende Entwicklung",
        "ar": "الاحتراق من الإدارة التفصيلية الصارمة أو البيروقراطية وسقف النمو المحدود",
        "tr": "katı mikro yönetim, bürokrasi veya tavan hissi kaynaklı tükenme",
    },
    "Uranus": {
        "ru": "усталость от жёсткого графика, монотонной рутины и отсутствия свободы экспериментов",
        "en": "fatigue from rigid schedules, monotonous routine, and zero room to experiment",
        "es": "fatiga por horarios rígidos, rutina monótona y falta de libertad para innovar",
        "pt": "cansaço com horários engessados, rotina repetitiva e falta de liberdade criativa",
        "fr": "fatigue face aux horaires stricts, à la routine monotone et au manque de liberté",
        "it": "stanchezza per orari rigidi, routine monotona e assenza di libertà sperimentale",
        "de": "Müdigkeit durch starre Zeiten, monotone Routine und fehlenden Freiraum",
        "ar": "الإرهاق من الجداول الصارمة والروتين المتكرر وغياب حرية الابتكار",
        "tr": "katı saatler, tekdüze rutin ve deney alanının olmaması nedeniyle yorgunluk",
    },
    "Pluto": {
        "ru": "перегрузку от скрытых интриг, борьбы за контроль и токсичной среды",
        "en": "overload from hidden power struggles, control games, and a toxic climate",
        "es": "sobrecarga por luchas de poder ocultas, control excesivo y clima tóxico",
        "pt": "sobrecarga por disputas ocultas de poder, controle excessivo e ambiente tóxico",
        "fr": "surcharge liée aux jeux de pouvoir cachés, au contrôle et à un climat tendu",
        "it": "sovraccarico da lotte di potere nascoste, controllo e clima tossico",
        "de": "Überlastung durch verdeckte Machtkämpfe, Kontrolle und toxisches Umfeld",
        "ar": "الإنهاك من صراعات النفوذ الخفية ومحاولات السيطرة والأجواء المشحونة",
        "tr": "gizli güç savaşları, kontrol mücadeleleri ve toksik ortam kaynaklı yük",
    },
    "Neptune": {
        "ru": "потерю ресурса при размытых целях, хаосе и отсутствии конкретных ориентиров",
        "en": "energy drain under vague goals, chaos, and missing concrete benchmarks",
        "es": "pérdida de energía ante metas difusas, caos y falta de referentes claros",
        "pt": "perda de foco diante de metas vagas, caos e falta de direção prática",
        "fr": "perte d'élan face aux objectifs flous, au chaos et au manque de repères",
        "it": "dispersione energetica per obiettivi vaghi, caos e mancanza di punti fermi",
        "de": "Energieverlust bei schwammigen Zielen, Chaos und fehlenden Leitplanken",
        "ar": "استنزاف الطاقة وسط الأهداف الضبابية والفوضى وغياب المعايير الواضحة",
        "tr": "belirsiz hedefler, kaos ve net ölçütlerin yokluğunda enerji kaybı",
    },
    "Mars": {
        "ru": "быстрый перегрев в хаотичном прессинге, конфликтах и гонке без отдачи",
        "en": "rapid burnout in chaotic crunch, constant friction, and effort without payoff",
        "es": "desgaste rápido bajo presión caótica, fricción constante y esfuerzo sin retorno",
        "pt": "superaquecimento rápido sob pressão caótica, atritos e esforço sem retorno",
        "fr": "surchauffe rapide sous pression chaotique, conflits et efforts sans retour",
        "it": "rapido esaurimento tra pressioni caotiche, conflitti e sforzi senza ritorno",
        "de": "schnelles Ausbrennen bei chaotischem Zeitdruck, Reibung und wenig Ertrag",
        "ar": "احتراق سريع تحت الضغط الفوضوي والاحتكاك المستمر دون عائد ملموس",
        "tr": "kaotik baskı, sürekli çatışma ve karşılıksız tempoda hızlı tükenme",
    },
    "Moon": {
        "ru": "эмоциональное истощение в холодной, недружелюбной атмосфере и без живого отклика",
        "en": "emotional exhaustion in a cold climate lacking human warmth or genuine feedback",
        "es": "agotamiento emocional en entornos fríos sin empatía ni respuesta humana",
        "pt": "exaustão emocional em ambientes frios, sem acolhimento nem troca real",
        "fr": "épuisement émotionnel dans un climat froid et dépourvu de chaleur humaine",
        "it": "esaurimento emotivo in un clima freddo e privo di reale coinvolgimento",
        "de": "emotionale Erschöpfung in kühler Atmosphäre ohne echte Resonanz",
        "ar": "استنزاف عاطفي في بيئة باردة تفتقر إلى الدفء والتفاعل الإنساني الصادق",
        "tr": "soğuk, empatisiz ve insani karşılığı olmayan bir atmosferde duygusal yıpranma",
    },
    "Venus": {
        "ru": "потеря мотивации в неэстетичной среде, жёстком торге и конфликтных переговорах",
        "en": "loss of drive in harsh aesthetics, aggressive bargaining, and abrasive negotiations",
        "es": "desmotivación en entornos poco armónicos, regateo duro y trato áspero",
        "pt": "desânimo em ambientes sem harmonia, barganha dura e negociações ásperas",
        "fr": "perte de motivation dans un cadre rude, les marchandages durs et les tensions",
        "it": "calo di motivazione in contesti disarmonici, trattative dure e attriti",
        "de": "Motivationsverlust in rauer Umgebung, hartem Feilschen und Konfliktdruck",
        "ar": "فقدان الحافز في البيئات الجافة والمفاوضات القاسية الخالية من الانسجام",
        "tr": "uyumsuz estetik, sert pazarlık ve çatışmalı müzakerelerde motivasyon kaybı",
    },
    "Mercury": {
        "ru": "информационный перегруз от пустых созвонов, согласований и распыления внимания",
        "en": "mental overload from endless meetings, fragmented chatter, and context switching",
        "es": "saturación mental por reuniones vacías, trámites y dispersión constante",
        "pt": "sobrecarga mental por reuniões vazias, ruído e troca constante de foco",
        "fr": "surcharge mentale due aux réunions stériles, au bruit et à la dispersion",
        "it": "sovraccarico mentale da riunioni sterili, burocrazia e continua dispersione",
        "de": "mentale Überlastung durch endlose Meetings, Abstimmungen und Zersplitterung",
        "ar": "إرهاق ذهني من كثرة الاجتماعات العقيمة وتشتت الانتباه والتفاصيل المبعثرة",
        "tr": "boş toplantılar, bitmeyen onaylar ve dağınık iletişimden doğan zihinsel yük",
    },
    "Jupiter": {
        "ru": "просадку интереса в мелких однотипных задачах без масштаба и роста",
        "en": "loss of spark in narrow, repetitive tasks with no room to scale or grow",
        "es": "pérdida de interés en tareas pequeñas y repetitivas sin escala ni crecimiento",
        "pt": "perda de entusiasmo em tarefas pequenas e repetitivas sem escala",
        "fr": "perte d'élan dans des tâches étroites et répétitives sans perspective d'essor",
        "it": "calo di interesse in compiti ristretti e ripetitivi senza respiro né crescita",
        "de": "Interessenverlust bei kleinteiligen Routineaufgaben ohne Wachstumsspielraum",
        "ar": "فتور الحماس في المهام الضيقة المتكررة التي تخلو من التوسع والنمو",
        "tr": "büyüme ve ölçek alanı sunmayan dar, tekrarlayıcı işlerde heves kaybı",
    },
    "Sun": {
        "ru": "выгорание в теневой роли, где не видно вашего авторского вклада и признания",
        "en": "burnout in invisible roles where your authorship and contribution go unrecognized",
        "es": "desgaste en roles invisibles donde tu autoría y aporte pasan desapercibidos",
        "pt": "desgaste em papéis invisíveis onde sua autoria e entrega não são reconhecidas",
        "fr": "usure dans des rôles effacés où votre contribution et votre signature restent invisibles",
        "it": "esaurimento in ruoli invisibili dove il tuo contributo personale non emerge",
        "de": "Ausbrennen in unsichtbaren Rollen ohne Anerkennung der eigenen Handschrift",
        "ar": "الاحتراق في الأدوار الهامشية التي يغيب فيها التقدير وبصمتك الشخصية",
        "tr": "özgün katkının ve imzanın görünmediği gölge rollerde tükenmişlik",
    },
}

_SPORT_BURNOUT_CAUSE_I18N: Dict[str, Dict[str, str]] = {
    "Saturn": {
        "ru": "усталость от монотонной зубрёжки без ощутимого прогресса, жёсткого прессинга тренера и слишком тесных рамок секции",
        "en": "burnout from monotonous drills with little visible progress, harsh coaching pressure, and rigid training limits",
        "es": "desgaste por repeticiones monótonas sin avance claro, presión excesiva del entrenador y normas rígidas",
        "pt": "cansaço por treinos repetitivos sem evolução visível, pressão dura do técnico e regras rígidas",
        "fr": "lassitude face aux gammes monotones sans progrès visible, à la pression du coach et au cadre trop rigide",
        "it": "calo per esercizi ripetitivi senza progressi evidenti, pressione dell'allenatore e regole troppo rigide",
        "de": "Ermüdung durch eintönigen Drill ohne spürbaren Fortschritt, harten Trainerdruck und zu enge Vorgaben",
        "ar": "الفتور من التكرار الرتيب دون تقدم ملموس وضغط المدرب القاسي والقيود الضيقة",
        "tr": "belirgin ilerleme olmadan tekdüze tekrarlardan, sert koç baskısından ve dar kalıplardan tükenme",
    },
    "Uranus": {
        "ru": "потерю драйва в однообразных упражнениях по шаблону без свободы темпа и новых связок",
        "en": "loss of drive in rigid copy-paste workouts with zero pacing freedom or fresh combinations",
        "es": "pérdida de chispa en rutinas calcadas sin libertad de ritmo ni variaciones nuevas",
        "pt": "perda de energia em treinos engessados sem liberdade de ritmo ou novas variações",
        "fr": "perte d’élan dans des séances figées sans liberté d’allure ni nouvelles combinaisons",
        "it": "calo di spinta in allenamenti tutti uguali senza libertà di ritmo né nuove sequenze",
        "de": "Motivationsverlust bei starren Einheitsübungen ohne Tempofreiheit und neue Reize",
        "ar": "فقدان الحماس في التمارين النمطية المتكررة دون حرية في الإيقاع أو تنويع الحركات",
        "tr": "tempo özgürlüğü ve yeni hareket çeşitliliği olmayan kalıp antrenmanlarda motivasyon kaybı",
    },
    "Pluto": {
        "ru": "перегрузку от жёсткой дедовщины, токсичного соперничества и тренировок через насилие над телом",
        "en": "overload from toxic locker-room rivalry, harsh pecking orders, and pushing the body past safe recovery",
        "es": "sobrecarga por rivalidad tóxica, ambiente duro en el vestuario y forzar el cuerpo sin descanso",
        "pt": "sobrecarga por rivalidade tóxica, clima pesado no grupo e esforço além da recuperação",
        "fr": "surcharge liée aux rivalités toxiques, aux rapports de force et au surentraînement sans récupération",
        "it": "sovraccarico da rivalità tossica, clima teso nello spogliatoio e sforzo oltre il recupero",
        "de": "Überlastung durch giftige Konkurrenz, harten Machtkampf im Team und Training über die Grenze",
        "ar": "الإجهاد من التنافس السام والأجواء المشحونة والضغط على الجسد فوق طاقته",
        "tr": "toksik rekabet, sert güç yarışları ve toparlanma olmadan bedeni zorlamaktan doğan aşırı yük",
    },
    "Neptune": {
        "ru": "расфокус на тренировках без чётких замеров, цели и понятной техники движения",
        "en": "drifting focus in sessions lacking measurable benchmarks, clear technique cues, or a target goal",
        "es": "desenfoque en entrenamientos sin metas medibles ni pautas técnicas claras",
        "pt": "dispersão em treinos sem metas claras, técnica definida ou acompanhamento de evolução",
        "fr": "dispersion dans des entraînements sans repères mesurables ni technique claire",
        "it": "dispersione in allenamenti privi di riferimenti chiari, tecnica precisa e obiettivi",
        "de": "Fokusverlust bei Training ohne klare Messwerte, saubere Technikvorgabe oder klares Ziel",
        "ar": "تشتت التركيز في تمارين تفتقر إلى قياسات واضحة وأهداف محددة وتقنية مضبوطة",
        "tr": "ölçülebilir hedefleri ve net teknik yönlendirmesi olmayan antrenmanlarda odak kaybı",
    },
    "Mars": {
        "ru": "быстрый перегрев и риск травмы от рваного старта, суеты и гонки на износ без разминки",
        "en": "early burnout and strain risk from rushed starts, chaotic intensity, and skipping warm-up and recovery",
        "es": "sobrecarga y riesgo de lesión por arranques bruscos, prisa y falta de calentamiento",
        "pt": "desgaste rápido e risco de lesão por arranques bruscos e treinos sem aquecimento",
        "fr": "surchauffe rapide et risque de blessure par départs brutaux sans échauffement ni récupération",
        "it": "affaticamento rapido e rischio di infortuni per partenze brusche senza riscaldamento",
        "de": "schnelles Ausbrennen und Verletzungsrisiko durch überhastete Starts ohne Aufwärmen",
        "ar": "الاحتراق السريع وخطر الإجهاد من البدايات المتسرعة والحماس الفوضوي دون إحماء",
        "tr": "ısınmasız ani yüklenmeler, telaşlı tempo ve dinlenmesiz eforla hızlı tükenme",
    },
    "Moon": {
        "ru": "эмоциональное истощение в холодной, недружелюбной атмосфере группы и без живой поддержки",
        "en": "emotional drain in a cold, unfriendly gym or team climate lacking encouragement",
        "es": "desgaste emocional en grupos fríos, poco cercanos y sin respaldo anímico",
        "pt": "esgotamento emocional em grupos frios, sem acolhimento nem incentivo real",
        "fr": "fatigue morale dans un club froid et peu accueillant sans vrai soutien collectif",
        "it": "stanchezza emotiva in un gruppo freddo e distante privo di reale sostegno",
        "de": "emotionale Erschöpfung in einer kühlen Trainingsgruppe ohne Miteinander und Zuspruch",
        "ar": "استنزاف عاطفي في أجواء تدريب باردة تفتقر إلى الدعم والود",
        "tr": "soğuk, desteksiz ve mesafeli bir spor ortamında duygusal yorgunluk",
    },
    "Venus": {
        "ru": "потерю желания заниматься в некомфортном зале, грубой среде и без красоты движения",
        "en": "losing motivation in harsh, uncomfortable facilities with rough coaching and zero aesthetic flow",
        "es": "desmotivación en espacios incómodos, trato brusco y cero placer estético al moverse",
        "pt": "desânimo em espaços desconfortáveis, ambiente rude e sem leveza no movimento",
        "fr": "perte d’envie dans une salle inconfortable, une ambiance rude et sans plaisir du geste",
        "it": "calo di voglia in palestre scomode, modi bruschi e assenza di armonia nel gesto",
        "de": "Lustverlust in ungemütlicher Halle, rauem Ton und ohne Freude an sauberer Bewegung",
        "ar": "فقدان الرغبة في التمرين داخل مكان غير مريح وبأسلوب خشن خالٍ من الجمال والانسيابية",
        "tr": "rahatsız spor alanları, kaba ortam ve hareket estetiğinin olmadığı yerde istek kaybı",
    },
    "Mercury": {
        "ru": "усталость от лишних объяснений, постоянных поправок техники и суеты вместо чистого ритма",
        "en": "mental fatigue from over-coaching, nonstop verbal corrections, and fragmented drills breaking flow",
        "es": "cansancio por exceso de teoría, correcciones constantes y pausas que cortan el ritmo",
        "pt": "cansaço por excesso de falatório técnico, correções sem fim e quebras de ritmo",
        "fr": "fatigue liée aux consignes incessantes et aux corrections verbales qui cassent le rythme",
        "it": "stanchezza per troppe spiegazioni, correzioni continue e pause che spezzano il ritmo",
        "de": "Kopfmüdigkeit durch zu viele Erklärungen, ständige Korrekturen und zerstückelten Ablauf",
        "ar": "إرهاق ذهني من كثرة التعليمات والتصحيحات المستمرة التي تقطع انسيابية التمرين",
        "tr": "sürekli sözel düzeltmeler, aşırı teori ve akışı bölen gereksiz kalabalıktan zihinsel yorgunluk",
    },
    "Jupiter": {
        "ru": "скуку в мелкой однотипной разминке без азарта, роста дистанции и амбициозной цели",
        "en": "boredom in small repetitive drills with no challenge, rising distances, or inspiring goal",
        "es": "aburrimiento en ejercicios cortos y repetitivos sin reto ni meta estimulante",
        "pt": "tédio em exercícios pequenos e repetitivos sem desafio nem meta animadora",
        "fr": "ennui dans de petits exercices répétitifs sans défi ni progression ambitieuse",
        "it": "noia in esercizi brevi e ripetitivi senza sfida né obiettivi stimolanti",
        "de": "Langeweile bei kleinteiligen Routineübungen ohne Steigerung und sportliches Ziel",
        "ar": "ملل في التمارين الصغيرة المتكررة التي تخلو من التحدي والتدرج نحو هدف كبير",
        "tr": "büyük hedef ve mesafe artışı sunmayan küçük, tekrarlayıcı egzersizlerde sıkılma",
    },
    "Sun": {
        "ru": "потерю запала на скамейке запасных или в роли без заметного личного результата",
        "en": "losing fire when stuck on the sidelines with no visible personal milestone or spotlight",
        "es": "pérdida de impulso al quedar en segundo plano sin logros personales visibles",
        "pt": "desânimo ao ficar na reserva sem metas pessoais nem reconhecimento visível",
        "fr": "baisse de flamme sur le banc de touche sans défi personnel ni résultat visible",
        "it": "calo di grinta in panchina o in ruoli anonimi senza traguardi personali visibili",
        "de": "Motivationsabfall auf der Ersatzbank ohne sichtbares eigenes Ziel oder Erfolgserlebnis",
        "ar": "فتور الحماس في الأدوار الثانوية دون إنجاز شخصي واضح أو حضور ملموس",
        "tr": "yedek kulübesinde kalınca veya görünür kişisel ilerleme olmayınca heves kaybı",
    },
}

_PET_BURNOUT_CAUSE_I18N: Dict[str, Dict[str, str]] = {
    "Saturn": {
        "ru": "усталость от упрямого нрава питомца, строгих ограничений по выгулу и сложной дрессировки",
        "en": "fatigue from a stubborn temperament, rigid walking schedules, and demanding obedience work",
        "es": "cansancio por un carácter terco, horarios rígidos de paseo y adiestramiento exigente",
        "pt": "cansaço com temperamento teimoso, rotina rígida de passeios e treino exigente",
        "fr": "fatigue liée à un tempérament têtu, des sorties contraintes et une éducation exigeante",
        "it": "stanchezza per un carattere testardo, orari rigidi e addestramento impegnativo",
        "de": "Ermüdung durch stures Temperament, starre Gassi-Zeiten und strenge Erziehung",
        "ar": "التعب من الطباع العنيدة ومواعيد التمشية الصارمة وصعوبة التدريب",
        "tr": "inatçı mizaç, katı yürüyüş saatleri ve zorlu eğitim temposundan yorgunluk",
    },
    "Uranus": {
        "ru": "стресс от непредсказуемых шалостей, порчи вещей и гиперактивности дома",
        "en": "stress from unpredictable antics, chewed belongings, and restless energy indoors",
        "es": "estrés por travesuras impredecibles, objetos mordidos y nerviosismo en casa",
        "pt": "estresse com travessuras imprevisíveis, objetos estragados e agitação dentro de casa",
        "fr": "stress face aux bêtises imprévisibles, aux dégâts et à l’agitation à la maison",
        "it": "stress per marachelle imprevedibili, oggetti rovinati e iperattività in casa",
        "de": "Stress durch unberechenbare Streiche, zerkaute Dinge und Unruhe in der Wohnung",
        "ar": "توتر من الشغب المفاجئ وإتلاف الأغراض وفرط الحركة داخل البيت",
        "tr": "öngörülemez yaramazlık, eşyalara zarar verme ve ev içi huzursuzluktan stres",
    },
    "Pluto": {
        "ru": "напряжение от борьбы за лидерство с питомцем, ревности и охранной агрессии",
        "en": "tension from dominance clashes, territorial jealousy, and sharp guarding instincts",
        "es": "tensión por choques de liderazgo, celos territoriales y conducta protectora intensa",
        "pt": "tensão por disputa de liderança, ciúme territorial e instinto de guarda intenso",
        "fr": "tension liée aux rapports de force, à la jalousie territoriale et à la garde intense",
        "it": "tensione per sfide di leadership, gelosia territoriale e istinto di guardia forte",
        "de": "Spannung durch Machtkämpfe, territoriale Eifersucht und starken Schutztrieb",
        "ar": "توتر من صراع السيطرة والغيرة المكانية وغريزة الحراسة الحادة",
        "tr": "liderlik çekişmesi, alan kıskançlığı ve sert koruma içgüdüsünden gerilim",
    },
    "Neptune": {
        "ru": "перегруз от пугающей пугливости, аллергий и чувствительного ухода",
        "en": "drain from fragile nerves, sensitive digestion, and high-maintenance daily care",
        "es": "desgaste por miedos sensibles, salud delicada y cuidados constantes",
        "pt": "desgaste com medos sensíveis, saúde delicada e cuidados contínuos",
        "fr": "fatigue liée à une grande nervosité, une santé fragile et des soins attentifs",
        "it": "stanchezza per forte sensibilità, salute delicata e cure continue",
        "de": "Belastung durch Schreckhaftigkeit, empfindliche Pflege und häufige Sorgen",
        "ar": "إجهاد من الحساسية المفرطة والخوف السريع ومتطلبات العناية الدقيقة",
        "tr": "aşırı ürkeklik, hassas bakım ve sürekli ilgi ihtiyacından yorgunluk",
    },
    "Mars": {
        "ru": "быстрое выгорание от безудержной энергии питомца, натянутого поводка и ранних подъёмов",
        "en": "burnout from relentless stamina, leash pulling, and nonstop active walks",
        "es": "agotamiento por energía inagotable, tirones de correa y paseos muy intensos",
        "pt": "esgotamento por energia sem fim, puxões na guia e passeios muito intensos",
        "fr": "épuisement face à une énergie débordante, aux tractions en laisse et au rythme soutenu",
        "it": "esaurimento per energia inesauribile, strattoni al guinzaglio e uscite intense",
        "de": "Erschöpfung durch unbändige Energie, Ziehen an der Leine und frühe Runden",
        "ar": "إرهاق سريع من فرط نشاط الحيوان وشد المقود والحاجة إلى مشي متواصل",
        "tr": "bitmeyen enerji, tasma çekiştirme ve yoğun yürüyüş temposundan hızlı yorulma",
    },
    "Moon": {
        "ru": "тревогу от сильной привязанности питомца, воя в одиночестве и зависимости от вашего настроения",
        "en": "drain from separation anxiety, vocal whining alone, and constant emotional clinging",
        "es": "desgaste por ansiedad por separación, llanto al quedarse solo y apego constante",
        "pt": "desgaste por ansiedade de separação, choro ao ficar só e apego contínuo",
        "fr": "fatigue due à l’anxiété de séparation et au besoin affectif permanent",
        "it": "stanchezza per ansia da separazione, guaiti da solo e forte bisogno emotivo",
        "de": "Belastung durch Trennungsangst, Jaulen allein und ständige Anhänglichkeit",
        "ar": "قلق من التعلق المفرط وبكاء الحيوان عند البقاء وحيداً",
        "tr": "ayrılık kaygısı, yalnız kalınca ağlama ve sürekli ilgi beklentisinden yorgunluk",
    },
    "Venus": {
        "ru": "раздражение от бесконечной линьки, слюней и беспорядка в эстетичном доме",
        "en": "frustration from heavy shedding, muddy paws, and mess in a tidy living space",
        "es": "molestia por muda abundante, huellas y desorden en un hogar cuidado",
        "pt": "incômodo com queda intensa de pelos, patinhas sujas e bagunça em casa",
        "fr": "agacement lié à la perte de poils, aux traces et au désordre dans un foyer soigné",
        "it": "fastidio per perdita di pelo, disordine e poco decoro in una casa curata",
        "de": "Genervtheit durch starkes Haaren, Schmutzpfoten und Unordnung daheim",
        "ar": "انزعاج من تساقط الشعر الكثيف والفوضى داخل المنزل المرتب",
        "tr": "yoğun tüy dökümü ve düzenli evde oluşan dağınıklıktan doğan rahatsızlık",
    },
    "Mercury": {
        "ru": "шумовую усталость от постоянного лая, суеты и реакции на каждый шорох за дверью",
        "en": "noise fatigue from alert barking, restless pacing, and reacting to every hallway sound",
        "es": "fatiga por ladridos constantes, inquietud y reacción a cualquier ruido externo",
        "pt": "cansaço sonoro por latidos frequentes, agitação e alerta a qualquer barulho",
        "fr": "fatigue sonore due aux aboiements d’alerte et à l’agitation au moindre bruit",
        "it": "fatica per abbaio continuo, irrequietezza e reazioni a ogni rumore fuori",
        "de": "Lärmermüdung durch häufiges Bellen, Unruhe und Reaktionen auf jedes Geräusch",
        "ar": "إرهاق من النباح المستمر والانتباه المفرط لكل صوت خارج البيت",
        "tr": "sürekli havlama, yerinde duramama ve her sese tepki vermekten doğan gürültü yorgunluğu",
    },
    "Jupiter": {
        "ru": "хлопоты из-за крупных габаритов питомца, тесноты квартиры и высокой стоимости содержания",
        "en": "strain from oversized space needs, cramped apartment living, and steep upkeep costs",
        "es": "complicaciones por tamaño grande en piso pequeño y alto coste de mantenimiento",
        "pt": "peso do porte grande em apartamento pequeno e custo alto de cuidados",
        "fr": "contrainte liée au grand gabarit en appartement et aux frais d’entretien élevés",
        "it": "fatica per stazza grande in spazi stretti e costi elevati di gestione",
        "de": "Aufwand durch große Körpermaße in kleiner Wohnung und hohe Haltungskosten",
        "ar": "صعوبة الحجم الكبير في الشقق الضيقة وارتفاع تكاليف الرعاية",
        "tr": "küçük evde büyük ırkın alan ihtiyacı ve yüksek bakım maliyetlerinden zorlanma",
    },
    "Sun": {
        "ru": "усталость от необходимости постоянно развлекать питомца и быть центром его внимания",
        "en": "fatigue from having to entertain the pet nonstop and stay its constant center of attention",
        "es": "cansancio por tener que entretenerlo sin pausa y ser siempre su centro de atención",
        "pt": "cansaço por precisar entreter o pet o tempo todo e ser o centro da atenção dele",
        "fr": "fatigue à devoir divertir l’animal sans cesse et rester son unique repère",
        "it": "stanchezza nel dover intrattenere sempre l’animale ed essere il suo unico riferimento",
        "de": "Erschöpfung durch ständigen Bespaßungsdruck und ungeteilte Aufmerksamkeit",
        "ar": "تعب من الحاجة المستمرة لإسعاد الحيوان الأليف والبقاء محور اهتمامه الدائم",
        "tr": "evcil hayvanı sürekli oyalama ve ilgi odağı olma zorunluluğundan yorgunluk",
    },
}


def _build_burnout_fact(
    sig: Dict[str, Any],
    anti_matches: Optional[List[Dict[str, Any]]],
    topic: str,
    lang: str,
) -> Optional[Dict[str, Any]]:
    """Deterministic risk/burnout card differentiated by triggering tension planet or weakest element."""
    if not anti_matches:
        return None
    anti0 = anti_matches[0]
    anti_name = str(anti0.get("name") or "")
    if not anti_name:
        return None

    tense = next(
        (
            a for a in (sig.get("all_aspects") or [])
            if a.get("aspect") in ("Square", "Opposition")
            and a.get("p1") in PERSONAL_SOCIAL_PLANETS
            and a.get("p2") in PERSONAL_SOCIAL_PLANETS
        ),
        None,
    ) or next((a for a in (sig.get("all_aspects") or []) if a.get("aspect") in ("Square", "Opposition")), None)

    weak_el = min((sig.get("elem_shares") or {"earth": 0.25}).items(), key=lambda kv: kv[1])[0]
    weak_el_label = _pick_lang(ELEMENT_LABELS.get(weak_el), lang)

    if tense:
        p1_raw, p2_raw = str(tense["p1"]), str(tense["p2"])
        p1_l = _pick_lang(PLANET_LABELS.get(p1_raw), lang)
        p2_l = _pick_lang(PLANET_LABELS.get(p2_raw), lang)
        asp_l = _pick_lang(ASPECT_LABELS.get(tense["aspect"]), lang)
        trigger_p = next((p for p in _BURNOUT_TRIGGER_PRIORITY if p in (p1_raw, p2_raw)), "Mars")
        if topic == "sport":
            cause_dict = _SPORT_BURNOUT_CAUSE_I18N.get(trigger_p)
        elif topic == "pets":
            cause_dict = _PET_BURNOUT_CAUSE_I18N.get(trigger_p)
        else:
            cause_dict = _BURNOUT_CAUSE_I18N.get(trigger_p)
        cause_txt = _pick_lang(cause_dict, lang)
        friction_note = {
            "ru": f"Контакт {p1_l} {asp_l} {p2_l} ({tense['orb']:.1f}°) провоцирует {cause_txt}.",
            "en": f"{p1_l} {asp_l} {p2_l} ({tense['orb']:.1f}°) triggers {cause_txt}.",
            "es": f"{p1_l} {asp_l} {p2_l} ({tense['orb']:.1f}°) provoca {cause_txt}.",
            "pt": f"{p1_l} {asp_l} {p2_l} ({tense['orb']:.1f}°) gera {cause_txt}.",
            "fr": f"{p1_l} {asp_l} {p2_l} ({tense['orb']:.1f}°) entraîne : {cause_txt}.",
            "it": f"{p1_l} {asp_l} {p2_l} ({tense['orb']:.1f}°) genera {cause_txt}.",
            "de": f"{p1_l} {asp_l} {p2_l} ({tense['orb']:.1f}°) begünstigt {cause_txt}.",
            "ar": f"الاتصال {p1_l} {asp_l} {p2_l} ({tense['orb']:.1f}°) يسبب {cause_txt}.",
            "tr": f"{p1_l} {asp_l} {p2_l} ({tense['orb']:.1f}°), {cause_txt} yaratabilir.",
        }
    else:
        friction_note = {
            "ru": f"Низкий запас стихии «{weak_el_label}» требует беречь темп и не тащить на себе нетиповую рутину в одиночку.",
            "en": f"Lower {weak_el_label} reserve means mismatched routines drain energy unless balanced with clear boundaries.",
            "es": f"Menor reserva de {weak_el_label} exige cuidar límites ante rutinas desalineadas.",
            "pt": f"Menor reserva de {weak_el_label} pede limites claros diante de rotinas desalinhadas.",
            "fr": f"Une réserve plus fine en {weak_el_label} demande de préserver son rythme face aux tâches inadaptées.",
            "it": f"Una riserva minore di {weak_el_label} richiede confini chiari nelle routine non affini.",
            "de": f"Ein geringerer {weak_el_label}-Anteil verlangt klare Grenzen bei unpassenden Routinen.",
            "ar": f"انخفاض عنصر {weak_el_label} يتطلب حماية طاقتك من المهام الروتينية غير الملائمة.",
            "tr": f"Düşük {weak_el_label} rezervi nedeniyle uyumsuz rutinlerde net sınırlar korumak gerekir.",
        }

    titles = {
        "ru": f"Зона риска и выгорания: {anti_name}",
        "en": f"Risk & Burnout Zone: {anti_name}",
        "es": f"Zona de desgaste: {anti_name}",
        "pt": f"Zona de risco e desgaste: {anti_name}",
        "fr": f"Zone de risque et d'usure : {anti_name}",
        "it": f"Zona di rischio e stress: {anti_name}",
        "de": f"Risiko- & Erschöpfungszone: {anti_name}",
        "ar": f"منطقة الاستنزاف والإرهاق: {anti_name}",
        "tr": f"Risk ve Tükenme Alanı: {anti_name}",
    }
    return {
        "id": "burnout_zone",
        "kind": "burnout",
        "title": titles.get(lang, titles["en"]),
        "detail": friction_note.get(lang, friction_note["en"]),
        "key": f"burnout:{anti0.get('id', 'anti')}:{weak_el}",
    }


def _build_vocation_astro_facts(
    sig: Dict[str, Any],
    topic: str,
    lang: str,
    anti_matches: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    voc = sig["vocation"]
    facts: List[Dict[str, Any]] = []
    mc_sign = sig["mc_sign"]
    mc_sign_l = _pick_lang(SIGN_LABELS.get(mc_sign), lang)
    rmc = voc.get("r_mc_mod") or "Saturn"
    rmc_l = _pick_lang(PLANET_LABELS.get(rmc), lang)
    rmc_h = voc.get("r_mc_house") or 10
    rmc_h_str = _house_fmt(rmc_h, lang)
    channel_txt = _pick_lang(R_MC_HOUSE_CHANNEL_I18N.get(rmc_h), lang)

    conj_parts = [
        f"{_pick_lang(PLANET_LABELS.get(p), lang)} ☌ MC ({orb:.1f}°)"
        for p, orb in (voc.get("mc_conj") or [])[:2]
    ]
    conj_suffix = f"; {', '.join(conj_parts)}" if conj_parts else ""

    # 1. MC & Ruler Axis
    f1_title = {
        "ru": f"Ось цели: MC в знаке {mc_sign_l}",
        "en": f"Vocation Axis: Midheaven in {mc_sign_l}",
        "es": f"Eje de vocación: MC en {mc_sign_l}",
        "pt": f"Eixo de vocação: MC em {mc_sign_l}",
        "fr": f"Axe de vocation : MC en {mc_sign_l}",
        "it": f"Asse di vocazione: MC in {mc_sign_l}",
        "de": f"Berufungsachse: MC in {mc_sign_l}",
        "ar": f"محور الهدف: MC في برج {mc_sign_l}",
        "tr": f"Kariyer Aksı: MC {mc_sign_l} burcunda",
    }
    f1_detail = {
        "ru": f"Управитель {rmc_l} в {rmc_h_str}{conj_suffix} — реализация через {channel_txt}.",
        "en": f"Ruler {rmc_l} in {rmc_h_str}{conj_suffix} — realization through {channel_txt}.",
        "es": f"Regente {rmc_l} en {rmc_h_str}{conj_suffix} — realización mediante {channel_txt}.",
        "pt": f"Regente {rmc_l} em {rmc_h_str}{conj_suffix} — realização via {channel_txt}.",
        "fr": f"Maître {rmc_l} en {rmc_h_str}{conj_suffix} — réalisation par {channel_txt}.",
        "it": f"Governatore {rmc_l} in {rmc_h_str}{conj_suffix} — realizzazione tramite {channel_txt}.",
        "de": f"Herrscher {rmc_l} in {rmc_h_str}{conj_suffix} — Entfaltung über {channel_txt}.",
        "ar": f"الحاكم {rmc_l} في {rmc_h_str}{conj_suffix} — تحقق عبر {channel_txt}.",
        "tr": f"Yönetici {rmc_l} {rmc_h_str} konumunda{conj_suffix} — {channel_txt} ile ilerleme.",
    }
    facts.append({
        "id": "mc_axis",
        "kind": "houses",
        "title": f1_title.get(lang, f1_title["en"]),
        "detail": f1_detail.get(lang, f1_detail["en"]),
        "key": f"MC:{mc_sign}_RMC:{rmc}:H{rmc_h}",
    })

    # 2. Primary Vocation House Link
    priority_links = ("6-3", "2-6", "6-10", "2-10", "10-3", "10-7", "10-8", "10-5", "10-9", "10-11", "10-12", "2-8", "6-12")
    chart_links = voc.get("house_links") or {}
    best_link = next((lk for lk in priority_links if lk in chart_links), None)
    if not best_link and chart_links:
        best_link = next(iter(chart_links.keys()))

    if best_link:
        a_s, b_s = best_link.split("-")
        reasons = (voc.get("house_link_reasons") or {}).get(best_link) or []
        raw_bits: List[str] = []
        co_ruler_planets = {str(rs.get("planet") or "") for rs in reasons if rs.get("kind") == "co_ruler"}
        for rs in reasons:
            if rs["kind"] == "ruler_in":
                if str(rs.get("planet") or "") in co_ruler_planets:
                    continue
                pl = _pick_lang(PLANET_LABELS.get(rs["planet"]), lang)
                raw_bits.append(f"{pl} {_in_house_fmt(rs['to'], lang)}")
            elif rs["kind"] == "co_ruler":
                pl = _pick_lang(PLANET_LABELS.get(rs["planet"]), lang)
                ha, hb = rs.get("from"), rs.get("to")
                rh = rs.get("real_house") or rs.get("to")
                co_tpl = {
                    "ru": f"общий управитель {ha}-го и {hb}-го домов: {pl} {_in_house_fmt(rh, lang)}",
                    "en": f"shared ruler of Houses {ha} & {hb}: {pl} {_in_house_fmt(rh, lang)}",
                    "es": f"regente común de Casas {ha} y {hb}: {pl} {_in_house_fmt(rh, lang)}",
                    "pt": f"regente comum das Casas {ha} e {hb}: {pl} {_in_house_fmt(rh, lang)}",
                    "fr": f"maître commun des Maisons {ha} et {hb} : {pl} {_in_house_fmt(rh, lang)}",
                    "it": f"governatore comune delle Case {ha} e {hb}: {pl} {_in_house_fmt(rh, lang)}",
                    "de": f"gemeinsamer Herrscher von Haus {ha} & {hb}: {pl} {_in_house_fmt(rh, lang)}",
                    "ar": f"الحاكم المشترك للبيتين {ha} و{hb}: {pl} {_in_house_fmt(rh, lang)}",
                    "tr": f"{ha}. ve {hb}. Evlerin ortak yöneticisi: {pl} {_in_house_fmt(rh, lang)}",
                }
                raw_bits.append(co_tpl.get(lang, co_tpl["en"]))
            elif rs["kind"] == "aspect":
                p1 = _pick_lang(PLANET_LABELS.get(rs["p1"]), lang)
                p2 = _pick_lang(PLANET_LABELS.get(rs["p2"]), lang)
                al = _pick_lang(ASPECT_LABELS.get(rs["aspect"].capitalize()), lang)
                raw_bits.append(f"{p1} {al} {p2} ({rs['orb']:.1f}°)")
        actor_bits = list(dict.fromkeys(raw_bits))[:2]
        actors_str = f" ({'; '.join(actor_bits)})" if actor_bits else ""
        link_meaning = _pick_lang(VOCATION_LINK_MEANING_I18N.get(best_link), lang)
        # Optionally append second strongest vocation link (e.g. 2-6 alongside 6-3) for fuller chart explanation
        second_link = next((lk for lk in priority_links if lk in chart_links and lk != best_link), None)
        sec_suffix = ""
        if second_link:
            sa, sb = second_link.split("-")
            sec_map = {
                "ru": f" Дополнительно работает связка {sa} ↔ {sb}.",
                "en": f" Secondary link: {sa} ↔ {sb}.",
                "es": f" Vínculo adicional: {sa} ↔ {sb}.",
                "pt": f" Conexão adicional: {sa} ↔ {sb}.",
                "fr": f" Lien complémentaire : {sa} ↔ {sb}.",
                "it": f" Legame aggiuntivo: {sa} ↔ {sb}.",
                "de": f" Zusätzliche Verbindung: {sa} ↔ {sb}.",
                "ar": f" رابط إضافي: {sa} ↔ {sb}.",
                "tr": f" Ek ev bağı: {sa} ↔ {sb}.",
            }
            sec_suffix = sec_map.get(lang, sec_map["en"])
        f2_title = {
            "ru": f"Связка домов {a_s} ↔ {b_s}",
            "en": f"House Formula {a_s} ↔ {b_s}",
            "es": f"Fórmula de casas {a_s} ↔ {b_s}",
            "pt": f"Fórmula das casas {a_s} ↔ {b_s}",
            "fr": f"Formule des maisons {a_s} ↔ {b_s}",
            "it": f"Formula delle case {a_s} ↔ {b_s}",
            "de": f"Häuserformel {a_s} ↔ {b_s}",
            "ar": f"صيغة البيوت {a_s} ↔ {b_s}",
            "tr": f"Ev Bağlantısı {a_s} ↔ {b_s}",
        }
        f2_detail = {
            "ru": f"Активная связь {a_s} ↔ {b_s}{actors_str} — {link_meaning}.{sec_suffix}",
            "en": f"Active formula {a_s} ↔ {b_s}{actors_str} — {link_meaning}.{sec_suffix}",
            "es": f"Vínculo {a_s} ↔ {b_s}{actors_str} — {link_meaning}.{sec_suffix}",
            "pt": f"Conexão {a_s} ↔ {b_s}{actors_str} — {link_meaning}.{sec_suffix}",
            "fr": f"Lien actif {a_s} ↔ {b_s}{actors_str} — {link_meaning}.{sec_suffix}",
            "it": f"Legame attivo {a_s} ↔ {b_s}{actors_str} — {link_meaning}.{sec_suffix}",
            "de": f"Aktive Verbindung {a_s} ↔ {b_s}{actors_str} — {link_meaning}.{sec_suffix}",
            "ar": f"رابط {a_s} ↔ {b_s}{actors_str} — {link_meaning}.{sec_suffix}",
            "tr": f"Etkin bağ {a_s} ↔ {b_s}{actors_str} — {link_meaning}.{sec_suffix}",
        }
        facts.append({
            "id": "vocation_house_link",
            "kind": "houses",
            "title": f2_title.get(lang, f2_title["en"]),
            "detail": f2_detail.get(lang, f2_detail["en"]),
            "key": f"link_{best_link}",
        })

    # 3. Dignities (Sun..Saturn ONLY) or Key Topic Planet
    dig_entries = (voc.get("domiciles") or []) + (voc.get("exaltations") or [])
    if dig_entries:
        # Prioritize planets in angular/vocational houses (1,2,6,7,10)
        dig_entries.sort(key=lambda d: (0 if d["house"] in (1, 2, 6, 7, 10) else 1, d["house"]))
        dig_labels: List[str] = []
        for de in dig_entries[:2]:
            pl = _pick_lang(PLANET_LABELS.get(de["planet"]), lang)
            dtype = "domicile" if de in (voc.get("domiciles") or []) else "exaltation"
            dlbl = _pick_lang(DIGNITY_LABEL_I18N.get(dtype), lang)
            dig_labels.append(f"{pl} {dlbl} ({_in_house_fmt(de['house'], lang)})")
        joined_dig = ", ".join(dig_labels)
        f3_title = {
            "ru": f"Сильный ресурс: {joined_dig}",
            "en": f"Core Dignity: {joined_dig}",
            "es": f"Fuerza planetaria: {joined_dig}",
            "pt": f"Força planetária: {joined_dig}",
            "fr": f"Force planétaire : {joined_dig}",
            "it": f"Forza planetaria: {joined_dig}",
            "de": f"Planetenstärke: {joined_dig}",
            "ar": f"قوة الكواكب: {joined_dig}",
            "tr": f"Güçlü Gezegen: {joined_dig}",
        }
        f3_detail = {
            "ru": "Личные и социальные планеты в сильном положении дают устойчивую природную опору и быструю отдачу в профильных задачах.",
            "en": "Strong personal or social planets provide natural mastery, resilience, and high traction in aligned fields.",
            "es": "Planetas personales o sociales dignificados aportan solidez natural y ventaja práctica.",
            "pt": "Planetas pessoais ou sociais em dignidade dão domínio natural e consistência prática.",
            "fr": "Des planètes personnelles ou sociales en dignité offrent une maîtrise naturelle et durable.",
            "it": "Pianeti personali o sociali in dignità offrono padronanza naturale e resa costante.",
            "de": "Stark gestellte persönliche oder soziale Planeten liefern natürliche Meisterschaft und Ausdauer.",
            "ar": "تمنحك الكواكب القوية ثباتاً طبيعياً وكفاءة عالية في المجالات المتوافقة معها.",
            "tr": "Güçlü konumdaki kişisel ve sosyal gezegenler alanında doğal ustalık ve dayanıklılık sağlar.",
        }
        facts.append({
            "id": "dignity_resource",
            "kind": "planet",
            "title": f3_title.get(lang, f3_title["en"]),
            "detail": f3_detail.get(lang, f3_detail["en"]),
            "key": "dignity",
        })

    # 4. Exact Aspect to MC or R_MC (or Top Natal Aspect)
    key_asp = (voc.get("r_mc_aspects") or [None])[0] or (voc.get("mc_aspects") or [None])[0]
    if key_asp:
        is_to_mc = key_asp in (voc.get("mc_aspects") or [])
        anchor_l = "MC" if is_to_mc else rmc_l
        other_key = str(key_asp["planet"] or "")
        other_l = _pick_lang(PLANET_LABELS.get(other_key), lang)
        asp_l = _pick_lang(ASPECT_LABELS.get(key_asp["aspect"].capitalize()), lang)
        orb_s = f"{key_asp['orb']:.1f}°"
        f4_title = {
            "ru": f"Ключевой аспект цели: {anchor_l} — {other_l} ({asp_l}, {orb_s})",
            "en": f"Key Vocation Aspect: {anchor_l} {asp_l} {other_l} ({orb_s})",
            "es": f"Aspecto clave de vocación: {anchor_l} {asp_l} {other_l} ({orb_s})",
            "pt": f"Aspecto-chave de vocação: {anchor_l} {asp_l} {other_l} ({orb_s})",
            "fr": f"Aspect clé de vocation : {anchor_l} {asp_l} {other_l} ({orb_s})",
            "it": f"Aspetto chiave di vocazione: {anchor_l} {asp_l} {other_l} ({orb_s})",
            "de": f"Schlüsselaspekt Berufung: {anchor_l} {asp_l} {other_l} ({orb_s})",
            "ar": f"الزاوية المحورية للمهنة: {anchor_l} {asp_l} {other_l} ({orb_s})",
            "tr": f"Kilit Kariyer Açısı: {anchor_l} {asp_l} {other_l} ({orb_s})",
        }
        if other_key in ANGLE_ACCENT_LABELS:
            angle_l = _pick_lang(ANGLE_ACCENT_LABELS[other_key], lang)
            f4_detail = {
                "ru": f"Точный контакт ({orb_s}) напрямую усиливает связь вашей карьеры с {angle_l}.",
                "en": f"This tight aspect ({orb_s}) directly strengthens the link between your career vector and {angle_l}.",
                "es": f"Este aspecto exacto ({orb_s}) refuerza directamente la conexión de tu carrera con {angle_l}.",
                "pt": f"Este contato exato ({orb_s}) fortalece diretamente a ligação da sua carreira com {angle_l}.",
                "fr": f"Cet aspect précis ({orb_s}) renforce directement le lien de votre carrière avec {angle_l}.",
                "it": f"Questo contatto stretto ({orb_s}) rafforza direttamente il legame della tua carriera con {angle_l}.",
                "de": f"Dieser enge Aspekt ({orb_s}) verstärkt direkt die Verbindung deiner Berufung mit {angle_l}.",
                "ar": f"يعزز هذا الاتصال الدقيق ({orb_s}) ارتباط مسارك المهني مباشرة بـ {angle_l}.",
                "tr": f"Bu keskin açı ({orb_s}) kariyer yönünün {angle_l} olan bağını doğrudan güçlendirir.",
            }
        else:
            f4_detail = {
                "ru": f"Точный контакт ({orb_s}) напрямую связывает вектор вашей карьеры с энергией планеты {other_l}.",
                "en": f"This tight aspect ({orb_s}) directly links your career vector with {other_l}.",
                "es": f"Este aspecto exacto ({orb_s}) conecta directamente tu eje profesional con {other_l}.",
                "pt": f"Este contato exato ({orb_s}) liga diretamente seu eixo profissional a {other_l}.",
                "fr": f"Cet aspect précis ({orb_s}) relie directement votre axe professionnel à {other_l}.",
                "it": f"Questo contatto stretto ({orb_s}) collega direttamente la tua vocazione a {other_l}.",
                "de": f"Dieser enge Aspekt ({orb_s}) verknüpft deine berufliche Ausrichtung direkt mit {other_l}.",
                "ar": f"يربط هذا الاتصال الدقيق ({orb_s}) مسارك المهني مباشرة بطاقة {other_l}.",
                "tr": f"Bu keskin açı ({orb_s}) kariyer yönünü doğrudan {other_l} enerjisiyle birleştirir.",
            }
        facts.append({
            "id": "mc_aspect",
            "kind": "aspect",
            "title": f4_title.get(lang, f4_title["en"]),
            "detail": f4_detail.get(lang, f4_detail["en"]),
            "key": f"{key_asp['aspect']}_{key_asp['planet']}",
        })

    if len(facts) < 4:
        # Top-up with dominant element summary so UI always receives 4 distinct grounded cards
        dom_el = sig["dominant_element"]
        el_name = _pick_lang(ELEMENT_LABELS.get(dom_el), lang)
        el_pct = int(round(sig["elem_shares"].get(dom_el, 0.25) * 100))
        facts.append({
            "id": "element_modality",
            "kind": "element",
            "title": f"{el_name} ({el_pct}%)",
            "detail": _pick_lang(ELEMENT_DETAILS_I18N.get(dom_el), lang),
            "key": dom_el,
        })

    burnout = _build_burnout_fact(sig, anti_matches, topic, lang)
    res_facts = facts[:4]
    if burnout:
        res_facts.append(burnout)
    return res_facts


def _build_astro_facts(
    sig: Dict[str, Any],
    topic: str,
    lang: str,
    anti_matches: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    if topic in ("career", "education") and sig.get("has_birth_time"):
        return _build_vocation_astro_facts(sig, topic, lang, anti_matches=anti_matches)
    facts: List[Dict[str, Any]] = []
    dom_el = sig["dominant_element"]
    dom_mod = sig["dominant_modality"]
    el_pct = int(round(sig["elem_shares"].get(dom_el, 0.25) * 100))

    el_name = _pick_lang(ELEMENT_LABELS.get(dom_el), lang)
    mod_name = _pick_lang(MODALITY_LABELS.get(dom_mod), lang)

    fact1_titles = {
        "ru": f"Ведущая стихия: {el_name} ({el_pct}%)",
        "en": f"Dominant Element: {el_name} ({el_pct}%)",
        "es": f"Elemento dominante: {el_name} ({el_pct}%)",
        "pt": f"Elemento dominante: {el_name} ({el_pct}%)",
        "fr": f"Élément dominant : {el_name} ({el_pct}%)",
        "it": f"Elemento dominante: {el_name} ({el_pct}%)",
        "de": f"Dominantes Element: {el_name} ({el_pct}%)",
        "ar": f"العنصر المهيمن: {el_name} ({el_pct}%)",
        "tr": f"Baskın Element: {el_name} ({el_pct}%)",
    }
    topic_el_details = TOPIC_ELEMENT_DETAILS_I18N.get(topic)
    el_detail = _pick_lang(
        (topic_el_details.get(dom_el) if topic_el_details else None) or ELEMENT_DETAILS_I18N.get(dom_el),
        lang,
    ).rstrip(".")
    fact1_details = {
        "ru": f"{el_detail} ({mod_name.lower()}).",
        "en": f"{el_detail} ({mod_name}).",
        "es": f"{el_detail} ({mod_name}).",
        "pt": f"{el_detail} ({mod_name}).",
        "fr": f"{el_detail} ({mod_name}).",
        "it": f"{el_detail} ({mod_name}).",
        "de": f"{el_detail} ({mod_name}).",
        "ar": f"{el_detail} ({mod_name}).",
        "tr": f"{el_detail} ({mod_name}).",
    }
    facts.append({
        "id": "element_modality",
        "kind": "element",
        "title": fact1_titles.get(lang, fact1_titles["en"]),
        "detail": fact1_details.get(lang, fact1_details["en"]),
        "key": f"{dom_el}_{dom_mod}",
    })

    # Fact 2: Key planet for topic (specific to the actual sign it occupies!)
    key_pl_name = TOPIC_KEY_PLANET.get(topic, "Sun")
    key_pl = sig["planet_map"].get(key_pl_name)
    if key_pl:
        pl_label = _pick_lang(PLANET_LABELS.get(key_pl_name), lang)
        sg_code = str(key_pl.get("sign") or "Ari")
        sg_label = _pick_lang(SIGN_LABELS.get(sg_code), lang)
        topic_traits = TOPIC_SIGN_TRAITS_I18N.get(topic)
        sg_trait = _pick_lang(
            (topic_traits.get(sg_code) if topic_traits else None) or SIGN_TRAITS_I18N.get(sg_code),
            lang,
        )
        h_num = int(key_pl.get("house") or 1)
        if sig["has_birth_time"]:
            f2_title = {
                "ru": f"{pl_label} в знаке {sg_label} ({h_num}-й дом)",
                "en": f"{pl_label} in {sg_label} (House {h_num})",
                "es": f"{pl_label} en {sg_label} (Casa {h_num})",
                "pt": f"{pl_label} em {sg_label} (Casa {h_num})",
                "fr": f"{pl_label} en {sg_label} (Maison {h_num})",
                "it": f"{pl_label} in {sg_label} (Casa {h_num})",
                "de": f"{pl_label} in {sg_label} (Haus {h_num})",
                "ar": f"{pl_label} في برج {sg_label} (البيت {h_num})",
                "tr": f"{sg_label} burcunda {pl_label} ({h_num}. Ev)",
            }
        else:
            f2_title = {
                "ru": f"{pl_label} в знаке {sg_label}",
                "en": f"{pl_label} in {sg_label}",
                "es": f"{pl_label} en {sg_label}",
                "pt": f"{pl_label} em {sg_label}",
                "fr": f"{pl_label} en {sg_label}",
                "it": f"{pl_label} in {sg_label}",
                "de": f"{pl_label} in {sg_label}",
                "ar": f"{pl_label} في برج {sg_label}",
                "tr": f"{sg_label} burcunda {pl_label}",
            }
        f2_detail = {
            "ru": f"В этом положении {pl_label} — это {sg_trait}.",
            "en": f"Here {pl_label} expresses through {sg_trait}.",
            "es": f"Aquí {pl_label} aporta {sg_trait}.",
            "pt": f"Aqui {pl_label} traz {sg_trait}.",
            "fr": f"Ici {pl_label} s’exprime par {sg_trait}.",
            "it": f"Qui {pl_label} porta {sg_trait}.",
            "de": f"Hier wirkt {pl_label} über {sg_trait}.",
            "ar": f"هنا يتجلى {pl_label} عبر {sg_trait}.",
            "tr": f"Burada {pl_label} {sg_trait} ile öne çıkar.",
        }
        facts.append({
            "id": "key_planet",
            "kind": "planet",
            "title": f2_title.get(lang, f2_title["en"]),
            "detail": f2_detail.get(lang, f2_detail["en"]),
            "key": f"{key_pl_name}:{sg_code}",
        })

    # Fact 3: Strongest core aspect (dynamic by aspect nature + planets)
    if sig["all_aspects"]:
        top_asp = sig["all_aspects"][0]
        p1_l = _pick_lang(PLANET_LABELS.get(top_asp["p1"]), lang)
        p2_l = _pick_lang(PLANET_LABELS.get(top_asp["p2"]), lang)
        asp_l = _pick_lang(ASPECT_LABELS.get(top_asp["aspect"]), lang)
        orb_s = f"{top_asp['orb']:.1f}°"
        f3_title = {
            "ru": f"Точный аспект: {asp_l} {p1_l} — {p2_l} ({orb_s})",
            "en": f"Exact Aspect: {p1_l} {asp_l} {p2_l} ({orb_s})",
            "es": f"Aspecto clave: {p1_l} {asp_l} {p2_l} ({orb_s})",
            "pt": f"Aspecto exato: {p1_l} {asp_l} {p2_l} ({orb_s})",
            "fr": f"Aspect fort : {p1_l} {asp_l} {p2_l} ({orb_s})",
            "it": f"Aspetto chiave: {p1_l} {asp_l} {p2_l} ({orb_s})",
            "de": f"Präziser Aspekt: {p1_l} {asp_l} {p2_l} ({orb_s})",
            "ar": f"زاوية دقيقة: {p1_l} {asp_l} {p2_l} ({orb_s})",
            "tr": f"Keskin Açı: {p1_l} {asp_l} {p2_l} ({orb_s})",
        }
        asp_type = top_asp["aspect"]
        if asp_type == "Conjunction":
            f3_detail = {
                "ru": f"Соединение ({p1_l} — {p2_l}) работает как прямой усилитель талантов и фокус внимания.",
                "en": f"Merging {p1_l} and {p2_l} creates a concentrated focal engine driving how you act.",
                "es": f"La fusión ({p1_l} — {p2_l}) concentra energía directa en tu forma de actuar.",
                "pt": f"A fusão ({p1_l} — {p2_l}) cria um foco direto e potente no seu estilo.",
                "fr": f"La fusion ({p1_l} — {p2_l}) forme un moteur concentré qui oriente vos choix.",
                "it": f"La fusione ({p1_l} — {p2_l}) crea un motore concentrato delle tue scelte.",
                "de": f"Die Konjunktion ({p1_l} — {p2_l}) bündelt deine Stärken zu einem klaren Fokus.",
                "ar": f"اقتران ({p1_l} — {p2_l}) يصنع محرك تركيز قوي يوجّه قراراتك.",
                "tr": f"Kavuşum ({p1_l} — {p2_l}) odağını ve yeteneklerini tek merkezde toplar.",
            }
        elif asp_type in ("Square", "Opposition"):
            f3_detail = {
                "ru": f"Динамическое напряжение ({p1_l} — {p2_l}) даёт высокий тонус амбиций в сложных задачах.",
                "en": f"Dynamic tension ({p1_l} — {p2_l}) fuels drive and breakthrough energy when given complex challenges.",
                "es": f"La tensión dinámica ({p1_l} — {p2_l}) genera empuje si la canalizas hacia retos claros.",
                "pt": f"A tensão dinâmica ({p1_l} — {p2_l}) gera impulso de superação em desafios reais.",
                "fr": f"La tension dynamique ({p1_l} — {p2_l}) devient un levier puissant face aux vrais défis.",
                "it": f"La tensione dinamica ({p1_l} — {p2_l}) alimenta spinta e crescita nelle sfide vere.",
                "de": f"Die Spannung ({p1_l} — {p2_l}) liefert starken Antrieb für anspruchsvolle Aufgaben.",
                "ar": f"التوتر الديناميكي ({p1_l} — {p2_l}) يمنحك طاقة تحدٍ وإنجاز عند استثمارها بوعي.",
                "tr": f"Dinamik gerilim ({p1_l} — {p2_l}), zorlu hedeflerde yüksek atılım gücü üretir.",
            }
        else:
            f3_detail = {
                "ru": f"Гармоничный поток ({p1_l} — {p2_l}) даёт естественную лёгкость там, где другим приходится пробиваться силой.",
                "en": f"Smooth synergy ({p1_l} — {p2_l}) unlocks effortless momentum where others force results.",
                "es": f"La sintonía fluida ({p1_l} — {p2_l}) aporta facilidad natural en tus decisiones.",
                "pt": f"A sintonia fluida ({p1_l} — {p2_l}) traz leveza natural nos resultados.",
                "fr": f"L’harmonie fluide ({p1_l} — {p2_l}) crée un élan naturel sans friction inutile.",
                "it": f"L’armonia fluida ({p1_l} — {p2_l}) regala scorrevolezza naturale alle tue scelte.",
                "de": f"Das harmonische Zusammenspiel ({p1_l} — {p2_l}) sorgt für mühelosen Fluss.",
                "ar": f"التناغم السلس ({p1_l} — {p2_l}) يمنحك انسيابية طبيعية في الأداء والاختيار.",
                "tr": f"Uyumlu akış ({p1_l} — {p2_l}), zorlanmadan doğal başarı alanı açar.",
            }
        facts.append({
            "id": "top_aspect",
            "kind": "aspect",
            "title": f3_title.get(lang, f3_title["en"]),
            "detail": f3_detail.get(lang, f3_detail["en"]),
            "key": f"{top_asp['p1']}_{top_asp['aspect']}_{top_asp['p2']}",
        })

    # Fact 4: Houses/MC (concrete sign traits for MC & ASC!) OR Cosmogram mode precision note
    if sig["has_birth_time"]:
        asc_code = sig["asc_sign"]
        mc_code = sig["mc_sign"]
        asc_l = _pick_lang(SIGN_LABELS.get(asc_code), lang)
        mc_l = _pick_lang(SIGN_LABELS.get(mc_code), lang)
        topic_mc_traits = TOPIC_SIGN_TRAITS_I18N.get(topic)
        mc_trait = _pick_lang(
            (topic_mc_traits.get(mc_code) if topic_mc_traits else None) or SIGN_TRAITS_I18N.get(mc_code),
            lang,
        )
        peak_h = max(sig["house_scores"].items(), key=lambda kv: kv[1])[0]
        f4_title = {
            "ru": f"Ось карты: ASC {asc_l} · MC {mc_l} · Акцент {peak_h}-го дома",
            "en": f"Chart Angles: ASC {asc_l} · MC {mc_l} · Peak House {peak_h}",
            "es": f"Ejes: ASC {asc_l} · MC {mc_l} · Foco Casa {peak_h}",
            "pt": f"Ângulos: ASC {asc_l} · MC {mc_l} · Foco Casa {peak_h}",
            "fr": f"Axes : ASC {asc_l} · MC {mc_l} · Maison clé {peak_h}",
            "it": f"Assi: ASC {asc_l} · MC {mc_l} · Focus Casa {peak_h}",
            "de": f"Achsen: ASC {asc_l} · MC {mc_l} · Schwerpunkt Haus {peak_h}",
            "ar": f"محاور الخريطة: الطالع {asc_l} · MC {mc_l} · تركيز البيت {peak_h}",
            "tr": f"Harita Aksları: ASC {asc_l} · MC {mc_l} · Odak {peak_h}. Ev",
        }
        if topic == "sport":
            mars_sign = str((sig["planet_map"].get("Mars") or {}).get("sign") or "")
            if mc_code == mars_sign and mc_code in _SPORT_MC_GOAL_STYLE_I18N:
                mc_trait = _pick_lang(_SPORT_MC_GOAL_STYLE_I18N.get(mc_code), lang)
            f4_detail = {
                "ru": f"Вектор нагрузок (MC в знаке {mc_l}) — {mc_trait}; сетка домов ({sig['house_system_used']}) подчёркивает роль {peak_h}-го дома.",
                "en": f"Training style (MC in {mc_l}) favours {mc_trait}, anchored by House {peak_h} emphasis ({sig['house_system_used']}).",
                "es": f"El estilo de entrenamiento (MC en {mc_l}) favorece {mc_trait}, reforzado por la Casa {peak_h} ({sig['house_system_used']}).",
                "pt": f"O estilo físico (MC em {mc_l}) favorece {mc_trait}, com ênfase na Casa {peak_h} ({sig['house_system_used']}).",
                "fr": f"Le style d’entraînement (MC en {mc_l}) privilégie {mc_trait}, soutenu par la Maison {peak_h} ({sig['house_system_used']}).",
                "it": f"Lo stile di allenamento (MC in {mc_l}) privilegia {mc_trait}, con focus sulla Casa {peak_h} ({sig['house_system_used']}).",
                "de": f"Der Trainingsstil (MC in {mc_l}) begünstigt {mc_trait}, gestützt durch Haus {peak_h} ({sig['house_system_used']}).",
                "ar": f"يميل أسلوب التمرين (MC في {mc_l}) إلى {mc_trait}، مع تركيز البيت {peak_h} ({sig['house_system_used']}).",
                "tr": f"Antrenman stili ({mc_l} burcunda MC) {mc_trait} ile öne çıkar; {peak_h}. Ev vurgusu etkilidir ({sig['house_system_used']}).",
            }
        elif topic == "pets":
            f4_detail = {
                "ru": f"Бытовой ритм (MC в знаке {mc_l}) — {mc_trait}; сетка домов ({sig['house_system_used']}) подчёркивает роль {peak_h}-го дома.",
                "en": f"Home rhythm (MC in {mc_l}) brings {mc_trait}, anchored by House {peak_h} emphasis ({sig['house_system_used']}).",
                "es": f"El ritmo en casa (MC en {mc_l}) aporta {mc_trait}, reforzado por la Casa {peak_h} ({sig['house_system_used']}).",
                "pt": f"O ritmo doméstico (MC em {mc_l}) traz {mc_trait}, com ênfase na Casa {peak_h} ({sig['house_system_used']}).",
                "fr": f"Le rythme du foyer (MC en {mc_l}) reflète {mc_trait}, soutenu par la Maison {peak_h} ({sig['house_system_used']}).",
                "it": f"Il ritmo di casa (MC in {mc_l}) porta {mc_trait}, con focus sulla Casa {peak_h} ({sig['house_system_used']}).",
                "de": f"Der Wohnrhythmus (MC in {mc_l}) spiegelt {mc_trait}, gestützt durch Haus {peak_h} ({sig['house_system_used']}).",
                "ar": f"يعكس إيقاع البيت (MC في {mc_l}) {mc_trait}، مع تركيز البيت {peak_h} ({sig['house_system_used']}).",
                "tr": f"Ev ritmi ({mc_l} burcunda MC) {mc_trait} ile öne çıkar; {peak_h}. Ev vurgusu etkilidir ({sig['house_system_used']}).",
            }
        else:
            f4_detail = {
                "ru": f"Фокус MC в знаке {mc_l} — {mc_trait}; сетка домов ({sig['house_system_used']}) подчёркивает роль {peak_h}-го дома.",
                "en": f"Midheaven in {mc_l} channels visibility into {mc_trait}, anchored by House {peak_h} emphasis ({sig['house_system_used']}).",
                "es": f"El Medio Cielo en {mc_l} orienta tu camino hacia {mc_trait}, reforzado por la Casa {peak_h} ({sig['house_system_used']}).",
                "pt": f"O Meio do Céu em {mc_l} direciona sua expressão para {mc_trait}, com ênfase na Casa {peak_h} ({sig['house_system_used']}).",
                "fr": f"Le Milieu du Ciel en {mc_l} oriente votre rayonnement vers {mc_trait}, soutenu par la Maison {peak_h} ({sig['house_system_used']}).",
                "it": f"Il Medio Cielo in {mc_l} orienta il percorso verso {mc_trait}, con focus sulla Casa {peak_h} ({sig['house_system_used']}).",
                "de": f"Das MC in {mc_l} lenkt deine Wirkung auf {mc_trait}, gestützt durch Haus {peak_h} ({sig['house_system_used']}).",
                "ar": f"يوجه وسط السماء في {mc_l} مسارك نحو {mc_trait}، مع تركيز البيت {peak_h} ({sig['house_system_used']}).",
                "tr": f"{mc_l} burcundaki MC yönünü {mc_trait} alanına taşır; {peak_h}. Ev vurgusu etkilidir ({sig['house_system_used']}).",
            }
        facts.append({
            "id": "houses_angles",
            "kind": "houses",
            "title": f4_title.get(lang, f4_title["en"]),
            "detail": f4_detail.get(lang, f4_detail["en"]),
            "key": f"ASC:{sig['asc_sign']}_MC:{sig['mc_sign']}_H{peak_h}",
        })
    else:
        f4_title = {
            "ru": "Режим космограммы (без точного времени рождения)",
            "en": "Cosmogram mode (no exact birth time)",
            "es": "Modo cosmograma (sin hora exacta)",
            "pt": "Modo cosmograma (sem hora exata)",
            "fr": "Mode cosmogramme (sans heure exacte)",
            "it": "Modalità cosmogramma (senza ora esatta)",
            "de": "Kosmogramm-Modus (ohne genaue Geburtszeit)",
            "ar": "وضع الكوزموغرام (بدون وقت ولادة دقيق)",
            "tr": "Kozmogram modu (kesin doğum saati olmadan)",
        }
        f4_detail = {
            "ru": "Расчёт построен по 10 планетам, стихиям и аспектам; дома и Асцендент не учитываются до уточнения времени.",
            "en": "Scored via 10 planets, elements, signs, and aspects; houses and Ascendant are excluded without birth time.",
            "es": "Calculado con 10 planetas, signos y aspectos; casas y Ascendente quedan excluidos sin hora.",
            "pt": "Calculado com 10 planetas, signos e aspectos; casas e Ascendente ficam excluídos sem hora.",
            "fr": "Calculé sur les 10 planètes, signes et aspects ; maisons et Ascendant exclus sans heure exacte.",
            "it": "Calcolato su 10 pianeti, segni e aspetti; case e Ascendente esclusi senza orario esatto.",
            "de": "Bewertet nach 10 Planeten, Zeichen und Aspekten; Häuser bleiben ohne Geburtszeit außen vor.",
            "ar": "تم التقييم بناءً على 10 كواكب وأبراج وزوايا دون البيوت لعدم توفر وقت الولادة.",
            "tr": "10 gezegen, burç ve açılarla hesaplandı; doğum saati olmadan evler ve Yükselen hariç tutuldu.",
        }
        facts.append({
            "id": "cosmogram_notice",
            "kind": "precision",
            "title": f4_title.get(lang, f4_title["en"]),
            "detail": f4_detail.get(lang, f4_detail["en"]),
            "key": "cosmogram",
        })

    burnout = _build_burnout_fact(sig, anti_matches, topic, lang)
    if burnout:
        facts.append(burnout)
    return facts


def _pick_ladder(item: Dict[str, Any], lang: str) -> Optional[Dict[str, str]]:
    ladder = item.get("career_ladder_i18n")
    if not isinstance(ladder, dict):
        return None
    s1 = _pick_lang(ladder.get("step_1_hands"), lang)
    s2 = _pick_lang(ladder.get("step_2_master"), lang)
    s3 = _pick_lang(ladder.get("step_3_scale"), lang)
    if not (s1 or s2 or s3):
        return None
    return {"step_1_hands": s1, "step_2_master": s2, "step_3_scale": s3}


def _format_top_match_entry(
    idx: int,
    raw: float,
    tags: List[str],
    item: Dict[str, Any],
    clean_lang: str,
    *,
    leader_pct: int,
    median_raw: float,
    raw_span: float,
    prev_pct: int,
) -> Tuple[Dict[str, Any], int]:
    if idx == 0:
        pct = leader_pct
    else:
        rel = max(0.0, min(1.0, (raw - median_raw) / raw_span))
        est = int(round(75 + (rel ** 0.75) * (leader_pct - 77)))
        pct = min(prev_pct - 2, max(75, est))
    entry: Dict[str, Any] = {
        "rank": idx + 1,
        "id": item["id"],
        "subgroup": item.get("subgroup"),
        "subtype": item.get("subtype"),
        "vocation_cluster": item.get("vocation_cluster"),
        "icon_key": item.get("icon_key") or "sparkles",
        "name": _pick_lang(item.get("name_i18n"), clean_lang),
        "short_hook": _pick_lang(item.get("short_hook_i18n"), clean_lang),
        "why_fits": _pick_lang(item.get("why_fits_i18n"), clean_lang),
        "match_percent": pct,
        "market_query_tags": item.get("market_query_tags") or [],
        "matched_factors": tags,
    }
    ladder = _pick_ladder(item, clean_lang)
    if ladder:
        entry["career_ladder"] = ladder
    return entry, pct


def calculate_match_score(
    *,
    topic: str,
    birth_date: str,
    birth_time: Optional[str] = None,
    has_birth_time: Optional[bool] = None,
    lat: float = 55.7558,
    lon: float = 37.6173,
    tz: Optional[str] = "UTC",
    tz_offset: Optional[float] = None,
    house_system: Optional[str] = "P",
    node_type: Optional[str] = "true",
    subtype: Optional[str] = None,
    lang: str = "ru",
    exclude_slug: Optional[str] = None,
    use_lift: bool = True,
    lift_override: Optional[Dict[str, Any]] = None,
    include_lift_features: bool = False,
) -> Dict[str, Any]:
    t0 = time.perf_counter()

    clean_topic = (topic or "career").strip().lower()
    if clean_topic not in SUPPORTED_TOPICS:
        raise ValueError(f"Unsupported topic '{topic}'. Expected one of: {SUPPORTED_TOPICS}")

    clean_lang = (lang or "ru").strip().lower()
    if clean_lang not in SUPPORTED_LANGS:
        clean_lang = "en"

    is_full = bool(has_birth_time) if has_birth_time is not None else bool(birth_time and str(birth_time).strip())
    sig = _compute_chart_signature(
        birth_date=birth_date,
        birth_time=birth_time,
        has_birth_time=is_full,
        lat=lat,
        lon=lon,
        tz=tz,
        tz_offset=tz_offset,
        house_system=house_system,
        node_type=node_type,
    )

    if clean_topic == "partner":
        return calculate_partner_match(
            sig=sig,
            lang=clean_lang,
            birth_date=birth_date,
            birth_time=birth_time,
            has_birth_time=is_full,
            lat=lat,
            lon=lon,
            tz=tz,
            tz_offset=tz_offset,
            house_system=house_system,
        )

    items = _CATALOGS.get(clean_topic) or []
    clean_subtype = (subtype or "").strip().lower() or None
    if clean_topic == "pets" and clean_subtype == "dog":
        items = [it for it in items if str(it.get("subtype") or "") == "dog"]

    scored: List[Tuple[float, float, List[str], Dict[str, Any]]] = []
    use_vocation_v2 = clean_topic in ("career", "education")
    for item in items:
        if use_vocation_v2:
            raw, anti_sig, tags = _score_vocation_item(item, sig)
        elif clean_topic == "sport":
            raw, anti_sig, tags = _score_sport_item(item, sig)
        else:
            raw, anti_sig, tags = _score_catalog_item(item, sig)
        scored.append((raw, anti_sig, tags, item))

    if use_vocation_v2 and scored and use_lift:
        src = lift_override if lift_override is not None else _VOCATION_LIFT
        cl_norm = _compute_cluster_lift_norm(sig, lift_src=src)
        al = float(src.get("blend_alpha", 0.25))
        if cl_norm and al > 0.0:
            raw_vals = [r[0] for r in scored]
            bmn, bmx = min(raw_vals), max(raw_vals)
            bspan = max(bmx - bmn, 1e-6)
            blended: List[Tuple[float, float, List[str], Dict[str, Any]]] = []
            for raw, anti_sig, tags, item in scored:
                bn = (raw - bmn) / bspan
                vcl = str(item.get("lift_cluster") or item.get("vocation_cluster") or "")
                cn = cl_norm.get(vcl, cl_norm.get(str(item.get("vocation_cluster") or ""), 0.5))
                comb = (1.0 - al) * bn + al * cn
                # Map smoothly back into [0.35 .. 0.85] for clean UI match_percent spread
                final_raw = round(0.35 + 0.50 * comb, 5)
                # Preserve pure raw + conflict/deficit anti_sig so high-mean clusters are never pushed into Anti-3
                blended.append((final_raw, anti_sig, tags, item))
            scored = blended

    scored.sort(key=lambda row: (-row[0], row[3].get("id", "")))

    # Diverse top 5 selection:
    # - career/education: distinct (subgroup, vocation_cluster) in Top-4, fallback max 2 per cluster/subgroup in Top-5
    # - sport/pets: max 1 per subgroup first, fallback up to 2..5
    top_selected: List[Tuple[float, float, List[str], Dict[str, Any]]] = []
    subgroup_counts: Dict[str, int] = {}
    cluster_counts: Dict[str, int] = {}
    selected_ids = set()

    if use_vocation_v2:
        # Step A: Top-4 must come from distinct subgroups AND distinct vocation_clusters
        for row in scored:
            if len(top_selected) >= 4:
                break
            item_id = row[3].get("id")
            sg = str(row[3].get("subgroup") or "default")
            vcl = str(row[3].get("vocation_cluster") or sg)
            if subgroup_counts.get(sg, 0) < 1 and cluster_counts.get(vcl, 0) < 1:
                top_selected.append(row)
                selected_ids.add(item_id)
                subgroup_counts[sg] = 1
                cluster_counts[vcl] = 1
        # Step B: Fill remaining slots up to Top-5
        for max_cl, max_per_sg in ((1, 2), (2, 2), (3, 3), (5, 5)):
            if len(top_selected) >= 5:
                break
            for row in scored:
                if len(top_selected) >= 5:
                    break
                item_id = row[3].get("id")
                if item_id in selected_ids:
                    continue
                sg = str(row[3].get("subgroup") or "default")
                vcl = str(row[3].get("vocation_cluster") or sg)
                if cluster_counts.get(vcl, 0) < max_cl and subgroup_counts.get(sg, 0) < max_per_sg:
                    top_selected.append(row)
                    selected_ids.add(item_id)
                    cluster_counts[vcl] = cluster_counts.get(vcl, 0) + 1
                    subgroup_counts[sg] = subgroup_counts.get(sg, 0) + 1
    else:
        for max_per_sg in (1, 2, 5):
            if len(top_selected) >= 5:
                break
            for row in scored:
                if len(top_selected) >= 5:
                    break
                item_id = row[3].get("id")
                if item_id in selected_ids:
                    continue
                sg = str(row[3].get("subgroup") or "default")
                if subgroup_counts.get(sg, 0) < max_per_sg:
                    top_selected.append(row)
                    selected_ids.add(item_id)
                    subgroup_counts[sg] = subgroup_counts.get(sg, 0) + 1

    # Normalize Top-5 percentages smoothly into 75%..95% without artificial large #1 cliff
    top_raw_max = top_selected[0][0] if top_selected else 0.7
    median_raw = scored[len(scored) // 2][0] if scored else 0.4
    raw_span = max(0.10, top_raw_max - median_raw)
    leader_pct = max(89, min(95, int(round(90 + min(5.0, (top_raw_max - 0.50) * 16.0)))))

    top_matches: List[Dict[str, Any]] = []
    prev_pct = leader_pct + 2
    for idx, (raw, _, tags, item) in enumerate(top_selected):
        entry, prev_pct = _format_top_match_entry(
            idx, raw, tags, item, clean_lang,
            leader_pct=leader_pct, median_raw=median_raw, raw_span=raw_span, prev_pct=prev_pct,
        )
        top_matches.append(entry)

    # Anti-matches: 3 lowest absolute fits / highest element & aspect friction NOT in top_matches
    anti_candidates = [row for row in scored if row[3].get("id") not in selected_ids]
    anti_candidates.sort(key=lambda row: (-row[1], row[3].get("id", "")))

    anti_selected: List[Tuple[float, float, List[str], Dict[str, Any]]] = []
    anti_sg_counts: Dict[str, int] = {}
    anti_ids = set()
    for max_per_sg in (1, 2, 3):
        if len(anti_selected) >= 3:
            break
        for row in anti_candidates:
            if len(anti_selected) >= 3:
                break
            iid = row[3].get("id")
            if iid in anti_ids:
                continue
            sg = str(row[3].get("subgroup") or "default")
            if anti_sg_counts.get(sg, 0) < max_per_sg:
                anti_selected.append(row)
                anti_ids.add(iid)
                anti_sg_counts[sg] = anti_sg_counts.get(sg, 0) + 1

    # Normalize Anti-3 into 14%..38% ascending (lowest fit #1 -> ~15-22%)
    anti_matches: List[Dict[str, Any]] = []
    prev_anti_pct = 11
    for idx, (raw, anti_sig, _, item) in enumerate(anti_selected):
        base = int(round(14 + idx * 7 + max(0.0, min(8.0, (1.0 - min(1.0, anti_sig)) * 12.0))))
        pct = max(prev_anti_pct + 2, min(38, base))
        prev_anti_pct = pct
        anti_matches.append({
            "rank": idx + 1,
            "id": item["id"],
            "subgroup": item.get("subgroup"),
            "subtype": item.get("subtype"),
            "icon_key": item.get("icon_key") or "alert-triangle",
            "name": _pick_lang(item.get("name_i18n"), clean_lang),
            "short_hook": _pick_lang(item.get("short_hook_i18n"), clean_lang),
            "why_not": _pick_lang(item.get("why_not_i18n"), clean_lang),
            "match_percent": pct,
            "market_query_tags": item.get("market_query_tags") or [],
        })

    # Plan B (career): Top-3 applied trades_service items scored on the SAME global scale,
    # strictly excluding Top-5, Anti-3, and anything with global_pct < 55%, max 1 per hands_bucket.
    applied_trades_top: Optional[List[Dict[str, Any]]] = None
    if clean_topic == "career":
        _HANDS_BUCKET_BY_ID = {
            "welding_metalwork_cnc": "metal_tech",
            "electrical_automation_kip": "metal_tech",
            "auto_mechanics_detailing": "metal_tech",
            "driving_transport_machinery": "metal_tech",
            "tailoring_atelier_textile": "craft_fashion",
            "construction_woodwork_renovation": "craft_fashion",
            "culinary_baking_pastry": "food_hospitality",
            "floristry_gardening_grooming": "nature_care",
            "nursing_massage_rehab": "body_health",
            "beauty_barber_stylist": "body_health",
        }
        low_raw = scored[-1][0] if scored else 0.35
        low_span = max(0.08, median_raw - low_raw)
        top5_floor_pct = int(top_matches[-1]["match_percent"]) if top_matches else 75

        def _global_pct(raw_val: float) -> int:
            if raw_val >= median_raw:
                rel = max(0.0, min(1.0, (raw_val - median_raw) / raw_span))
                est = int(round(75 + (rel ** 0.75) * (leader_pct - 77)))
                return min(top5_floor_pct - 1, max(75, est))
            drop = min(1.0, max(0.0, (median_raw - raw_val) / low_span))
            return max(20, min(74, int(round(74 - drop * 54))))

        trades_picked: List[Dict[str, Any]] = []
        used_buckets = set()
        for raw, _, tags, item in scored:
            if len(trades_picked) >= 3:
                break
            if str(item.get("subgroup") or "") != "trades_service":
                continue
            iid = str(item.get("id") or "")
            if iid in selected_ids or iid in anti_ids:
                continue
            g_pct = _global_pct(raw)
            if g_pct < 55:
                continue
            bucket = str(item.get("hands_bucket") or _HANDS_BUCKET_BY_ID.get(iid) or "metal_tech")
            if bucket in used_buckets:
                continue
            used_buckets.add(bucket)
            entry = {
                "rank": len(trades_picked) + 1,
                "id": iid,
                "subgroup": item.get("subgroup"),
                "hands_bucket": bucket,
                "vocation_cluster": item.get("vocation_cluster"),
                "icon_key": item.get("icon_key") or "wrench",
                "name": _pick_lang(item.get("name_i18n"), clean_lang),
                "short_hook": _pick_lang(item.get("short_hook_i18n"), clean_lang),
                "why_fits": _pick_lang(item.get("why_fits_i18n"), clean_lang),
                "match_percent": g_pct,
                "market_query_tags": item.get("market_query_tags") or [],
                "matched_factors": tags,
            }
            ladder = _pick_ladder(item, clean_lang)
            if ladder:
                entry["career_ladder"] = ladder
            trades_picked.append(entry)
        applied_trades_top = trades_picked

    arch_key = (sig["dominant_element"], sig["dominant_modality"])
    arch_data = ARCHETYPES.get(arch_key) or ARCHETYPES[("fire", "cardinal")]
    astro_facts = _build_astro_facts(sig, clean_topic, clean_lang, anti_matches=anti_matches)
    growth_lessons = (
        extract_career_blockers(
            sig, clean_lang, PLANET_LABELS, SIGN_LABELS, ASPECT_LABELS, ELEMENT_LABELS
        )
        if clean_topic in ("career", "education")
        else []
    )
    star_matches = find_star_matches(
        sig,
        topic=clean_topic,
        top_matches=top_matches,
        lang=clean_lang,
        pick_lang_fn=_pick_lang,
        sign_labels=SIGN_LABELS,
        planet_labels=PLANET_LABELS,
        aspect_labels=ASPECT_LABELS,
        element_labels=ELEMENT_LABELS,
        dignity_labels=DIGNITY_LABEL_I18N,
        exclude_slug=exclude_slug,
        limit=3,
    )

    calc_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    res = {
        "algo_version": MATCH_ALGO_VERSION,
        "topic": clean_topic,
        "subtype": clean_subtype or "all",
        "lang": clean_lang,
        "total_items": len(items),
        "precision_level": sig["precision_level"],
        "house_system_used": sig["house_system_used"],
        "is_system_auto_switched": sig["is_system_auto_switched"],
        "resolved_utc_offset": sig["resolved_utc_offset"],
        "utc_source": sig["utc_source"],
        "tz_warning": sig["tz_warning"],
        "dominant_element": sig["dominant_element"],
        "dominant_modality": sig["dominant_modality"],
        "profile_archetype": _pick_lang(arch_data["title"], clean_lang),
        "profile_archetype_subtitle": _pick_lang(arch_data["sub"], clean_lang),
        "top_matches": top_matches,
        "anti_matches": anti_matches,
        "astro_facts": astro_facts,
        "growth_lessons": growth_lessons,
        "star_matches": star_matches,
        "calc_ms": calc_ms,
    }
    if applied_trades_top is not None:
        res["applied_trades_top"] = applied_trades_top
    if include_lift_features:
        res["lift_features"] = sorted(_extract_chart_lift_features(sig))
    return res
