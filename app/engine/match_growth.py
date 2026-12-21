from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


_ASPECT_BLOCKERS: Dict[str, Dict[str, Any]] = {
    "sun_pluto": {
        "pairs": {("Sun", "Pluto"), ("Medium_Coeli", "Pluto")},
        "title": {
            "ru": "Отпускать гиперконтроль и делегировать",
            "en": "Let Go of Hyper-Control & Delegate",
            "es": "Soltar el hipercontrol y delegar",
            "pt": "Soltar o hipercontrole e delegar",
            "fr": "Lâcher l’hypercontrôle et déléguer",
            "it": "Lasciare l’ipercontrollo e delegare",
            "de": "Überkontrolle abgeben & delegieren",
            "ar": "تخفيف السيطرة المفرطة والتفويض",
            "tr": "Aşırı Kontrolü Bırakmak ve Yetki Devretmek",
        },
        "blocker": {
            "ru": "Привычка «сделать самому, иначе испортят» и скрытое напряжение в борьбе за влияние тормозят переход на масштаб.",
            "en": "The urge to carry every critical decision alone and silent power friction keep you stuck at the tactical ceiling.",
            "es": "Querer controlarlo todo por desconfianza y desgastarte en luchas de poder frena tu salto de escala.",
            "pt": "Tentar controlar cada detalhe sozinho e gastar energia em disputas de poder trava o próximo nível.",
            "fr": "Vouloir tout porter seul par peur de perdre la main bloque votre passage à l’échelle supérieure.",
            "it": "Voler gestire tutto da solo e logorarti in tensioni di potere blocca il salto di livello.",
            "de": "Alles selbst kontrollieren zu wollen und stille Machtkämpfe bremsen deinen Aufstieg.",
            "ar": "محاولة الإمساك بكل التفاصيل وحدك واستنزاف الطاقة في صراعات النفوذ يؤخر توسعك.",
            "tr": "Her şeyi tek başına kontrol etme isteği ve gizli güç mücadeleleri bir üst seviyeye geçişi yavaşlatır.",
        },
        "action": {
            "ru": "Переходите от ручного контроля к сильным партнёрствам, регламентам приёмки и прозрачным правилам игры.",
            "en": "Build clear acceptance criteria, trust vetted partners, and reserve your energy for strategy instead of micromanagement.",
            "es": "Define reglas claras, apoya a socios fiables y enfócate en la estrategia en lugar del microcontrol.",
            "pt": "Crie critérios objetivos de entrega, forme alianças de confiança e foque na visão estratégica.",
            "fr": "Fixez des critères de qualité objectifs et confiez l’exécution à des partenaires fiables.",
            "it": "Definisci criteri oggettivi di consegna e affida l’operatività a collaboratori affidabili.",
            "de": "Setze klare Qualitätskriterien, delegiere operativ und fokussiere dich auf Strategie.",
            "ar": "ضع معايير جودة واضحة وفوّض التنفيذ لشركاء موثوقين لتتفرغ للاستراتيجية.",
            "tr": "Net kalite standartları kur, operasyonu güvenilir ortaklara devret ve stratejiye odaklan.",
        },
    },
    "moon_pluto": {
        "pairs": {("Moon", "Pluto")},
        "title": {
            "ru": "Психологическое айкидо и устойчивые границы",
            "en": "Emotional Boundaries & Calm Strategy",
            "es": "Límites emocionales y estrategia serena",
            "pt": "Limites emocionais e estratégia calma",
            "fr": "Limites émotionnelles et recul stratégique",
            "it": "Confini emotivi e strategia lucida",
            "de": "Emotionale Grenzen & ruhige Strategie",
            "ar": "حدود نفسية واضحة واستراتيجية هادئة",
            "tr": "Duygusal Sınırlar ve Sakin Strateji",
        },
        "blocker": {
            "ru": "Острая реакция на токсичную атмосферу, манипуляции и эмоциональные качели съедает ресурс раньше результата.",
            "en": "Absorbing office politics, covert pressure, or emotional volatility drains focus before major wins mature.",
            "es": "Implicarte emocionalmente en presiones ocultas o climas tensos agota tu energía antes de tiempo.",
            "pt": "Absorver pressões ocultas e oscilações emocionais drena sua força antes da virada.",
            "fr": "Absorber les tensions cachées et jeux psychologiques épuise votre élan.",
            "it": "Assorbire pressioni psicologiche e climi tesi consuma energie preziose.",
            "de": "Aufgeladene Stimmung und unterschwelliger Druck zehren Kraft vor dem Durchbruch.",
            "ar": "التأثر بالضغوط النفسية والتوترات الخفية يستنزف طاقتك قبل نضج النتائج.",
            "tr": "Gizli baskıları ve duygusal gerilimleri içselleştirmek büyük sonuçlardan önce enerjini tüketir.",
        },
        "action": {
            "ru": "Отделяйте факты от тона собеседника и переводите давление в спокойные письменные договорённости.",
            "en": "Separate facts from emotional tone, pause before reacting, and anchor tough talks in written terms.",
            "es": "Separa los hechos del tono y convierte la presión en acuerdos escritos claros.",
            "pt": "Separe fatos de reações emocionais e formalize acordos por escrito.",
            "fr": "Distinguez les faits de la charge émotionnelle et cadrez les échanges par écrit.",
            "it": "Separa i fatti dal tono emotivo e traduci le trattative in accordi scritti.",
            "de": "Trenne Fakten von Emotionen und halte Vereinbarungen nüchtern schriftlich fest.",
            "ar": "افصل الوقائع عن الانفعال، وحوّل أي ضغط إلى اتفاقات مكتوبة واضحة.",
            "tr": "Gerçekleri duygusal tondan ayır ve zor görüşmeleri yazılı mutabakatlara bağla.",
        },
    },
    "jupiter_saturn": {
        "pairs": {("Jupiter", "Saturn")},
        "title": {
            "ru": "Соединять масштаб с дисциплиной",
            "en": "Pair Big Vision with Weekly Discipline",
            "es": "Unir visión grande con disciplina semanal",
            "pt": "Unir ambição de escala com disciplina",
            "fr": "Allier grande vision et discipline régulière",
            "it": "Unire grande visione e disciplina settimanale",
            "de": "Große Vision mit Disziplin verbinden",
            "ar": "ربط الطموح الكبير بالانضباط الأسبوعي",
            "tr": "Büyük Vizyonu Haftalık Disiplinle Birleştirmek",
        },
        "blocker": {
            "ru": "Рывки между желанием «сделать всё и сразу» и перфекционистским стопором мешают ровной капитализации.",
            "en": "Swinging between over-ambitious leaps and perfectionist hesitation stalls steady compounding.",
            "es": "Oscilar entre querer abarcarlo todo y frenarte por perfeccionismo bloquea el crecimiento.",
            "pt": "Alternar entre metas gigantes e travas de perfeccionismo atrasa a consistência.",
            "fr": "Osciller entre ambition démesurée et perfectionnisme bloquant freine votre progression.",
            "it": "Oscillare tra ambizioni enormi e blocchi perfezionisti frena la crescita costante.",
            "de": "Zwischen Überambition und Perfektionismus-Blockade zu pendeln bremst stetiges Wachstum.",
            "ar": "التأرجح بين التوسع المفرط والتردد الكمالي يعطّل التراكم المهني المستقر.",
            "tr": "Aşırı büyük hedefler ile mükemmeliyetçi tutukluk arasında gidip gelmek istikrarlı büyümeyi engeller.",
        },
        "action": {
            "ru": "Разбивайте крупные цели на измеримые двухнедельные спринты с понятным минимумом на каждый день.",
            "en": "Slice big ambitions into 2-week milestones with a realistic minimum daily deliverable.",
            "es": "Divide tus planes en sprints de dos semanas con entregas concretas y medibles.",
            "pt": "Quebre grandes planos em ciclos de duas semanas com entregas mensuráveis.",
            "fr": "Découpez vos ambitions en sprints de deux semaines avec des jalons chiffrés.",
            "it": "Dividi i grandi obiettivi in sprint bisettimanali con risultati misurabili.",
            "de": "Zerlege große Ziele in 2-Wochen-Sprints mit klar messbaren Meilensteinen.",
            "ar": "قسّم الأهداف الكبيرة إلى مراحل أسبوعية قابلة للقياس وبخطوات يومية ثابتة.",
            "tr": "Büyük planları iki haftalık ölçülebilir sprintlere ve günlük net adımlara böl.",
        },
    },
    "mercury_neptune": {
        "pairs": {("Mercury", "Neptune"), ("Medium_Coeli", "Neptune")},
        "title": {
            "ru": "Структурная логика и фактчекинг",
            "en": "Structured Logic & Fact-Checking",
            "es": "Lógica estructurada y verificación",
            "pt": "Lógica estruturada e checagem de fatos",
            "fr": "Logique structurée et vérification",
            "it": "Logica strutturata e verifica dei dati",
            "de": "Klare Struktur & Faktencheck",
            "ar": "المنطق المنظم والتحقق من المعطيات",
            "tr": "Yapılandırılmış Mantık ve Veri Doğrulama",
        },
        "blocker": {
            "ru": "Размытые формулировки, избыток вдохновения без цифр и доверие на слово ведут к просчётам в сделках.",
            "en": "Vague assumptions, verbal-only agreements, and skipping raw numbers create costly blind spots.",
            "es": "Acuerdos ambiguos, exceso de intuición sin cifras y confiar de palabra generan errores.",
            "pt": "Acordos vagos e decisões só por intuição sem números abrem brechas caras.",
            "fr": "Les accords flous et décisions sans chiffres créent des angles morts coûteux.",
            "it": "Accordi vaghi e decisioni intuitive senza numeri creano rischi evitabili.",
            "de": "Unklare Absprachen und fehlende Kennzahlen führen zu vermeidbaren Fehleinschätzungen.",
            "ar": "الاعتماد على الوعود الشفهية والحدس دون أرقام يخلق ثغرات في الصفقات.",
            "tr": "Muğlak ifadeler ve rakamlara dayanmayan sözlü anlaşmalar pahalı hatalara yol açar.",
        },
        "action": {
            "ru": "Переводите интуитивные идеи в таблицы, сметы и короткое резюме по итогам каждого созвона.",
            "en": "Translate creative insights into spreadsheets, checklists, and written post-call recaps.",
            "es": "Pasa cada idea intuitiva a presupuestos, listas y resúmenes escritos.",
            "pt": "Transforme intuições em planilhas, escopos e resumos após reuniões.",
            "fr": "Traduisez vos intuitions en tableaux chiffrés et comptes-rendus écrits.",
            "it": "Traduci le intuizioni in tabelle, budget e riepiloghi scritti.",
            "de": "Übersetze Ideen konsequent in Checklisten, Zahlen und kurze Gesprächsprotokolle.",
            "ar": "حوّل الأفكار الإلهامية إلى جداول أرقام وملخصات مكتوبة بعد كل اجتماع.",
            "tr": "Sezgisel fikirleri tablolara, bütçelere ve görüşme sonrası yazılı özetlere dönüştür.",
        },
    },
    "mercury_saturn": {
        "pairs": {("Mercury", "Saturn")},
        "title": {
            "ru": "Преодолеть зажатость и синдром самозванца",
            "en": "Overcome Hesitation & Imposter Syndrome",
            "es": "Superar la rigidez y el síndrome del impostor",
            "pt": "Vencer a trava e a síndrome do impostor",
            "fr": "Dépasser l’autocensure et le syndrome de l’imposteur",
            "it": "Superare l’autocensura e la sindrome dell’impostore",
            "de": "Selbstzweifel & innere Blockade lösen",
            "ar": "تجاوز التردد ومتلازمة المحتال",
            "tr": "Tutukluğu ve Yetersizlik Hissini Aşmak",
        },
        "blocker": {
            "ru": "Ожидание «идеального диплома» и чрезмерная самокритика мешают вовремя озвучивать идеи и предлагать услуги.",
            "en": "Waiting until you feel 100% ready and over-editing your voice delay recognition and income.",
            "es": "Esperar a saberlo todo y criticarte en exceso frena que muestres tu valor a tiempo.",
            "pt": "Esperar pelo preparo perfeito e se criticar demais adiam sua visibilidade e renda.",
            "fr": "Attendre d’être « parfait » et trop vous censurer retardent votre reconnaissance.",
            "it": "Aspettare di sentirti pronto al 100% rallenta visibilità e guadagni.",
            "de": "Auf das perfekte Zertifikat zu warten und sich selbst zu bremsen kostet Chancen.",
            "ar": "انتظار الجاهزية المثالية والنقد الذاتي المفرط يؤخران ظهورك المهني.",
            "tr": "Mükemmel hazır olmayı beklemek ve aşırı öz eleştiri fırsatları geciktirir.",
        },
        "action": {
            "ru": "Выпускайте черновые решения быстрее и предъявляйте экспертизу до того, как почувствуете 100% готовность.",
            "en": "Ship Version 1 earlier and pitch your expertise before waiting for external perfection.",
            "es": "Lanza versiones iniciales antes y comunica tu criterio con seguridad práctica.",
            "pt": "Entregue versões práticas mais rápido e apresente seu trabalho sem esperar perfeição.",
            "fr": "Publiez vos premières versions plus tôt sans attendre la validation parfaite.",
            "it": "Rilascia prima le prime bozze operative e proponi il tuo valore senza attese.",
            "de": "Veröffentliche erste Versionen früher und zeige deine Expertise mutig in der Praxis.",
            "ar": "أطلق النسخة الأولى مبكراً واعرض خبرتك عملياً دون انتظار الكمال.",
            "tr": "İlk sürümleri daha hızlı yayınla ve kusursuzluk beklemeden uzmanlığını sun.",
        },
    },
    "mars_saturn": {
        "pairs": {("Mars", "Saturn")},
        "title": {
            "ru": "Управление темпом и выдержка в нагрузке",
            "en": "Pace Control & Strategic Patience",
            "es": "Control del ritmo y paciencia estratégica",
            "pt": "Gestão de ritmo e resistência estratégica",
            "fr": "Gestion du rythme et endurance stratégique",
            "it": "Gestione del ritmo e tenuta strategica",
            "de": "Tempomanagement & strategische Ausdauer",
            "ar": "إدارة الإيقاع والصبر الاستراتيجي",
            "tr": "Tempo Kontrolü ve Stratejik Sabır",
        },
        "blocker": {
            "ru": "При столкновении со стеной хочется либо давить до травмы/выгорания, либо резко бросить дело.",
            "en": "When obstacles resist, pushing twice as hard until exhaustion or quitting abruptly stalls momentum.",
            "es": "Ante bloqueos duros tiendes a forzar hasta agotarte o frenar en seco.",
            "pt": "Diante de barreiras você tende a forçar até a exaustão ou parar tudo.",
            "fr": "Face aux obstacles durs, forcer jusqu’à l’épuisement ou couper net brise l’élan.",
            "it": "Davanti agli ostacoli forzare fino allo sfinimento o fermarsi di colpo blocca i progressi.",
            "de": "Bei Widerstand bis zur Erschöpfung zu drücken oder abzubrechen stoppt den Fortschritt.",
            "ar": "الاندفاع المفرط أمام العقبات حتى الإنهاك أو التوقف المفاجئ يضعف الزخم.",
            "tr": "Engeller karşısında tükenene kadar zorlamak veya aniden bırakmak ivmeyi keser.",
        },
        "action": {
            "ru": "Замените рваный штурм на дозированный график с плановым восстановлением и обходом узких мест.",
            "en": "Swap all-out sprints for steady weekly pacing, planned recovery, and bottleneck redesign.",
            "es": "Sustituye los arrebatos por un ritmo sostenible y pausas programadas.",
            "pt": "Troque arrancadas bruscas por cadência semanal sustentável e pausas reais.",
            "fr": "Remplacez les coups de force par une cadence régulière avec vraie récupération.",
            "it": "Sostituisci gli strappi con un passo settimanale costante e recupero programmato.",
            "de": "Ersetze Kraftakte durch konstantes Wochen-Tempo und geplante Regeneration.",
            "ar": "استبدل الاندفاع المتقطع بوتيرة أسبوعية ثابتة مع راحة مجدولة.",
            "tr": "Ani yüklenmeleri planlı dinlenme ve sürdürülebilir haftalık tempoyla değiştir.",
        },
    },
    "mars_uranus": {
        "pairs": {("Mars", "Uranus"), ("Medium_Coeli", "Uranus")},
        "title": {
            "ru": "Доводить начатое до финиша",
            "en": "Finish the Last 20% of Projects",
            "es": "Cerrar el último 20 % de cada proyecto",
            "pt": "Concluir os últimos 20% dos projetos",
            "fr": "Finaliser les derniers 20 % des projets",
            "it": "Completare l’ultimo 20% dei progetti",
            "de": "Die letzten 20 % konsequent abschließen",
            "ar": "إتمام آخر 20% من المشاريع",
            "tr": "Projelerin Son %20’sini Tamamlamak",
        },
        "blocker": {
            "ru": "Блестящий быстрый старт и смена гипотез приводят к тому, что проекты бросаются на 80% готовности ради новой искры.",
            "en": "Explosive starts lose steam once novelty fades, leaving half-finished initiatives before payoff.",
            "es": "Arrancas con brillo pero pierdes interés cuando llega la rutina del cierre.",
            "pt": "Você inicia rápido e com brilho, mas troca de foco antes da entrega final.",
            "fr": "Les démarrages brillants s’essoufflent quand il faut boucler les finitions.",
            "it": "Partenze brillanti rischiano di fermarsi prima delle rifiniture finali.",
            "de": "Starke Starts verlieren Schwung, sobald die Routine der letzten Meter beginnt.",
            "ar": "البدايات السريعة المتألقة تفقد بريقها عند مرحلة التفاصيل النهائية قبل الحصاد.",
            "tr": "Parlak hızlı başlangıçlar, yenilik bitince son aşamada yarıda kalma riski taşır.",
        },
        "action": {
            "ru": "Закрепляйте рутинные последние 20% за чек-листом или напарником-операционистом до старта нового проекта.",
            "en": "Automate or pair with a finisher for the final 20% before opening any new initiative.",
            "es": "Apóyate en checklists o un perfil ejecutor para cerrar antes de abrir algo nuevo.",
            "pt": "Use checklists ou um parceiro executor para fechar entregas antes de iniciar outra.",
            "fr": "Appuyez-vous sur une checklist ou un profil organisateur pour boucler avant de relancer.",
            "it": "Usa checklist o un partner operativo per chiudere prima di aprire nuovi fronti.",
            "de": "Nutze Checklisten oder einen operativen Partner für den sauberen Abschluss.",
            "ar": "اعتمد قوائم التحقق أو شريكاً تنفيذياً لإنهاء المشروع قبل فتح مسار جديد.",
            "tr": "Yeni bir işe geçmeden önce son %20 için kontrol listesi veya operasyon ortağı kullan.",
        },
    },
    "sun_saturn": {
        "pairs": {("Sun", "Saturn"), ("Medium_Coeli", "Saturn")},
        "title": {
            "ru": "Внутренняя опора вместо ожидания одобрения",
            "en": "Self-Authorization & Pricing Confidence",
            "es": "Autoridad propia sin esperar permiso",
            "pt": "Autoridade própria sem esperar aval",
            "fr": "Légitimité intérieure sans attendre d’aval",
            "it": "Autorevolezza propria senza attendere permessi",
            "de": "Innere Autorität statt Warten auf Freigabe",
            "ar": "الثقة الذاتية وعدم انتظار التزكية",
            "tr": "Dış Onay Beklemeden Öz Yetki Kullanmak",
        },
        "blocker": {
            "ru": "Оглядка на строгих авторитетов и страх ошибки заставляют занижать статус и откладывать лидерство.",
            "en": "Seeking permission from senior gatekeepers and fearing harsh critique keep your fees and role capped.",
            "es": "Buscar aprobación externa y temer el juicio limita tu liderazgo y tus tarifas.",
            "pt": "Esperar aprovação de autoridades e temer falhas limita seu cargo e valor.",
            "fr": "Attendre la validation des figures d’autorité bride votre positionnement.",
            "it": "Cercare approvazione dall’alto frena autonomia e crescita economica.",
            "de": "Auf Anerkennung von Autoritäten zu warten deckelt deinen Status und dein Honorar.",
            "ar": "انتظار موافقة أصحاب السلطة والخوف من النقد يقيدان تقدمك القيادي.",
            "tr": "Üst otoritelerden onay beklemek ve hata korkusu liderliğini ve gelirini sınırlar.",
        },
        "action": {
            "ru": "Берите субъектную ответственность за результат и поднимайте чек по факту пользы, не дожидаясь разрешения.",
            "en": "Claim ownership of outcomes and raise rates based on measurable impact rather than permission.",
            "es": "Asume responsabilidad directa y ajusta tus honorarios al valor real que entregas.",
            "pt": "Assuma a autoria dos resultados e precifique pelo impacto real entregue.",
            "fr": "Prenez pleinement la main sur vos résultats et valorisez vos tarifs à leur juste mesure.",
            "it": "Rivendica la responsabilità dei risultati e aggiorna le tariffe al valore reale.",
            "de": "Übernimm volle Ergebnisverantwortung und passe Preise deinem realen Nutzen an.",
            "ar": "تحمّل مسؤولية النتائج مباشرة وارفع قيمتك وفق الأثر الحقيقي لعملك.",
            "tr": "Sonuçların sorumluluğunu doğrudan al ve ücretini ürettiğin gerçek değere göre artır.",
        },
    },
    "moon_saturn": {
        "pairs": {("Moon", "Saturn")},
        "title": {
            "ru": "Забота о ресурсе и эмоциональная открытость",
            "en": "Energy Hygiene & Asking for Support",
            "es": "Higiene emocional y pedir apoyo a tiempo",
            "pt": "Higiene emocional e pedir apoio cedo",
            "fr": "Préserver son énergie et demander du soutien",
            "it": "Cura dell’energia e chiedere supporto",
            "de": "Energieschutz & rechtzeitig Hilfe annehmen",
            "ar": "حماية الطاقة وطلب الدعم مبكراً",
            "tr": "Enerji Koruması ve Zamanında Destek İsteme",
        },
        "blocker": {
            "ru": "Привычка «держаться из последних сил» и не просить помощи приводит к тихому эмоциональному истощению.",
            "en": "Stoically carrying heavy loads in silence leads to quiet burnout before you ask for backup.",
            "es": "Soportar todo en silencio sin pedir ayuda acaba en desgaste crónico.",
            "pt": "Agüentar tudo em silêncio sem pedir ajuda leva à exaustão silenciosa.",
            "fr": "Tout porter sans rien montrer mène à une fatigue émotionnelle silencieuse.",
            "it": "Reggere tutto in silenzio senza chiedere aiuto porta a stanchezza cronica.",
            "de": "Alles klaglos allein zu tragen führt still in die Erschöpfung.",
            "ar": "تحمّل الأعباء بصمت دون طلب المساندة يؤدي إلى استنزاف عاطفي صامت.",
            "tr": "Her yükü sessizce tek başına taşımak zamanla içten içe tükenmeye yol açar.",
        },
        "action": {
            "ru": "Планируйте восстановление как рабочую задачу и просите поддержку команды до пика усталости.",
            "en": "Schedule rest like a client meeting and ask for support early rather than after depletion.",
            "es": "Agenda el descanso como una cita clave y pide apoyo antes de agotarte.",
            "pt": "Trate o descanso como compromisso fixo e peça apoio antes do cansaço.",
            "fr": "Planifiez votre repos comme un rendez-vous clé et déléguez tôt.",
            "it": "Pianifica il riposo in agenda e chiedi supporto prima di esaurire le riserve.",
            "de": "Plane Erholung wie einen Kundentermin und hole frühzeitig Unterstützung.",
            "ar": "جدول وقت الراحة كالتزام عمل أساسي واطلب المساندة قبل نفاد الطاقة.",
            "tr": "Dinlenmeyi iş toplantısı gibi planla ve tükenmeden önce destek iste.",
        },
    },
    "venus_saturn_pluto": {
        "pairs": {("Venus", "Saturn"), ("Venus", "Pluto")},
        "title": {
            "ru": "Адекватная самооценка и финансовая ценность",
            "en": "Fair Pricing & Separating Worth from Favors",
            "es": "Valoración justa y finanzas claras",
            "pt": "Precificação justa e valorização pessoal",
            "fr": "Juste valeur financière et estime de soi",
            "it": "Giusto valore economico e autostima",
            "de": "Faires Honorar & gesunder Selbstwert",
            "ar": "التسعير العادل وفصل العمل عن المجاملة",
            "tr": "Adil Fiyatlama ve Öz Değer Dengesi",
        },
        "blocker": {
            "ru": "Склонность обесценивать свой труд, работать «по дружбе» или соглашаться на невыгодные финансовые условия.",
            "en": "Undercharging out of loyalty, avoiding fee talks, or tying self-worth to tough financial terms.",
            "es": "Cobrar por debajo de tu valor o mezclar afecto personal con dinero profesional.",
            "pt": "Cobrar menos do que vale ou misturar simpatia pessoal com acordos financeiros.",
            "fr": "Sous-facturer par loyauté ou mélanger affects personnels et argent.",
            "it": "Sottostimare il proprio lavoro o mescolare simpatie personali e compensi.",
            "de": "Sich unter Wert zu verkaufen oder Sympathie mit Geschäftsbedingungen zu vermischen.",
            "ar": "بخس قيمة عملك أو خلط المجاملات الشخصية بالاتفاقات المالية.",
            "tr": "Emeğini ucuza satmak veya kişisel yakınlıkları ticari şartlarla karıştırmak.",
        },
        "action": {
            "ru": "Фиксируйте прайс и условия оплаты письменно до старта и отделяйте личную симпатию от деловых денег.",
            "en": "Put transparent pricing in writing upfront and keep personal goodwill separate from business margins.",
            "es": "Fija tarifas por escrito desde el inicio y separa amistad de presupuesto.",
            "pt": "Defina preços por escrito antes de começar e separe afeto de negócio.",
            "fr": "Formalisez vos tarifs par écrit dès le départ sans remises émotionnelles.",
            "it": "Fissa compensi chiari per iscritto fin dall’inizio separando legami e denaro.",
            "de": "Fixiere Preise schriftlich vorab und trenne Sympathie sauber vom Geschäft.",
            "ar": "ثبّت الأسعار والشروط كتابياً منذ البداية وافصل المجاملة عن العائد المالي.",
            "tr": "Ücret ve şartları baştan yazılı netleştir, kişisel sempatiyi iş bütçesinden ayır.",
        },
    },
    "sun_moon": {
        "pairs": {("Sun", "Moon")},
        "title": {
            "ru": "Синхронизировать амбиции с бытовым комфортом",
            "en": "Align Career Ambition with Daily Rhythm",
            "es": "Alinear ambición con bienestar diario",
            "pt": "Alinhar ambição com ritmo de vida",
            "fr": "Accorder ambition pro et confort quotidien",
            "it": "Allineare ambizione e benessere quotidiano",
            "de": "Karriereziele mit Alltagsrhythmus abstimmen",
            "ar": "مواءمة الطموح المهني مع الراحة اليومية",
            "tr": "Kariyer Hedefini Günlük Konforla Uyumlamak",
        },
        "blocker": {
            "ru": "Внутренний конфликт между тем, чего хочется достичь в обществе, и реальной потребностью нервной системы в покое.",
            "en": "Friction between outward career drive and your inner need for a calm, restorative daily environment.",
            "es": "Tensión entre tus metas públicas y lo que necesitas en tu día a día para recargar.",
            "pt": "Conflito entre a cobrança externa por metas e sua necessidade de paz diária.",
            "fr": "Tiraillé entre ambition extérieure et besoin de calme au quotidien.",
            "it": "Attrito tra spinta esterna al successo e bisogno quotidiano di quiete.",
            "de": "Spannung zwischen äußerem Ehrgeiz und dem Bedürfnis nach innerer Ruhe.",
            "ar": "تعارض بين طموحك الظاهري وحاجتك اليومية إلى بيئة هادئة متوازنة.",
            "tr": "Dışsal başarı hırsı ile günlük huzur ihtiyacın arasında içsel gerilim oluşur.",
        },
        "action": {
            "ru": "Выбирайте формат занятости, где график, среда и команда не ломают ваш базовый цикл сна и восстановления.",
            "en": "Design work hours and workspace boundaries that protect sleep and recovery alongside ambition.",
            "es": "Elige horarios y formatos que respeten tu descanso sin sacrificar metas.",
            "pt": "Escolha rotinas e ambientes que protejam seu sono e sua energia diária.",
            "fr": "Choisissez un cadre de travail qui protège votre rythme de récupération.",
            "it": "Scegli ritmi e ambienti di lavoro che tutelino recupero e stabilità.",
            "de": "Wähle ein Arbeitsmodell, das ambitionierte Ziele und verlässliche Erholung vereint.",
            "ar": "اختر نمط عمل يحمي ساعات راحتك واستقرارك النفسي بالتوازي مع طموحك.",
            "tr": "Hem hedeflerini besleyen hem de dinlenme düzenini koruyan bir çalışma modeli seç.",
        },
    },
}

