from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_DATA_PATH = Path(
    os.getenv(
        "CELEBRITY_MATCH_INDEX_PATH",
        str(Path(__file__).resolve().parent.parent / "data" / "celebrity_match_index.json"),
    )
)

_CELEB_INDEX: List[Dict[str, Any]] = []
_INDEX_MTIME: float = 0.0

_CORE_PLANETS = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")
_PERSONAL_PLANETS = ("Sun", "Moon", "Mercury", "Venus", "Mars")
_COMMON_LINKS = {"10-5", "10-11", "10-12", "6-10"}
_SPECIFIC_LINKS = (
    "10-3", "10-9", "10-8", "10-7", "2-6", "2-8", "4-10", "6-3", "6-12", "1-5", "1-10",
    "6-10", "10-5", "10-11", "10-12",
)

# Maps career/education item subgroups & IDs to celebrity vocation_cluster(s)
_CAREER_ID_TO_CLUSTERS: Dict[str, Tuple[str, ...]] = {
    "fine_arts_illustration_craft": ("arts_visual", "fashion_design"),
    "art_direction_fashion": ("fashion_design", "arts_visual"),
    "graphic_brand_design": ("fashion_design", "arts_visual"),
    "craft_jewelry_atelier": ("high_craft_luxury", "fashion_design", "arts_visual"),
    "performing_arts_music_cinema": ("dance_stage", "music_cinema", "arts_visual"),
    "content_video_production": ("music_cinema", "arts_visual", "writing_media"),
    "game_design_3d": ("arts_visual", "tech_ai"),
    "architecture_urbanism": ("architecture", "hardware_engineering"),
    "interior_landscape_design": ("architecture", "fashion_design", "high_craft_luxury"),
    "ux_ui_design": ("fashion_design", "tech_ai", "arts_visual"),
    "ecommerce_ux_research": ("tech_ai", "psychology"),
    "software_architecture": ("tech_ai", "hardware_engineering", "chess_strategy"),
    "data_science_ml": ("tech_ai", "science_med", "chess_strategy"),
    "ai_prompt_automation": ("tech_ai",),
    "cybersecurity": ("tech_ai", "law_investigation", "chess_strategy"),
    "devops_sre_cloud": ("tech_ai", "hardware_engineering"),
    "frontend_creative_dev": ("tech_ai", "fashion_design"),
    "qa_automation_testing": ("tech_ai", "chess_strategy"),
    "industrial_engineering": ("hardware_engineering", "space_aviation", "tech_ai", "architecture"),
    "scientific_research": ("science_med", "nature_zoology", "space_aviation", "tech_ai"),
    "business_analytics_bi": ("chess_strategy", "business_finance", "tech_ai"),
    "entrepreneurship_startup": ("business_finance", "tech_ai"),
    "product_management": ("tech_ai", "business_finance"),
    "venture_angel_ma": ("business_finance", "tech_ai"),
    "investment_analysis": ("business_finance", "chess_strategy"),
    "corporate_finance_cfo": ("business_finance",),
    "venture_fintech_trading": ("business_finance", "chess_strategy", "tech_ai"),
    "consulting_strategy": ("chess_strategy", "business_finance", "politics_law", "military_strategy"),
    "crisis_management": ("military_strategy", "business_finance", "politics_law"),
    "b2b_sales_negotiation": ("business_finance",),
    "operations_logistics": ("business_finance", "military_strategy", "hardware_engineering"),
    "ecommerce_marketplace_ops": ("business_finance",),
    "ecommerce_retail_brand": ("business_finance", "fashion_design", "high_craft_luxury"),
    "scrum_agile_delivery": ("tech_ai", "business_finance"),
    "tax_accounting_cpa": ("business_finance",),
    "real_estate_brokerage": ("business_finance", "architecture"),
    "civil_construction_dev": ("architecture", "hardware_engineering", "business_finance"),
    "logistics_aviation_auto": ("space_aviation", "extreme_adventure", "hardware_engineering"),
    "agritech_eco_craft": ("nature_zoology", "science_med"),
    "copywriting_editorial": ("writing_media",),
    "journalism_investigation": ("law_investigation", "writing_media"),
    "marketing_brand_pr": ("writing_media", "fashion_design", "high_craft_luxury"),
    "teaching_mentoring": ("education_popularization", "writing_media", "psychology"),
    "public_policy_governance": ("politics_law", "military_strategy"),
    "diplomacy_international": ("politics_law", "military_strategy"),
    "legal_compliance": ("law_investigation", "politics_law"),
    "sports_fitness_coaching": ("sports", "extreme_adventure", "dance_stage"),
    "psychotherapy_coaching": ("psychology", "spiritual_clergy"),
    "medicine_surgery_health": ("medicine_surgery", "science_med", "psychology"),
    "social_impact_humanitarian": ("spiritual_clergy", "medicine_surgery", "psychology"),
    "hr_talent_lead": ("psychology", "business_finance"),
    "career_growth_hrd": ("psychology", "education_popularization", "writing_media"),
    "hospitality_events": ("gastronomy", "high_craft_luxury"),
}