_ELEMENT_DEFICIT_LESSONS: Dict[str, Dict[str, Dict[str, str]]] = {
    "earth": {
        "title": {
            "ru": "Прикладной расчёт и финансовая опора",
            "en": "Practical Execution & Financial Tracking",
            "es": "Cálculo práctico y base financiera",
            "pt": "Execução prática e controle financeiro",
            "fr": "Concrétisation pratique et suivi financier",
            "it": "Concretezza pratica e gestione economica",
            "de": "Praxistauglichkeit & Finanzkontrolle",
            "ar": "التنفيذ العملي وضبط الموارد المالية",
            "tr": "Pratik Uygulama ve Finansal Takip",
        },
        "blocker": {
            "ru": "Идеи легко рождаются, но провисает рутина смет, сроков и доведения задумки до осязаемых денег.",
            "en": "Strong ideas float without grounded budgets, timelines, or repeatable operational follow-through.",
            "es": "Sobran ideas pero falta aterrizaje en presupuestos, plazos y entrega tangible.",
            "pt": "Boas ideias perdem força na falta de orçamento, prazo e execução contínua.",
            "fr": "Les bonnes idées manquent d’ancrage budgétaire et de suivi opérationnel.",
            "it": "Le idee brillano ma manca messa a terra con tempi, conti e risultati concreti.",
            "de": "Gute Ideen verlieren ohne Budgetplan, Termine und greifbare Umsetzung an Kraft.",
            "ar": "تولد الأفكار بسرعة لكن ينقصها التخطيط المالي والالتزام بجدول التنفيذ الملموس.",
            "tr": "Fikirler güçlü olsa da bütçe, takvim ve somut sonuca bağlama kısmı zayıf kalabilir.",
        },
        "action": {
            "ru": "Внедрите еженедельный учёт цифр, дедлайнов и «приземляйте» каждую идею в 1 измеримый шаг.",
            "en": "Track core metrics weekly and pair every new concept with one tangible deadline and price tag.",
            "es": "Revisa métricas cada semana y baja cada idea a un plazo y precio concretos.",
            "pt": "Acompanhe métricas semanais e dê prazo e preço real a cada iniciativa.",
            "fr": "Suivez vos chiffres chaque semaine et fixez une échéance tangible par projet.",
            "it": "Monitora i numeri ogni settimana e abbina ogni idea a una scadenza concreta.",
            "de": "Prüfe Zahlen wöchentlich und gib jeder Idee ein konkretes Datum und Preisschild.",
            "ar": "تابع الأرقام أسبوعياً واربط كل فكرة بموعد تسليم وقيمة مالية محددة.",
            "tr": "Haftalık metrik takibi kur ve her fikri tek bir somut tarih ve fiyatla eşleştir.",
        },
    },
    "air": {
        "title": {
            "ru": "Системная логика и деловой нетворкинг",
            "en": "Systems Logic & Strategic Networking",
            "es": "Lógica sistémica y networking activo",
            "pt": "Lógica sistêmica e networking ativo",
            "fr": "Logique systémique et réseau actif",
            "it": "Logica sistemica e networking mirato",
            "de": "Systemlogik & gezieltes Networking",
            "ar": "المنطق المنهجي وبناء شبكة العلاقات",
            "tr": "Sistemik Mantık ve Stratejik İletişim Ağı",
        },
        "blocker": {
            "ru": "Нехватка лёгкости в связях, переговорах и упаковке сложных процессов в простую, понятную рынку схему.",
            "en": "Relying purely on solo depth without communicating clearly or building cross-industry alliances slows scale.",
            "es": "Trabajar en solitario sin tejer alianzas ni comunicar tus ideas en claro limita tu alcance.",
            "pt": "Focar só na entrega isolada sem comunicar ou criar conexões limita seu alcance.",
            "fr": "Travailler en vase clos sans structurer le discours ni activer votre réseau freine l’essor.",
            "it": "Lavorare in isolamento senza comunicare in modo chiaro e fare rete frena la crescita.",
            "de": "Zu starkes Einzelkämpfertum ohne klare Kommunikation und Netzwerke bremst Skalierung.",
            "ar": "العمل منفرداً دون تسويق أفكارك بوضوح أو بناء تحالفات يبطئ توسعك.",
            "tr": "Yalnız derinleşip fikirleri sadeleştirmemek ve ağ kurmamak büyümeyi yavaşlatır.",
        },
        "action": {
            "ru": "Регулярно обновляйте деловые контакты, фиксируйте знания в схемах и учитесь кратко питчить свою ценность.",
            "en": "Maintain weekly outreach, map workflows visually, and practice a crisp 30-second value pitch.",
            "es": "Haz contactos semanales, documenta procesos en esquemas y afina tu pitch breve.",
            "pt": "Ative conexões semanais, organize processos em fluxos e treine um pitch claro.",
            "fr": "Activez votre réseau chaque semaine et résumez votre valeur en 30 secondes.",
            "it": "Coltiva contatti ogni settimana e allena una presentazione chiara in 30 secondi.",
            "de": "Pflege wöchentlich Kontakte und trainiere einen klaren 30-Sekunden-Pitch.",
            "ar": "وسّع علاقاتك أسبوعياً ووثّق أفكارك في مخططات واضحة وسريعة العرض.",
            "tr": "Haftalık yeni bağlantılar kur, iş akışlarını şemalaştır ve 30 saniyelik net özet çalış.",
        },
    },
    "fire": {
        "title": {
            "ru": "Смелая инициатива и быстрый тест гипотез",
            "en": "Bold Initiative & Rapid Experimentation",
            "es": "Iniciativa valiente y testeo rápido",
            "pt": "Iniciativa ousada e testes rápidos",
            "fr": "Initiative audacieuse et tests rapides",
            "it": "Iniziativa coraggiosa e test rapidi",
            "de": "Mutige Initiative & schnelle Tests",
            "ar": "المبادرة الجريئة واختبار الفرضيات سريعاً",
            "tr": "Cesur İnisiyatif ve Hızlı Deneme",
        },
        "blocker": {
            "ru": "Долгое взвешивание рисков и нехватка пробивного импульса отдают лучшие места более шумным конкурентам.",
            "en": "Over-preparing quietly while holding back bold pitches lets louder peers capture early momentum.",
            "es": "Prepararte en silencio demasiado tiempo cede espacio a competidores más visibles.",
            "pt": "Planejar demais em silêncio deixa oportunidades para quem age primeiro.",
            "fr": "Trop préparer dans l’ombre laisse la place à des profils plus visibles.",
            "it": "Pianificare troppo in silenzio lascia spazio a concorrenti più visibili.",
            "de": "Zu langes Abwarten im Hintergrund überlässt Sichtbarkeit anderen.",
            "ar": "التأني المفرط وتأجيل المبادرة يمنحان الأفضلية لمنافسين أسرع في الظهور.",
            "tr": "Sessizce aşırı hazırlanmak görünür fırsatları daha hızlı adım atanlara bırakır.",
        },
        "action": {
            "ru": "Прокачивайте самопрезентацию и запускайте небольшие пилоты на рынок за 7 дней вместо месяцев подготовки.",
            "en": "Launch small visible pilots within 7 days and step forward proactively in public discussions.",
            "es": "Lanza pilotos pequeños en 7 días y gana visibilidad mostrando tu criterio.",
            "pt": "Lance pilotos curtos em 7 dias e assuma protagonismo em apresentações.",
            "fr": "Testez des pilotes rapides en 7 jours et prenez la parole plus visiblement.",
            "it": "Avvia piccoli test in 7 giorni e prendi spazio nelle presentazioni chiave.",
            "de": "Starte kleine Piloten in 7 Tagen und zeige dich sichtbar mit eigenen Vorschlägen.",
            "ar": "أطلق تجارب عملية صغيرة خلال أسبوع وشارك بفعالية في الواجهة المهنية.",
            "tr": "Aylarca beklemek yerine 7 günde küçük pilotlar başlat ve kendini görünür kıl.",
        },
    },
    "water": {
        "title": {
            "ru": "Эмоциональный интеллект и чутьё к людям",
            "en": "Emotional Intelligence & Client Empathy",
            "es": "Inteligencia emocional y lectura humana",
            "pt": "Inteligência emocional e leitura de pessoas",
            "fr": "Intelligence émotionnelle et écoute fine",
            "it": "Intelligenza emotiva e ascolto empatico",
            "de": "Emotionale Intelligenz & Kundenempathie",
            "ar": "الذكاء العاطفي وفهم دوافع الآخرين",
            "tr": "Duygusal Zeka ve İnsan Okuma Becerisi",
        },
        "blocker": {
            "ru": "Сухой упор на логику и правила без считывания скрытых мотивов людей снижает доверие в переговорах.",
            "en": "Over-relying on dry logic while missing unspoken team or client emotions lowers trust.",
            "es": "Apoyarte solo en datos fríos sin leer emociones ocultas resta conexión y acuerdos.",
            "pt": "Focar só em lógica fria sem sentir o clima do outro reduz confiança nas negociações.",
            "fr": "Ne miser que sur la logique froide sans capter les non-dits réduit l’adhésion.",
            "it": "Puntare solo sulla logica fredda trascurando i bisogni non detti riduce fiducia.",
            "de": "Reine Sachlogik ohne Gespür für Zwischentöne erschwert Vertrauen im Team.",
            "ar": "الاعتماد على المنطق الجاف دون قراءة المشاعر والدوافع غير المعلنة يضعف الثقة.",
            "tr": "Sadece kuru mantığa odaklanıp söylenmeyen duyguları kaçırmak güveni azaltır.",
        },
        "action": {
            "ru": "Тренируйте активное слушание, задавайте вопросы о боли клиента и учитывайте атмосферу в команде.",
            "en": "Practice active listening, ask about underlying needs before pitching, and read team morale.",
            "es": "Practica escucha activa y pregunta por la necesidad real antes de proponer.",
            "pt": "Pratique escuta ativa e pergunte sobre as dores reais antes de ofertar.",
            "fr": "Pratiquez l’écoute active et explorez le besoin émotionnel avant de conclure.",
            "it": "Allena l’ascolto attivo e indaga i bisogni reali prima di proporre soluzioni.",
            "de": "Übe aktives Zuhören und erfrage echte Bedürfnisse vor jedem Angebot.",
            "ar": "مارس الاستماع العميق واسأل عن الاحتياج الحقيقي للعميل قبل تقديم العرض.",
            "tr": "Aktif dinlemeyi geliştir, teklif sunmadan önce müşterinin gerçek ihtiyacını sor.",
        },
    },
}