_EDU_ID_TO_CLUSTERS: Dict[str, Tuple[str, ...]] = {
    "edu_fine_arts_illustration": ("arts_visual", "high_craft_luxury"),
    "edu_industrial_fashion_design": ("fashion_design", "high_craft_luxury"),
    "edu_carpentry_cabinetry": ("high_craft_luxury", "architecture", "hardware_engineering"),
    "edu_architecture_design": ("architecture",),
    "edu_interior_architecture": ("architecture", "fashion_design", "high_craft_luxury"),
    "edu_civil_construction_eng": ("architecture", "hardware_engineering"),
    "edu_astro_urban_gis": ("architecture", "space_aviation", "tech_ai"),
    "edu_cinema_film_directing": ("music_cinema", "arts_visual"),
    "edu_music_conservatory": ("music_cinema", "dance_stage"),
    "edu_music_sound_theater": ("music_cinema", "dance_stage"),
    "edu_graphic_ux_design": ("fashion_design", "arts_visual", "tech_ai"),
    "edu_computer_science": ("tech_ai", "chess_strategy"),
    "edu_ai_data_science": ("tech_ai", "science_med", "chess_strategy"),
    "edu_cybersecurity_info_sec": ("tech_ai", "law_investigation"),
    "edu_devops_networks": ("tech_ai", "hardware_engineering"),
    "edu_aerospace_mechanical": ("space_aviation", "hardware_engineering", "science_med"),
    "edu_aviation_pilot_academy": ("space_aviation", "extreme_adventure"),
    "edu_automotive_motorsport": ("hardware_engineering", "extreme_adventure"),
    "edu_electrical_craft_mechatronics": ("hardware_engineering", "tech_ai"),
    "edu_electrical_robotics": ("hardware_engineering", "tech_ai"),
    "edu_applied_math_physics": ("science_med", "chess_strategy", "education_popularization"),
    "edu_biology_genetics": ("nature_zoology", "science_med"),
    "edu_vet_zoology": ("nature_zoology", "medicine_surgery"),
    "edu_agronomy_ecology": ("nature_zoology",),
    "edu_biotech_pharmacology": ("medicine_surgery", "science_med"),
    "edu_medicine_clinical": ("medicine_surgery", "science_med"),
    "edu_nursing_rehab_physio": ("medicine_surgery", "psychology"),
    "edu_dental_optics_medicine": ("medicine_surgery", "science_med"),
    "edu_nutrition_dietetics": ("medicine_surgery", "sports"),
    "edu_psychology_counseling": ("psychology", "spiritual_clergy"),
    "edu_hr_org_psychology": ("psychology", "business_finance"),
    "edu_management_bba": ("business_finance", "military_strategy"),
    "edu_economics_finance": ("business_finance", "chess_strategy"),
    "edu_accounting_audit": ("business_finance",),
    "edu_finance_investment_cfa": ("business_finance", "chess_strategy"),
    "edu_mba_product_analytics": ("business_finance", "tech_ai"),
    "edu_supply_chain_logistics": ("business_finance", "military_strategy"),
    "edu_law_jurisprudence": ("law_investigation", "politics_law"),
    "edu_international_relations": ("politics_law", "military_strategy"),
    "edu_history_archaeology": ("military_strategy", "politics_law", "writing_media"),
    "edu_journalism_storytelling": ("law_investigation", "writing_media"),
    "edu_marketing_communications": ("writing_media", "fashion_design"),
    "edu_linguistics_languages": ("writing_media", "education_popularization"),
    "edu_linguistics_pedagogy": ("education_popularization", "writing_media", "psychology"),
    "edu_sociology_philosophy": ("spiritual_clergy", "education_popularization", "writing_media"),
    "edu_culinary_hospitality": ("gastronomy",),
    "edu_maritime_navigation": ("extreme_adventure", "space_aviation"),
    "edu_kinesiology_sports_sci": ("sports", "extreme_adventure", "dance_stage"),
}

_CLUSTER_PHRASE_I18N: Dict[str, Dict[str, str]] = {
    "arts_visual": {
        "ru": "редкое чувство формы, образа и авторского визуального почерка",
        "en": "a distinct sense of form, imagery, and original visual signature",
        "es": "un sentido único de la forma, la imagen y el sello visual propio",
        "pt": "um senso raro de forma, imagem e assinatura visual autoral",
        "fr": "un sens rare de la forme, de l’image et de la signature visuelle",
        "it": "un senso raro della forma, dell’immagine e dello stile visivo",
        "de": "ein feines Gespür für Form, Bildsprache und eigene Handschrift",
        "ar": "حس فريد بالشكل والصورة والبصمة البصرية الخاصة",
        "tr": "biçim, imge ve özgün görsel imza konusunda nadir bir yetenek",
    },
    "fashion_design": {
        "ru": "союз художественного вкуса, чутья на тренды и точности в деталях",
        "en": "a blend of aesthetic taste, style instinct, and precision craft",
        "es": "una unión de gusto estético, instinto de estilo y precisión en detalles",
        "pt": "união de bom gosto estético, faro de estilo e precisão nos detalhes",
        "fr": "une alliance de goût esthétique, de sens du style et de précision",
        "it": "un’unione di gusto estetico, fiuto per lo stile e cura del dettaglio",
        "de": "eine Verbindung aus Ästhetik, Stilgefühl und Präzision im Detail",
        "ar": "مزيج من الذوق الفني وحس الأناقة والدقة في التفاصيل",
        "tr": "estetik zevk, stil sezisi ve detay ustalığının birleşimi",
    },
    "architecture": {
        "ru": "способность превращать смелую идею в прочную, красивую структуру",
        "en": "turning bold vision into enduring, well-proportioned structure",
        "es": "transformar una visión audaz en estructura sólida y armónica",
        "pt": "transformar visão ousada em estrutura sólida e bem proporcionada",
        "fr": "transformer une vision audacieuse en structure durable et harmonieuse",
        "it": "trasformare una visione audace in una struttura solida e armoniosa",
        "de": "kühne Ideen in langlebige, stimmige Strukturen zu übersetzen",
        "ar": "تحويل الرؤية الجريئة إلى بناء متين ومتناغم",
        "tr": "cesur vizyonu kalıcı ve dengeli yapılara dönüştürme gücü",
    },
    "dance_stage": {
        "ru": "телесная дисциплина, пластика и сильная сценическая харизма",
        "en": "physical discipline, expressive flow, and magnetic stage presence",
        "es": "disciplina corporal, plasticidad expresiva y magnetismo escénico",
        "pt": "disciplina corporal, plasticidade e magnetismo cênico",
        "fr": "discipline corporelle, fluidité expressive et magnétisme scénique",
        "it": "disciplina fisica, espressività fluida e carisma scenico",
        "de": "Körperdisziplin, Ausdruckskraft und magnetische Bühnenpräsenz",
        "ar": "انضباط جسدي وانسيابية تعبيرية وحضور مسرحي آسر",
        "tr": "bedensel disiplin, akıcı ifade ve güçlü sahne karizması",
    },
    "music_cinema": {
        "ru": "яркий эмоциональный нерв, харизма и умение захватывать аудиторию",
        "en": "vivid emotional range, charisma, and natural audience magnetism",
        "es": "intensidad emocional, carisma y magnetismo natural ante el público",
        "pt": "intensidade emocional, carisma e magnetismo natural com o público",
        "fr": "intensité émotionnelle, charisme et magnétisme naturel auprès du public",
        "it": "intensità emotiva, carisma e magnetismo naturale verso il pubblico",
        "de": "starke Ausdruckskraft, Charisma und natürliche Publikumsanziehung",
        "ar": "عمق عاطفي وكاريزما وقدرة طبيعية على جذب الجمهور",
        "tr": "güçlü duygusal ifade, karizma ve kitleleri etkileme gücü",
    },
    "sports": {
        "ru": "спортивный азарт, воля к победе и умение держать темп под давлением",
        "en": "competitive drive, resilience, and peak focus under pressure",
        "es": "impulso competitivo, temple y foco máximo bajo presión",
        "pt": "espírito competitivo, resiliência e foco sob pressão",
        "fr": "esprit de compétition, endurance et maîtrise sous pression",
        "it": "grinta competitiva, tenuta e lucidità sotto pressione",
        "de": "Wettkampfwille, Belastbarkeit und Fokus unter Druck",
        "ar": "روح التنافس والصلابة والتركيز العالي تحت الضغط",
        "tr": "rekabetçi ruh, dayanıklılık ve baskı altında odaklanma",
    },
    "tech_ai": {
        "ru": "независимый системный ум, который строит продукты по своим правилам",
        "en": "an independent systems mind built to architect scalable breakthroughs",
        "es": "mente sistémica independiente capaz de crear soluciones escalables",
        "pt": "mente sistêmica independente focada em inovação e escala",
        "fr": "un esprit systémique indépendant fait pour bâtir des innovations",
        "it": "mente sistemica indipendente orientata a costruire innovazione",
        "de": "ein unabhängiger Systemdenker für skalierbare Innovationen",
        "ar": "عقلية منظومية مستقلة تبتكر وتبني حلولاً تقنية مؤثرة",
        "tr": "kendi kurallarıyla ölçeklenebilir sistemler kuran bağımsız bir zihin",
    },
    "business_finance": {
        "ru": "стратегический расчёт, чутьё на ресурсы и хладнокровие в решениях",
        "en": "strategic judgment, resource instinct, and calm executive nerve",
        "es": "criterio estratégico, olfato financiero y temple en las decisiones",
        "pt": "visão estratégica, senso financeiro e firmeza nas decisões",
        "fr": "jugement stratégique, flair financier et sang-froid décisionnel",
        "it": "visione strategica, fiuto per le risorse e lucidità decisionale",
        "de": "strategischer Weitblick, Ressourcensinn und ruhige Entscheidungsstärke",
        "ar": "حس استراتيجي وإدارة للموارد وثبات في القرارات الكبرى",
        "tr": "stratejik öngörü, kaynak sezgisi ve kararlarda soğukkanlılık",
    },
    "science_med": {
        "ru": "глубокий исследовательский фокус и доведение метода до совершенства",
        "en": "deep investigative focus and relentless rigor in method",
        "es": "enfoque investigador profundo y rigor metodológico constante",
        "pt": "foco investigativo profundo e rigor metodológico constante",
        "fr": "rigueur méthodologique et profondeur d’investigation remarquable",
        "it": "profonda concentrazione analitica e rigore nel metodo",
        "de": "tiefer Forschungsdrang und kompromisslose Methodik",
        "ar": "تركيز بحثي عميق ودقة منهجية عالية",
        "tr": "derin araştırma odağı ve yöntemde yüksek titizlik",
    },
    "psychology": {
        "ru": "тонкое понимание скрытых мотивов людей и глубина эмпатии",
        "en": "sharp insight into human motives paired with grounded empathy",
        "es": "lectura aguda de los motivos humanos y empatía profunda",
        "pt": "leitura profunda das motivações humanas com empatia prática",
        "fr": "compréhension fine des ressorts humains et empathie lucide",
        "it": "lettura lucida dei motivi profondi e autentica empatia",
        "de": "klares Gespür für innere Motive und fundierte Empathie",
        "ar": "فهم عميق لدوافع البشر مع تعاطف متزن",
        "tr": "insan motivasyonlarını derinlemesine okuma ve dengeli empati",
    },
    "writing_media": {
        "ru": "дар точно формулировать смыслы и вести за собой через слово",
        "en": "the gift of turning complex ideas into clear, memorable language",
        "es": "el don de transformar ideas complejas en palabras memorables",
        "pt": "o dom de transformar ideias complexas em linguagem marcante",
        "fr": "le don de traduire des idées fortes en récits marquants",
        "it": "il talento di trasformare idee complesse in parole incisive",
        "de": "die Gabe, komplexe Gedanken in präzise Sprache zu fassen",
        "ar": "موهبة تحويل الأفكار العميقة إلى كلمات مؤثرة وواضحة",
        "tr": "karmaşık fikirleri net ve etkileyici anlatıma dönüştürme yeteneği",
    },
    "politics_law": {
        "ru": "способность брать ответственность и выстраивать масштабные процессы",
        "en": "willingness to shoulder public responsibility and lead large systems",
        "es": "capacidad de asumir liderazgo público y ordenar grandes sistemas",
        "pt": "capacidade de assumir liderança pública e estruturar grandes projetos",
        "fr": "sens des responsabilités publiques et conduite de grands systèmes",
        "it": "capacità di guida pubblica e organizzazione su larga scala",
        "de": "Verantwortungsbereitschaft und Führungskraft für große Systeme",
        "ar": "القدرة على تحمل المسؤولية القيادية وتنظيم الأنظمة الكبرى",
        "tr": "kamusal sorumluluk alma ve büyük sistemleri yönetme gücü",
    },
    "gastronomy": {
        "ru": "чувство вкуса, высокий темп и мастерство превращать рутину в искусство",
        "en": "sensory mastery, high tempo, and turning daily craft into an art",
        "es": "maestría sensorial, ritmo intenso y oficio convertido en arte",
        "pt": "domínio sensorial, ritmo alto e ofício elevado à arte",
        "fr": "maîtrise sensorielle, exigence de rythme et art du goût",
        "it": "maestria sensoriale, ritmo alto e mestiere elevato ad arte",
        "de": "Gespür für Qualität, hohes Tempo und gelebte Handwerkskunst",
        "ar": "إتقان حسي وإيقاع عمل عالٍ يحول الحرفة إلى فن",
        "tr": "duyusal ustalık, yüksek tempo ve zanaatı sanata dönüştürme",
    },
    "space_aviation": {
        "ru": "хладнокровная точность, вестибулярный контроль и тяга к новым горизонтам",
        "en": "cool precision under load, spatial poise, and frontier exploration drive",
        "es": "precisión serena bajo presión y empuje de exploración límite",
        "pt": "precisão serena sob pressão e vocação para fronteiras extremas",
        "fr": "sang-froid technique, maîtrise spatiale et goût des frontières",
        "it": "precisione lucida sotto pressione e spinta verso nuovi confini",
        "de": "kühle Präzision unter Belastung und Pioniergeist für neue Horizonte",
        "ar": "دقة هادئة تحت الضغط وتوازن عالٍ في استكشاف الآفاق",
        "tr": "baskı altında soğukkanlı kesinlik ve sınırları aşma tutkusu",
    },
    "extreme_adventure": {
        "ru": "телесная собранность, управление риском и вкус к запредельной дистанции",
        "en": "embodied nerve, risk calibration, and mastery of extreme environments",
        "es": "temple corporal, gestión del riesgo y dominio de entornos extremos",
        "pt": "domínio corporal, gestão de risco e fôlego para ambientes extremos",
        "fr": "maîtrise du risque, sang-froid physique et goût de l'extrême",
        "it": "lucidità fisica, gestione del rischio e resistenza estrema",
        "de": "körperliche Präsenz, Risikokompetenz und Ausdauer im Extrembereich",
        "ar": "تماسك جسدي وقدرة عالية على إدارة المخاطر والبيئات القصوى",
        "tr": "bedensel odak, risk yönetimi ve ekstrem koşullarda ustalık",
    },
    "military_strategy": {
        "ru": "жёсткая стратегическая дисциплина, выдержка и расчёт на много ходов вперёд",
        "en": "disciplined command nerve, long-horizon tactics, and decisive composure",
        "es": "disciplina táctica, templanza estratégica y firmeza en decisiones clave",
        "pt": "disciplina tática, visão de longo alcance e firmeza decisória",
        "fr": "discipline stratégique, sang-froid et vision tactique à long terme",
        "it": "disciplina tattica, tenuta strategica e lucidità decisionale",
        "de": "strategische Disziplin, Nervenstärke und Weitblick unter Druck",
        "ar": "انضباط استراتيجي وثبات حاسم في إدارة المواقف الصعبة",
        "tr": "stratejik disiplin, soğukkanlılık ve kararlı komuta gücü",
    },
    "medicine_surgery": {
        "ru": "ювелирная точность, стрессоустойчивость и глубокое служение человеку",
        "en": "clinical precision under pressure and dedicated healing stewardship",
        "es": "precisión clínica bajo presión y vocación profunda de cuidado",
        "pt": "precisão clínica sob pressão e vocação genuína para curar",
        "fr": "précision clinique, sang-froid et engagement profond envers le soin",
        "it": "precisione clinica sotto pressione e profonda dedizione alla cura",
        "de": "klinische Präzision unter Druck und tiefe Hingabe an Heilung",
        "ar": "دقة سريرية فائقة تحت الضغط وتفانٍ عميق في شفاء الإنسان",
        "tr": "baskı altında klinik kesinlik ve insana adanmış iyileştirme gücü",
    },
    "spiritual_clergy": {
        "ru": "нравственная глубина, сострадание и дар объединять людей вокруг смысла",
        "en": "moral depth, compassionate presence, and guiding communities through meaning",
        "es": "hondura moral, compasión activa y guía comunitaria con propósito",
        "pt": "profundidade ética, compaixão prática e liderança de propósito",
        "fr": "profondeur morale, compassion agissante et sens du lien humain",
        "it": "profondità etica, compassione concreta e guida orientata al senso",
        "de": "moralische Tiefe, Mitgefühl und sinnstiftende Führungskraft",
        "ar": "عمق أخلاقي وتعاطف صادق وقدرة على توحيد الناس حول المعنى",
        "tr": "ahlaki derinlik, şefkatli duruş ve anlam etrafında topluluk kurma gücü",
    },
    "hardware_engineering": {
        "ru": "конструкторский гений, любовь к физическим системам и точной механике",
        "en": "hands-on engineering rigor and passion for enduring physical machines",
        "es": "ingenio constructivo y dominio de sistemas físicos de alta precisión",
        "pt": "rigor construtivo e domínio de máquinas e sistemas físicos reais",
        "fr": "génie constructif et maîtrise des systèmes mécaniques exigeants",
        "it": "ingegno costruttivo e padronanza di sistemi fisici ad alta precisione",
        "de": "Konstruktionsgenie und Präzision in realen technischen Systemen",
        "ar": "عبقرية هندسية وشغف ببناء الأنظمة الميكانيكية الدقيقة",
        "tr": "yapısal mühendislik dehası ve fiziksel sistemlerde yüksek hassasiyet",
    },
    "chess_strategy": {
        "ru": "глубокий просчёт вариантов, комбинационное мышление и ледяная выдержка",
        "en": "multi-step foresight, pattern calculation, and calm strategic nerve",
        "es": "cálculo combinatorio profundo y frialdad estratégica en escenarios complejos",
        "pt": "cálculo combinatório profundo e calma estratégica em cenários complexos",
        "fr": "calcul combinatoire profond, anticipation et sang-froid stratégique",
        "it": "calcolo profondo delle varianti e freddezza strategica nei momenti chiave",
        "de": "tiefes Variantenkalkül, Kombinatorik und eiskalte Nervenstärke",
        "ar": "حساب عميق للاحتمالات وتفكير استراتيجي هادئ وحاسم",
        "tr": "çok hamleli öngörü, kombinasyon zekâsı ve sakin stratejik irade",
    },
    "law_investigation": {
        "ru": "дотошный поиск фактов, острота аргументов и смелость говорить правду",
        "en": "forensic rigor, incisive advocacy, and courage for uncovering truth",
        "es": "rigor forense, argumentación precisa y firmeza para esclarecer hechos",
        "pt": "rigor investigativo, oratória incisiva e coragem na busca por fatos",
        "fr": "rigueur d'enquête, force d'argumentation et courage face aux faits",
        "it": "rigore investigativo, argomentazione lucida e ricerca della verità",
        "de": "forensische Gründlichkeit, scharfe Argumentation und Wahrheitsmut",
        "ar": "دقة استقصائية وبراعة في الحجة وشجاعة في كشف الحقائق",
        "tr": "titiz olgu araştırması, keskin savunma ve gerçeği ortaya çıkarma cesareti",
    },
    "nature_zoology": {
        "ru": "терпеливая наблюдательность, любовь к живому миру и бережная системность",
        "en": "patient field observation and lifelong stewardship of the living world",
        "es": "observación paciente de campo y cuidado profundo del mundo vivo",
        "pt": "observação paciente de campo e cuidado sistêmico com a natureza",
        "fr": "observation patiente du vivant et respect méthodique de la nature",
        "it": "osservazione paziente della natura e cura sistematica del mondo vivo",
        "de": "geduldige Naturbeobachtung und fürsorgliches Systemverständnis",
        "ar": "دقة الملاحظة الميدانية والشغف العميق بدراسة الطبيعة والكائنات",
        "tr": "sabırlı doğa gözlemi ve canlı dünyaya yönelik özenli araştırma tutkusu",
    },
    "high_craft_luxury": {
        "ru": "безупречный вкус, ювелирное терпение и умение доводить форму до эталона",
        "en": "rare artisanal patience, refined aesthetic taste, and enduring luxury craft",
        "es": "paciencia artesanal extrema, gusto refinado y perfección en el detalle",
        "pt": "paciência artesanal rara, gosto refinado e precisão em alta joalheria",
        "fr": "patience artisanale d'exception, goût sûr et perfection du détail",
        "it": "pazienza artigianale rara, gusto raffinato e cura assoluta del dettaglio",
        "de": "höchste Handwerkskunst, Geduld und zeitloses Gespür für Ästhetik",
        "ar": "صبر حرفي نادر وذوق رفيع يحوّل التفاصيل الدقيقة إلى تحف خالدة",
        "tr": "nadir zanaat sabrı, rafine estetik zevk ve detaylarda kusursuzluk",
    },
    "education_popularization": {
        "ru": "редкий дар переводить сложную науку на живой, вдохновляющий язык",
        "en": "turning complex knowledge into vivid, unforgettable human insight",
        "es": "el don de traducir saberes complejos en ideas claras y apasionantes",
        "pt": "o dom de traduzir ciência complexa em linguagem viva e inspiradora",
        "fr": "l'art de rendre lumineux les savoirs les plus exigeants",
        "it": "il talento di rendere chiare e appassionanti le idee più complesse",
        "de": "komplexe Wissenschaft klar, lebendig und begeisternd zu vermitteln",
        "ar": "موهبة تبسيط العلوم المعقدة ونقلها بلغة حية ومُلهمة",
        "tr": "karmaşık bilgiyi canlı ve ilham verici bir dille aktarma yeteneği",
    },
}