_SATURN_HOUSE_LESSONS: Dict[int, Dict[str, str]] = {
    1: {
        "ru": "Выстроить личный бренд, осанку лидера и умение уверенно заявлять о себе с первых минут контакта.",
        "en": "Build unmistakable personal authority, composure under scrutiny, and clear self-positioning.",
        "es": "Construir autoridad personal serena y presencia firme desde el primer contacto.",
        "pt": "Construir autoridade pessoal sólida e presença firme em qualquer mesa.",
        "fr": "Bâtir une autorité personnelle posée et un positionnement clair.",
        "it": "Costruire autorevolezza personale e presenza solida fin dal primo impatto.",
        "de": "Klare persönliche Autorität und souveräne Präsenz aufbauen.",
        "ar": "بناء حضور شخصي رصين وهوية مهنية واثقة.",
        "tr": "İlk temastan itibaren net kişisel otorite ve sağlam duruş inşa etmek.",
    },
    2: {
        "ru": "Создать финансовую подушку, собственную методологию ценообразования и монетизируемый актив.",
        "en": "Establish resilient cash reserves, disciplined pricing, and repeatable revenue assets.",
        "es": "Consolidar reserva financiera, precios claros y activos propios.",
        "pt": "Construir reserva financeira, precificação madura e ativos próprios.",
        "fr": "Bâtir des réserves solides, des tarifs justes et des actifs durables.",
        "it": "Costruire riserve solide, prezzi chiari e asset duraturi.",
        "de": "Solide Finanzreserven, klare Preise und tragfähige eigene Assets aufbauen.",
        "ar": "بناء احتياطي مالي وأصول مستدامة وتسعير منضبط.",
        "tr": "Sağlam finansal rezerv, net fiyatlama ve tekrar gelir getiren varlık kurmak.",
    },
    3: {
        "ru": "Превратить речь, документацию и аналитику в отточенный инструмент влияния без лишней воды.",
        "en": "Sharpen writing, documentation, and structured communication into a crisp daily advantage.",
        "es": "Convertir escritura, datos y comunicación en una herramienta precisa.",
        "pt": "Transformar escrita, dados e comunicação clara em vantagem competitiva.",
        "fr": "Faire de l’écrit, des données et de la synthèse un levier décisif.",
        "it": "Trasformare scrittura, analisi e chiarezza comunicativa in un punto di forza.",
        "de": "Präzise Kommunikation, Dokumentation und Struktur zum Markenzeichen machen.",
        "ar": "تحويل الكتابة والتوثيق والتحليل إلى أداة تأثير دقيقة.",
        "tr": "Yazı, dokümantasyon ve yapılandırılmış iletişimi keskin bir güce dönüştürmek.",
    },
    4: {
        "ru": "Навести порядок в фундаменте: собственное жильё/офис, опора в семье и долгосрочная база бизнеса.",
        "en": "Anchor your base—workspace stability, family boundaries, and long-horizon foundations.",
        "es": "Consolidar tu base física, límites familiares y cimientos a largo plazo.",
        "pt": "Fortalecer sua base doméstica, espaço de trabalho e estrutura de longo prazo.",
        "fr": "Consolider votre base de vie, votre cadre de travail et vos fondations durables.",
        "it": "Consolidare base abitativa, stabilità interna e fondamenta durature.",
        "de": "Das eigene Fundament aus stabilem Umfeld und langfristiger Basis sichern.",
        "ar": "ترسيخ الاستقرار الأسري ومقر العمل وبناء أساس طويل الأمد.",
        "tr": "Ev/ofis düzenini, aile sınırlarını ve uzun vadeli temelini sağlamlaştırmak.",
    },
    5: {
        "ru": "Относиться к авторству и продукту как к системному ремеслу: регулярный выпуск проектов вместо ожидания музы.",
        "en": "Treat creative leadership as a disciplined craft—ship original projects on schedule rather than waiting for mood.",
        "es": "Tratar la creación propia con disciplina regular en vez de esperar inspiración.",
        "pt": "Tratar projetos autorais com constância profissional e entregas periódicas.",
        "fr": "Traiter la création et le produit avec une discipline régulière et exigeante.",
        "it": "Trattare autorialità e progetto con metodo costante anziché attendere l’ispirazione.",
        "de": "Eigene Projekte mit verlässlicher Regelmäßigkeit statt Warten auf Inspiration führen.",
        "ar": "تحويل الإبداع والمنتجات الخاصة إلى التزام منتظم يتجاوز تقلب المزاج.",
        "tr": "Özgün üretimi ilham beklemek yerine düzenli bir ustalık disiplinine oturtmak.",
    },
    6: {
        "ru": "Выстроить гигиену процессов, регламенты и заботу о здоровье — ваш рост держится на надёжной системе.",
        "en": "Master operational SOPs, quality QA, and physical stamina—scale grows out of clean daily systems.",
        "es": "Dominar procesos diarios, calidad técnica y cuidado físico sostenible.",
        "pt": "Dominar rotinas, padrões de qualidade e saúde física sustentável.",
        "fr": "Maîtriser vos processus qualité et votre hygiène de vie professionnelle.",
        "it": "Padroneggiare processi operativi, qualità e tenuta fisica quotidiana.",
        "de": "Saubere Prozesse, Qualitätsstandards und körperliche Belastbarkeit meistern.",
        "ar": "إتقان إجراءات العمل ومعايير الجودة والعناية بالصحة اليومية.",
        "tr": "Günlük süreç standartlarını, kalite disiplinini ve beden sağlığını yönetmek.",
    },
    7: {
        "ru": "Отбирать зрелых партнёров, прописывать контракты на берегу и не тащить чужие обязательства.",
        "en": "Choose accountable partners, put clear contracts upfront, and avoid carrying another person's role.",
        "es": "Elegir socios maduros y blindar acuerdos desde el inicio.",
        "pt": "Selecionar parceiros maduros e formalizar responsabilidades antes de começar.",
        "fr": "Choisir des partenaires fiables et cadrer les engagements par contrat.",
        "it": "Selezionare partner affidabili e definire patti chiari prima di partire.",
        "de": "Verlässliche Partner wählen und Verträge von Beginn an sauber aufsetzen.",
        "ar": "اختيار شركاء ناضجين وتوثيق العقود بوضوح منذ البداية.",
        "tr": "Sorumluluk sahibi ortaklar seçmek ve sözleşmeleri baştan netleştirmek.",
    },
    8: {
        "ru": "Освоить управление крупными рисками, налогами, инвестициями и сохранять хладнокровие в кризисах.",
        "en": "Master risk governance, capital structure, taxes, and calm judgment during high-stakes shifts.",
        "es": "Dominar gestión de riesgos, impuestos y serenidad en momentos críticos.",
        "pt": "Dominar gestão de riscos, finanças complexas e calma em crises.",
        "fr": "Maîtriser la gestion des risques, du capital et le sang-froid en crise.",
        "it": "Padroneggiare gestione del rischio, capitali e lucidità nelle crisi.",
        "de": "Risikosteuerung, Kapitalfragen und kühlen Kopf in Krisen beherrschen.",
        "ar": "إتقان إدارة المخاطر ورأس المال والهدوء في الأزمات.",
        "tr": "Risk yönetimini, sermaye yapısını ve kriz anlarında soğukkanlılığı ustalaştırmak.",
    },
    9: {
        "ru": "Превратить экспертизу в признанный авторитет: публикации, преподавание, международные стандарты.",
        "en": "Turn deep expertise into recognized authority via publishing, international standards, or mentoring.",
        "es": "Convertir tu conocimiento en autoridad mediante enseñanza o estándares globales.",
        "pt": "Transformar domínio técnico em autoridade por ensino, publicações e escala global.",
        "fr": "Transformer votre expertise en référence via transmission, publication et ouverture.",
        "it": "Trasformare la competenza in autorevolezza tramite formazione o respiro estero.",
        "de": "Tiefe Fachkenntnis durch Lehre, Publikationen oder Internationalität zur Autorität machen.",
        "ar": "تحويل الخبرة العميقة إلى مرجعية معترف بها عبر التعليم أو المعايير الدولية.",
        "tr": "Derin uzmanlığı yayın, mentorluk ve uluslararası standartlarla otoriteye çevirmek.",
    },
    10: {
        "ru": "Принять публичную роль и долгосрочную стратегию репутации — вершина открывается через зрелую ответственность.",
        "en": "Embrace visible executive leadership and long-term reputation stewardship.",
        "es": "Asumir liderazgo visible y construir reputación sólida paso a paso.",
        "pt": "Assumir liderança visível e cuidar da reputação de longo prazo.",
        "fr": "Assumer un leadership visible et bâtir une réputation irréprochable.",
        "it": "Assumere una leadership visibile costruendo reputazione duratura.",
        "de": "Sichtbare Führungsverantwortung und langfristigen Ruf konsequent aufbauen.",
        "ar": "تقبّل الدور القيادي الظاهر وبناء السمعة المهنية طويلة الأمد.",
        "tr": "Görünür liderlik sorumluluğunu almak ve uzun vadeli itibarı yönetmek.",
    },
    11: {
        "ru": "Строить сильные профессиональные сообщества и масштабируемые продукты вместо одиночного ремесла.",
        "en": "Build vetted networks, advisory circles, and scalable platforms beyond solo effort.",
        "es": "Construir comunidades profesionales y sistemas escalables en red.",
        "pt": "Construir comunidades sólidas e plataformas escaláveis em rede.",
        "fr": "Bâtir des réseaux fiables et des projets collectifs à fort levier.",
        "it": "Costruire reti professionali solide e piattaforme scalabili.",
        "de": "Tragfähige Netzwerke, Teams und skalierbare Plattformen aufbauen.",
        "ar": "بناء مجتمعات مهنية قوية ومنصات قابلة للتوسع.",
        "tr": "Tek başına çaba yerine güçlü profesyonel topluluklar ve ölçeklenebilir yapılar kurmak.",
    },
    12: {
        "ru": "Развивать глубокую аналитику и внутреннюю тишину, защищая фокус от информационного шума.",
        "en": "Protect deep research time and quiet focus away from constant public noise.",
        "es": "Proteger espacios de investigación profunda lejos del ruido constante.",
        "pt": "Proteger tempo de pesquisa profunda e foco longe do ruído externo.",
        "fr": "Protéger vos plages de recherche en profondeur loin du bruit.",
        "it": "Tutelare spazi di ricerca profonda e concentrazione silenziosa.",
        "de": "Tiefe Analysephasen und ruhige Fokuszeit konsequent vor Reizüberflutung schützen.",
        "ar": "حماية أوقات البحث العميق والتركيز الهادئ بعيداً عن الضجيج.",
        "tr": "Derin araştırma ve sakin odak zamanlarını sürekli gürültüden korumak.",
    },
}