_HOUSE_LINK_CHIP_I18N: Dict[str, str] = {
    "ru": "Связка {a} ↔ {b}",
    "en": "Link {a} ↔ {b}",
    "es": "Vínculo {a} ↔ {b}",
    "pt": "Conexão {a} ↔ {b}",
    "fr": "Lien {a} ↔ {b}",
    "it": "Legame {a} ↔ {b}",
    "de": "Verbindung {a} ↔ {b}",
    "ar": "رابط {a} ↔ {b}",
    "tr": "Bağ {a} ↔ {b}",
}


def _load_index() -> List[Dict[str, Any]]:
    global _CELEB_INDEX, _INDEX_MTIME
    try:
        if not _DATA_PATH.exists():
            return []
        mt = _DATA_PATH.stat().st_mtime
        if not _CELEB_INDEX or mt != _INDEX_MTIME:
            raw = json.loads(_DATA_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                _CELEB_INDEX = raw
                _INDEX_MTIME = mt
    except Exception:
        pass
    return _CELEB_INDEX


def extract_star_signature_from_sig(sig: Dict[str, Any]) -> Dict[str, Any]:
    """Extracts compact comparable star signature from _compute_chart_signature output."""
    has_time = bool(sig.get("has_birth_time"))
    pmap = sig.get("planet_map") or {}
    voc = sig.get("vocation") or {}

    tight_aspects: List[List[Any]] = []
    for asp in (sig.get("all_aspects") or []):
        orb = float(asp.get("orb") or 99.0)
        if orb > 3.05:
            continue
        p1, p2 = str(asp.get("p1") or ""), str(asp.get("p2") or "")
        if not has_time and (p1 in ("Ascendant", "Medium_Coeli") or p2 in ("Ascendant", "Medium_Coeli")):
            continue
        if p1 in ("Ascendant", "Medium_Coeli", "True_Node", "Mean_Node", "Mean_Lilith") and p2 in ("Ascendant", "Medium_Coeli", "True_Node", "Mean_Node", "Mean_Lilith"):
            continue
        tight_aspects.append([p1, p2, str(asp.get("aspect") or "").capitalize(), round(orb, 2)])

    dignities: List[List[Any]] = []
    for de in (voc.get("domiciles") or []):
        if de.get("planet") in _CORE_PLANETS:
            dignities.append([de["planet"], "domicile", int(de.get("house") or 1)])
    for ex in (voc.get("exaltations") or []):
        if ex.get("planet") in _CORE_PLANETS:
            dignities.append([ex["planet"], "exaltation", int(ex.get("house") or 1)])

    out: Dict[str, Any] = {
        "has_birth_time": has_time,
        "sun_sign": str((pmap.get("Sun") or {}).get("sign") or ""),
        "moon_sign": str((pmap.get("Moon") or {}).get("sign") or ""),
        "mercury_sign": str((pmap.get("Mercury") or {}).get("sign") or ""),
        "venus_sign": str((pmap.get("Venus") or {}).get("sign") or ""),
        "mars_sign": str((pmap.get("Mars") or {}).get("sign") or ""),
        "dominant_element": str(sig.get("dominant_element") or ""),
        "dominant_modality": str(sig.get("dominant_modality") or ""),
        "dignities": dignities,
        "tight_aspects": tight_aspects[:14],
    }

    if has_time:
        h_scores = sig.get("house_scores") or {}
        strong_h = [int(h) for h, _ in sorted(h_scores.items(), key=lambda kv: -float(kv[1]))[:2]]
        out.update({
            "mc_sign": str(sig.get("mc_sign") or ""),
            "asc_sign": str(sig.get("asc_sign") or ""),
            "r_mc_mod": str(voc.get("r_mc_mod") or ""),
            "r_mc_house": int(voc.get("r_mc_house") or 10),
            "mc_conj": [p for p, _ in (voc.get("mc_conj") or [])],
            "asc_conj": [p for p, _ in (voc.get("asc_conj") or [])],
            "house_links": {k: round(float(v), 2) for k, v in (voc.get("house_links") or {}).items()},
            "stellium_houses": [int(h) for h in (voc.get("stellium_houses") or [])],
            "strong_houses": strong_h,
        })
    return out


def _norm_asp_key(p1: str, p2: str, asp: str) -> Tuple[str, str, str]:
    a, b = sorted((p1, p2))
    return (a, b, asp.lower())


_SPORT_POOL = {"sports", "extreme_adventure", "dance_stage", "space_aviation"}

_SPORT_SUBGROUP_CLUSTERS: Dict[str, Tuple[str, ...]] = {
    "mind_body": ("dance_stage", "sports"),
    "water": ("extreme_adventure", "sports"),
    "martial": ("sports", "extreme_adventure"),
    "strength": ("sports", "extreme_adventure", "space_aviation"),
    "endurance": ("extreme_adventure", "space_aviation", "sports"),
    "team": ("sports",),
    "racket": ("sports",),
}


def _target_clusters_for_user(topic: str, top_matches: List[Dict[str, Any]]) -> set[str]:
    if topic == "sport":
        clusters: set[str] = set()
        for it in top_matches:
            sg = str(it.get("subgroup") or "")
            for cl in _SPORT_SUBGROUP_CLUSTERS.get(sg, ("sports",)):
                clusters.add(cl)
        return clusters or set(_SPORT_POOL)
    clusters = set()
    mapping = _EDU_ID_TO_CLUSTERS if topic == "education" else _CAREER_ID_TO_CLUSTERS
    for it in top_matches[:5]:
        for cl in mapping.get(str(it.get("id") or ""), ()):
            clusters.add(cl)
    return clusters


def find_star_matches(
    sig: Dict[str, Any],
    *,
    topic: str,
    top_matches: List[Dict[str, Any]],
    lang: str,
    pick_lang_fn,
    sign_labels: Dict[str, Dict[str, str]],
    planet_labels: Dict[str, Dict[str, str]],
    aspect_labels: Dict[str, Dict[str, str]],
    element_labels: Dict[str, Dict[str, str]],
    dignity_labels: Dict[str, Dict[str, str]],
    exclude_slug: Optional[str] = None,
    limit: int = 3,
) -> List[Dict[str, Any]]:
    if topic not in ("career", "education", "sport"):
        return []
    index = _load_index()
    if not index:
        return []

    user_ss = extract_star_signature_from_sig(sig)
    user_has_time = bool(user_ss.get("has_birth_time"))
    top1_clusters = _target_clusters_for_user(topic, top_matches[:1])
    top2_clusters = _target_clusters_for_user(topic, top_matches[:2])
    top3_clusters = _target_clusters_for_user(topic, top_matches[:3])
    top5_clusters = _target_clusters_for_user(topic, top_matches[:5])

    user_links = set((user_ss.get("house_links") or {}).keys())
    user_stelliums = set(user_ss.get("stellium_houses") or [])
    user_mc_conj = set(user_ss.get("mc_conj") or [])
    user_dignities = {(d[0], d[1]): d[2] for d in (user_ss.get("dignities") or [])}
    user_asps = {
        _norm_asp_key(a[0], a[1], a[2]): (a[0], a[1], a[2], float(a[3]))
        for a in (user_ss.get("tight_aspects") or [])
    }

    candidates: List[Tuple[float, Dict[str, Any], List[str], List[str]]] = []

    for star in index:
        if exclude_slug and star.get("slug") == exclude_slug:
            continue
        star_has_time = bool(star.get("has_birth_time"))
        star_cluster = str(star.get("vocation_cluster") or "")
        if topic == "sport" and star_cluster not in _SPORT_POOL:
            continue
        score = 0.0
        chips: List[str] = []
        reason_phrases: List[str] = []

        if user_has_time and star_has_time:
            # 1. MC Axis + Ruler House or MC Conjunction
            if user_ss.get("mc_sign") == star.get("mc_sign") and user_ss.get("r_mc_house") == star.get("r_mc_house"):
                score += 4.0
                mc_l = pick_lang_fn(sign_labels.get(star["mc_sign"]), lang)
                chips.append(f"MC {mc_l}")
                reason_phrases.append(f"MC {mc_l}")
            elif user_ss.get("mc_sign") == star.get("mc_sign"):
                score += 2.0
                mc_l = pick_lang_fn(sign_labels.get(star["mc_sign"]), lang)
                chips.append(f"MC {mc_l}")
                reason_phrases.append(f"MC {mc_l}")

            shared_mc_conj = user_mc_conj & set(star.get("mc_conj") or [])
            if shared_mc_conj:
                pl = next(iter(shared_mc_conj))
                pl_l = pick_lang_fn(planet_labels.get(pl), lang)
                score += 2.8
                chips.append(f"{pl_l} ☌ MC")
                reason_phrases.append(f"{pl_l} ☌ MC")

            # 2. Stellium house match (rare high-signal anchor)
            common_st = user_stelliums & set(star.get("stellium_houses") or [])
            if common_st:
                sh = next(iter(common_st))
                score += 2.8
                st_lbl = {
                    "ru": f"Стеллиум в {sh}-м доме",
                    "en": f"House {sh} stellium",
                    "es": f"Stellium en Casa {sh}",
                    "pt": f"Stellium na Casa {sh}",
                    "fr": f"Stellium en Maison {sh}",
                    "it": f"Stellium in Casa {sh}",
                    "de": f"Stellium in Haus {sh}",
                    "ar": f"تجمع كواكب في البيت {sh}",
                    "tr": f"{sh}. Ev stelyumu",
                }.get(lang, f"House {sh} stellium")
                chips.append(st_lbl)
                reason_phrases.append(st_lbl.lower() if lang == "ru" else st_lbl)

            # 3. Vocation House Links: prioritize specific links over frequent universal links (10-5, 10-11, 10-12, 6-10)
            star_links = set((star.get("house_links") or {}).keys())
            common_links = [lk for lk in _SPECIFIC_LINKS if lk in user_links and lk in star_links]
            for lk in common_links[:2]:
                a_s, b_s = lk.split("-")
                score += 0.85 if lk in _COMMON_LINKS else 2.2
                chip = _HOUSE_LINK_CHIP_I18N.get(lang, _HOUSE_LINK_CHIP_I18N["en"]).format(a=a_s, b=b_s)
                if len(chips) < 3:
                    chips.append(chip)
                if len(reason_phrases) < 3:
                    reason_phrases.append(chip.lower() if lang == "ru" else chip)

        # 4. Shared Tight Aspects (<= 2.0 deg ultra-high weight, <= 3.0 deg moderate; skip outer-to-outer)
        _OUTER = {"Uranus", "Neptune", "Pluto"}
        star_asps = star.get("tight_aspects") or []
        asp_hits = 0
        # Sort star tight aspects by tightness so <= 2.0 deg pairs appear first
        sorted_asps = sorted(star_asps, key=lambda x: float(x[3]) if len(x) > 3 else 3.0)
        for sa in sorted_asps:
            p1, p2, aname = sa[0], sa[1], sa[2]
            s_orb = float(sa[3]) if len(sa) > 3 else 2.5
            if p1 in _OUTER and p2 in _OUTER:
                continue
            if (not user_has_time or not star_has_time) and (
                p1 in ("Ascendant", "Medium_Coeli") or p2 in ("Ascendant", "Medium_Coeli")
            ):
                continue
            k = _norm_asp_key(p1, p2, aname)
            u_rec = user_asps.get(k)
            if u_rec:
                u_orb = float(u_rec[3])
                is_exact = (u_orb <= 2.0 and s_orb <= 2.0)
                score += 3.4 if is_exact else 2.0
                asp_hits += 1
                p1_l = pick_lang_fn(planet_labels.get(p1), lang)
                p2_l = pick_lang_fn(planet_labels.get(p2), lang)
                a_l = pick_lang_fn(aspect_labels.get(aname), lang)
                lbl = f"{p1_l} {a_l} {p2_l}"
                if len(chips) < 3:
                    chips.append(lbl)
                if len(reason_phrases) < 3:
                    reason_phrases.append(lbl)
                if asp_hits >= 2:
                    break

        # 5. Shared Essential Dignity (Sun..Saturn, high weight)
        dig_hits = 0
        for sd in (star.get("dignities") or []):
            key = (sd[0], sd[1])
            if key in user_dignities:
                score += 2.5
                dig_hits += 1
                pl_l = pick_lang_fn(planet_labels.get(sd[0]), lang)
                dl_l = pick_lang_fn(dignity_labels.get(sd[1]), lang)
                lbl = f"{pl_l} {dl_l}"
                if len(chips) < 3:
                    chips.append(lbl)
                if len(reason_phrases) < 3:
                    reason_phrases.append(lbl)
                if dig_hits >= 2:
                    break

        # 6. Personal Planet Sign Matches
        sign_weights = (
            ("sun_sign", "Sun", 1.4),
            ("moon_sign", "Moon", 1.2),
            ("mars_sign", "Mars", 1.0 if topic == "sport" else 0.75),
            ("venus_sign", "Venus", 0.75),
            ("mercury_sign", "Mercury", 0.9 if topic == "education" else 0.7),
        )
        for s_key, p_name, sw in sign_weights:
            usg = user_ss.get(s_key)
            if usg and usg == star.get(s_key):
                score += sw
                pl_l = pick_lang_fn(planet_labels.get(p_name), lang)
                sg_l = pick_lang_fn(sign_labels.get(usg), lang)
                lbl = f"{pl_l} {sg_l}"
                if len(chips) < 3:
                    chips.append(lbl)
                if len(reason_phrases) < 3:
                    reason_phrases.append(lbl)

        # 7. Dominant Element & Strong Thematic Cluster Relevance
        if user_ss.get("dominant_element") and user_ss.get("dominant_element") == star.get("dominant_element"):
            score += 0.6

        if star_cluster in top1_clusters:
            score += 7.5
        elif star_cluster in top2_clusters:
            score += 5.0
        elif star_cluster in top3_clusters:
            score += 1.5
        elif topic == "sport" and star_cluster in _SPORT_POOL:
            score -= 1.0
        elif star_cluster in top5_clusters:
            score -= 4.5
        else:
            score -= 14.0

        # Do not penalize Contour B stars that belong to user's Top-2 clusters (many RU arts/dance/fashion stars have no birth time)
        if user_has_time and not star_has_time:
            if star_cluster in top2_clusters:
                score += 1.6
            else:
                score *= 0.70

        # Small regional tie-break
        if lang != "ru" and star.get("country_region") == "global":
            score += 0.35

        if score <= 2.0 or not chips:
            continue

        # Deduplicate chips & phrases preserving order
        uniq_chips = list(dict.fromkeys(chips))[:3]
        uniq_phrases = list(dict.fromkeys(reason_phrases))[:3]
        candidates.append((round(score, 4), star, uniq_chips, uniq_phrases))

    # Strict Top-3 cluster purity: allow non-top3 adjacent stars ONLY if fewer than `limit` candidates exist in top3_clusters
    if topic in ("career", "education") and top3_clusters:
        in_top3 = [c for c in candidates if str(c[1].get("vocation_cluster") or "") in top3_clusters]
        if len(in_top3) >= limit:
            candidates = in_top3
        elif in_top3:
            adj_only = [c for c in candidates if str(c[1].get("vocation_cluster") or "") in top5_clusters and str(c[1].get("vocation_cluster") or "") not in top3_clusters]
            candidates = in_top3 + adj_only[:1]

    candidates.sort(key=lambda row: (-row[0], row[1]["slug"]))
    if not candidates:
        return []

    leader_score = candidates[0][0]
    selected: List[Tuple[float, Dict[str, Any], List[str], List[str]]] = []
    used_slugs: set[str] = set()
    cluster_counts: Dict[str, int] = {}

    if lang == "ru":
        # Pick ru_cis star ONLY from Top-2 (or Top-3 fallback) relevant clusters — never force business stars onto artists
        ru_relevant = [
            c for c in candidates
            if c[1].get("country_region") == "ru_cis"
            and str(c[1].get("vocation_cluster") or "") in top2_clusters
            and c[0] >= leader_score * 0.38
        ] or [
            c for c in candidates
            if c[1].get("country_region") == "ru_cis"
            and str(c[1].get("vocation_cluster") or "") in top3_clusters
            and c[0] >= leader_score * 0.48
        ]
        gl_cands = [c for c in candidates if c[1].get("country_region") != "ru_cis"]
        if ru_relevant:
            chosen_ru = ru_relevant[0]
            selected.append(chosen_ru)
            used_slugs.add(chosen_ru[1]["slug"])
            vcl = str(chosen_ru[1].get("vocation_cluster") or "")
            cluster_counts[vcl] = 1
        if gl_cands:
            chosen_gl = next((c for c in gl_cands if c[1].get("vocation_cluster") not in cluster_counts), gl_cands[0])
            selected.append(chosen_gl)
            used_slugs.add(chosen_gl[1]["slug"])
            vcl = str(chosen_gl[1].get("vocation_cluster") or "")
            cluster_counts[vcl] = cluster_counts.get(vcl, 0) + 1
    else:
        gl_only = [c for c in candidates if c[1].get("country_region") != "ru_cis"]
        if len(gl_only) >= limit:
            candidates = gl_only

    # Fill remaining slots (up to `limit`, preferring cluster diversity)
    for max_per_cl in (1, 2, 3):
        if len(selected) >= limit:
            break
        for row in candidates:
            if len(selected) >= limit:
                break
            sl = row[1]["slug"]
            if sl in used_slugs:
                continue
            vcl = str(row[1].get("vocation_cluster") or "other")
            if cluster_counts.get(vcl, 0) < max_per_cl:
                selected.append(row)
                used_slugs.add(sl)
                cluster_counts[vcl] = cluster_counts.get(vcl, 0) + 1

    selected.sort(key=lambda row: (-row[0], row[1]["slug"]))

    # Format output with human explanation in 9 locales
    out: List[Dict[str, Any]] = []
    top_sc = max(selected[0][0], 1.0)
    prev_pct = 96
    for idx, (sc, star, chips, phrases) in enumerate(selected[:limit]):
        ratio = sc / top_sc
        raw_pct = int(round(78 + 16 * ratio - idx * 2))
        pct = max(72, min(prev_pct - 1 if idx > 0 else 95, raw_pct))
        prev_pct = pct

        vcl = str(star.get("vocation_cluster") or "arts_visual")
        cl_phrase = pick_lang_fn(_CLUSTER_PHRASE_I18N.get(vcl) or _CLUSTER_PHRASE_I18N["arts_visual"], lang)
        feats_joined = " + ".join(phrases)
        sig_tpl = {
            "ru": f"Общая формула: {feats_joined} — {cl_phrase}.",
            "en": f"Shared formula: {feats_joined} — {cl_phrase}.",
            "es": f"Fórmula común: {feats_joined} — {cl_phrase}.",
            "pt": f"Fórmula em comum: {feats_joined} — {cl_phrase}.",
            "fr": f"Formule partagée : {feats_joined} — {cl_phrase}.",
            "it": f"Formula condivisa: {feats_joined} — {cl_phrase}.",
            "de": f"Gemeinsame Formel: {feats_joined} — {cl_phrase}.",
            "ar": f"صيغة مشتركة: {feats_joined} — {cl_phrase}.",
            "tr": f"Ortak formül: {feats_joined} — {cl_phrase}.",
        }
        name_map = star.get("name_i18n") or {}
        kf_map = star.get("known_for_i18n") or {}
        out.append({
            "slug": star["slug"],
            "name": pick_lang_fn(name_map, lang) or star["slug"],
            "known_for": pick_lang_fn(kf_map, lang),
            "photo_url": star.get("photo_url"),
            "country_region": star.get("country_region") or "global",
            "vocation_cluster": vcl,
            "has_birth_time": bool(star.get("has_birth_time")),
            "similarity_percent": pct,
            "matched_chips": chips,
            "shared_signature": sig_tpl.get(lang, sig_tpl["en"]),
        })

    return out