_SATURN_LESSON_TITLE: Dict[str, str] = {
    "ru": "Точка сборки и зрелого мастерства",
    "en": "Core Mastery & Long-Term Anchor",
    "es": "Maestría madura y ancla de largo plazo",
    "pt": "Maestria madura e âncora de longo prazo",
    "fr": "Maîtrise durable et point d’ancrage",
    "it": "Maestria matura e ancora di crescita",
    "de": "Reife Meisterschaft & langfristiger Anker",
    "ar": "نقطة الإتقان والرسوخ طويل الأمد",
    "tr": "Olgun Ustalık ve Uzun Vadeli Çapa",
}

_SATURN_BLOCKER_NOTE: Dict[str, str] = {
    "ru": "Рост на следующий этаж требует не быстрого лайфхака, а системного укрепления этой зоны шаг за шагом.",
    "en": "Breaking into the next tier depends on steady structural discipline in this exact arena rather than quick shortcuts.",
    "es": "El salto de nivel exige disciplina estructural constante en esta área concreta.",
    "pt": "O salto de patamar depende de consistência estrutural nesta área específica.",
    "fr": "Le passage au palier supérieur demande une consolidation patiente de ce domaine précis.",
    "it": "Il salto di livello richiede consolidamento costante proprio in quest’area.",
    "de": "Der Aufstieg auf die nächste Stufe erfordert genau hier verlässlichen Strukturaufbau.",
    "ar": "يتطلب الانتقال للمستوى التالي ترسيخاً منهجياً صبوراً في هذا المحور تحديداً.",
    "tr": "Bir üst kata çıkmak kısa yollardan çok bu alanda istikrarlı yapı kurmayı gerektirir.",
}

_DEFICIT_PREFIX: Dict[str, str] = {
    "ru": "Дефицит",
    "en": "Low",
    "es": "Déficit de",
    "pt": "Baixo",
    "fr": "Déficit",
    "it": "Carenza",
    "de": "Wenig",
    "ar": "نقص",
    "tr": "Düşük",
}

_HOUSE_LABEL: Dict[str, str] = {
    "ru": "{h}-й дом",
    "en": "House {h}",
    "es": "Casa {h}",
    "pt": "Casa {h}",
    "fr": "Maison {h}",
    "it": "Casa {h}",
    "de": "{h}. Haus",
    "ar": "البيت {h}",
    "tr": "{h}. Ev",
}


def _pick(i18n_map: Dict[str, str], lang: str) -> str:
    return i18n_map.get(lang) or i18n_map.get("en") or ""


def extract_career_blockers(
    sig: Dict[str, Any],
    lang: str,
    planet_labels: Dict[str, Dict[str, str]],
    sign_labels: Dict[str, Dict[str, str]],
    aspect_labels: Dict[str, Dict[str, str]],
    element_labels: Dict[str, Dict[str, str]],
) -> List[Dict[str, str]]:
    """Deterministic detector of 2-3 chart blockers & actionable growth lessons (0 LLM)."""
    clean_lang = lang if lang in ("ru", "en", "es", "pt", "fr", "it", "de", "ar", "tr") else "en"
    lessons: List[Dict[str, str]] = []
    used_ids: set[str] = set()

    has_time = bool(sig.get("has_birth_time"))
    voc = sig.get("vocation") or {}
    all_aspects = sig.get("all_aspects") or []
    pmap = sig.get("planet_map") or {}

    # 1. Hard aspects (Square / Opposition, orb <= 5.0 deg) sorted by tightness
    hard_candidates: List[Tuple[float, str, Dict[str, Any]]] = []
    for asp in all_aspects:
        atype = str(asp.get("aspect") or "").lower()
        orb = float(asp.get("orb") or 99.0)
        if atype not in ("square", "opposition") or orb > 5.0:
            continue
        p1, p2 = str(asp.get("p1") or ""), str(asp.get("p2") or "")
        if not has_time and ("Ascendant" in (p1, p2) or "Medium_Coeli" in (p1, p2)):
            continue
        pair = {p1, p2}
        for key, cfg in _ASPECT_BLOCKERS.items():
            for pat in cfg["pairs"]:
                if set(pat) == pair:
                    hard_candidates.append((orb, key, asp))
                    break

    hard_candidates.sort(key=lambda x: x[0])
    for orb, key, asp in hard_candidates:
        if key in used_ids or len(lessons) >= 2:
            continue
        cfg = _ASPECT_BLOCKERS[key]
        p1_lbl = _pick(planet_labels.get(asp["p1"], {}), clean_lang) or asp["p1"]
        p2_lbl = _pick(planet_labels.get(asp["p2"], {}), clean_lang) or asp["p2"]
        sym = "□" if str(asp.get("aspect")).lower() == "square" else "☍"
        lessons.append({
            "id": key,
            "kind": "aspect",
            "source_badge": f"{p1_lbl} {sym} {p2_lbl} · {orb:.1f}°",
            "title": _pick(cfg["title"], clean_lang),
            "blocker": _pick(cfg["blocker"], clean_lang),
            "action": _pick(cfg["action"], clean_lang),
        })
        used_ids.add(key)

    # 2. Element deficits (< 10%)
    elem_shares = sig.get("elem_shares") or {}
    sorted_elems = sorted(elem_shares.items(), key=lambda kv: float(kv[1]))
    for el, share in sorted_elems:
        if len(lessons) >= 3:
            break
        if float(share) < 0.10 and el in _ELEMENT_DEFICIT_LESSONS:
            lid = f"elem_{el}"
            if lid in used_ids:
                continue
            ecfg = _ELEMENT_DEFICIT_LESSONS[el]
            el_lbl = _pick(element_labels.get(el, {}), clean_lang) or el
            pref = _DEFICIT_PREFIX.get(clean_lang, _DEFICIT_PREFIX["en"])
            pct = int(round(float(share) * 100))
            lessons.append({
                "id": lid,
                "kind": "element_deficit",
                "source_badge": f"{pref}: {el_lbl} · {pct}%",
                "title": _pick(ecfg["title"], clean_lang),
                "blocker": _pick(ecfg["blocker"], clean_lang),
                "action": _pick(ecfg["action"], clean_lang),
            })
            used_ids.add(lid)

    # 3. Saturn placement anchor lesson (added if < 2 aspect blockers or < 3 total lessons)
    sat = pmap.get("Saturn")
    if sat and len(lessons) < 3:
        sat_sign = str(sat.get("sign") or "Cap")
        sat_h = int(sat.get("house") or 10) if has_time else 10
        sat_lbl = _pick(planet_labels.get("Saturn", {}), clean_lang) or "Saturn"
        sign_lbl = _pick(sign_labels.get(sat_sign, {}), clean_lang) or sat_sign
        if has_time:
            h_lbl = _HOUSE_LABEL.get(clean_lang, _HOUSE_LABEL["en"]).format(h=sat_h)
            badge = f"{sat_lbl}: {sign_lbl} · {h_lbl}"
            action_txt = _pick(_SATURN_HOUSE_LESSONS.get(sat_h, _SATURN_HOUSE_LESSONS[10]), clean_lang)
        else:
            # Map cosmogram sign to natural house archetype (1..12)
            sign_to_h = {
                "Ari": 1, "Tau": 2, "Gem": 3, "Can": 4, "Leo": 5, "Vir": 6,
                "Lib": 7, "Sco": 8, "Sag": 9, "Cap": 10, "Aqu": 11, "Pis": 12,
            }
            badge = f"{sat_lbl}: {sign_lbl}"
            action_txt = _pick(_SATURN_HOUSE_LESSONS.get(sign_to_h.get(sat_sign, 10), _SATURN_HOUSE_LESSONS[10]), clean_lang)
        lessons.append({
            "id": f"saturn_{sat_sign.lower()}_{sat_h if has_time else 'cosmo'}",
            "kind": "saturn",
            "source_badge": badge,
            "title": _pick(_SATURN_LESSON_TITLE, clean_lang),
            "blocker": _pick(_SATURN_BLOCKER_NOTE, clean_lang),
            "action": action_txt,
        })

    return lessons[:3]
