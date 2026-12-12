"""Fichas auditadas del directorio. Cada una lleva su auditoría: fecha, fuentes y qué se confirmó.

Regla: una ficha solo entra con `complete: True` si su web oficial confirma el lugar, un contacto público y, en un
one loft, los costos de la temporada. Lo que el organizador no publica se deja vacío: no se estima nada. Las
incompletas se cargan «en auditoría» (no se ven) con la nota de lo que falta, para terminarlas en el panel.

Solo se usan webs que dejan leerlas (robots.txt). Las que no lo permiten se cargan a mano desde el panel, leyendo
la página en el navegador, o cuando el organizador responde.

Para cargar: python manage.py cargar_directorio (lo hace deploy.sh en cada despliegue).
El registro de cada revisión, en docs/directorio/auditorias.md.
"""
AUDITED = "2026-12-11"
AUDITED_2 = "2026-12-12"  # segunda tanda: páginas de reglas y contacto, además de la portada

LISTINGS = [
    {
        "kind": "one_loft",
        "slug": "victoria-falls-world-challenge",
        "name": "Victoria Falls World Challenge Pigeon Race",
        "country": "ZW", "region": "Matabeleland North", "city": "Victoria Falls",
        "season": 2027,
        "website": "https://www.victoriafallswcpr.com/",
        "results_url": "https://www.victoriafallswcpr.com/results.php?opt=1",
        "rules_url": "https://www.victoriafallswcpr.com/terms.php",
        "public_email": "admin@victoriafallswcpr.com",
        "contact_email": "admin@victoriafallswcpr.com", "language": "en",
        "currency": "USD", "perch_fee": 80, "activation_fee": 600,
        "prize_total": 1000000,
        "intake_from": "2026-09-01", "intake_to": "2026-11-30", "replacements_until": "2026-11-30",
        "summary_es": "Derby one loft internacional en Zimbabue, abierto a palomeros de cualquier país. Las palomas "
                      "se envían a través del agente de cada país y pasan cuarentena antes de entrar al palomar.",
        "summary_en": "International one loft race in Zimbabwe, open to fanciers from any country. Birds are sent "
                      "through each country's agent and go through quarantine before entering the loft.",
        "fees_note_es": "La percha (US$80) se paga por cada paloma enviada. Hay que activar al menos una paloma "
                        "(US$600); las demás quedan de reserva y se activan pagando otros US$600, o solas si la "
                        "activada no marca en la carrera de activación. Después de esa carrera hay 7 días para "
                        "activar reservas. Super Ace: US$60 por paloma, antes del hot spot 3.",
        "fees_note_en": "The perch fee (US$80) is paid for every bird sent. At least one bird must be activated "
                        "(US$600); the rest stay as reserves and are activated by paying another US$600, or "
                        "automatically if the activated bird fails to clock in the activation race. After that race "
                        "there are 7 days to activate reserves. Super Ace: US$60 per bird, before Hotspot 3.",
        "prize_note_es": "Serie 2027: final US$573,800 (300 premios); 8 hot spots de US$40,200 cada uno; Super Ace "
                         "US$65,000; Grand Average US$30,000; Elite US$9,000 y Knock Out US$600. La web no dice si "
                         "los premios están garantizados.",
        "prize_note_en": "2027 series: final US$573,800 (300 prizes); 8 hotspots of US$40,200 each; Super Ace "
                         "US$65,000; Grand Average US$30,000; Elite US$9,000 and Knock Out US$600. The website does "
                         "not say whether prizes are guaranteed.",
        "rules_es": "Anillas de 2026 y 2027. Vacunas de paramixovirus y rotavirus a los 21-24 días, viruela 10 días "
                    "después y refuerzo de rotavirus 10 días más tarde. Lo ideal es enviar el pichón con unos 60 días. "
                    "Tras la temporada la organización subasta las palomas que elige y quien activó la paloma recibe "
                    "el 50 % neto.",
        "rules_en": "2026 and 2027 rings. Paramyxovirus and rotavirus vaccines at 21-24 days, pigeon pox 10 days "
                    "later and a rotavirus booster 10 days after that. Birds should ideally be about 60 days old when "
                    "sent. After the season the race sells selected birds and the activator receives 50% of the net "
                    "proceeds.",
        "events": [
            {"kind": "intake", "date": "2026-09-01", "date_to": "2026-11-30"},
            {"kind": "final", "date": "2027-07-02", "distance_km": 600},
        ],
        "audit": {
            "date": AUDITED, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": True, "contact_ok": True,
            "sources": [
                "https://www.victoriafallswcpr.com/",
                "https://www.victoriafallswcpr.com/terms.php",
                "https://www.victoriafallswcpr.com/competitions.php",
                "https://www.victoriafallswcpr.com/news.php?id=639",
            ],
            "notes": "Serie 2027. La portada dice que se corre en Zimbabue; la ciudad no aparece en una dirección "
                     "postal, sale del nombre de la carrera y de sus noticias («birds still at Victoria Falls»). "
                     "No publica capacidad, teléfono ni las fechas de los hot spots. No dice si los premios están "
                     "garantizados: se deja sin indicar. Las palomas entran por agentes de cada país."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "california-challenge-race",
        "name": "California Challenge Race",
        "country": "US", "region": "CA", "city": "Maricopa",
        "address": "PO Box 263", "postal_code": "93252",
        "season": 2027,
        "website": "https://californiachallengerace.com/",
        "public_email": "kujowheatley55@gmail.com", "public_phone": "+1 661 289 2623",
        "manager": "Roger Wheatley",
        "contact_email": "kujowheatley55@gmail.com", "language": "en",
        "currency": "USD", "perch_fee": 125, "activation_fee": 250, "prize_basis": "entries",
        "intake_from": "2027-02-15", "intake_to": "2027-05-15",
        "clocking": "Benzing Live / Benzing M2",
        "summary_es": "Derby one loft de tres carreras en Maricopa, California, para palomeros de Norteamérica. Las "
                      "palomas que vuelven de la última carrera pueden correr una carrera de yearlings en 2028.",
        "summary_en": "Three-race one loft race in Maricopa, California, for North American fanciers. Birds that "
                      "return from the last race can fly a yearling race in 2028.",
        "fees_note_es": "La percha depende de cuántas palomas envíes: 1 paloma $125, 3 palomas $225, 6 palomas $400 "
                        "y 10 palomas $500. No se devuelve. La activación ($250 por paloma) se paga en los 7 días "
                        "siguientes al entrenamiento de 100 millas. Inscripción opcional por color (AOC, blue bar, "
                        "blue check): $60 por paloma y categoría.",
        "fees_note_en": "The perch fee depends on how many birds you send: 1 bird $125, 3 birds $225, 6 birds $400 "
                        "and 10 birds $500. It is non-refundable. Activation ($250 per bird) is due within 7 days "
                        "after the 100-mile toss. Optional color entry (AOC, blue bar, blue check): $60 per bird "
                        "per category.",
        "prize_note_es": "No hay un total garantizado: los premios se calculan con las inscripciones pagadas, por "
                         "orden de llegada, menos un 12 % de administración. En la tabla que publica para la tercera "
                         "carrera, el primer puesto figura con $15,000.",
        "prize_note_en": "There is no guaranteed total: prizes are worked out from paid entries, in clocking order, "
                         "less a 12% admin fee. In the table published for the third race, first place is listed at "
                         "$15,000.",
        "rules_es": "El criador vacuna los pichones antes de enviarlos; al llegar pasan hasta 21 días de cuarentena. "
                    "El organizador avisa de que el reglamento todavía puede cambiar.",
        "rules_en": "Breeders vaccinate their birds before shipping; on arrival they are quarantined for up to 21 "
                    "days. The organizer notes that the rules may still change.",
        "events": [
            {"kind": "intake", "date": "2027-02-15", "date_to": "2027-05-15"},
            {"kind": "race", "name": "Race 1", "distance_miles": 150},
            {"kind": "race", "name": "Race 2", "distance_miles": 225},
            {"kind": "race", "name": "Race 3", "distance_miles": 300},
        ],
        "audit": {
            "date": AUDITED, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://californiachallengerace.com/"],
            "notes": "Temporada 2027. Publica percha por paquetes, activación, recepción (15 feb – 15 may 2027) y "
                     "las tres distancias, pero no las fechas de las carreras ni la capacidad del palomar. Premios "
                     "según inscripciones pagadas, no garantizados. La propia web dice que el reglamento está sin "
                     "terminar: volver a revisarla antes de abrir la recepción."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "hoosier-classic",
        "name": "Hoosier Classic",
        "country": "US", "region": "IN", "city": "Wanatah",
        "address": "10258 S 1150 W", "postal_code": "46390",
        "season": 2026,
        "website": "https://hoosierclassicrace.com/",
        "rules_url": "https://hoosierclassicrace.com/mdr-rules/",
        "public_email": "hoosierclassicrace@gmail.com", "public_phone": "+1 219 733 0011",
        "manager": "Jim & Kelly Ward",
        "contact_email": "hoosierclassicrace@gmail.com", "language": "en",
        "currency": "USD", "perch_fee": 150, "activation_fee": 650, "capacity": 4500,
        "prize_total": 1320000, "prize_basis": "guaranteed",
        "intake_from": "2026-02-15", "intake_to": "2026-05-10",
        "clocking": "Wincompanion / Benzing OLR",
        "summary_es": "Derby one loft en Wanatah, Indiana, con cinco carreras de 125 a 350 millas. Tiene agentes para "
                      "las palomas que llegan de Canadá y de México.",
        "summary_en": "One loft race in Wanatah, Indiana, with five races from 125 to 350 miles. It has agents for "
                      "birds coming from Canada and Mexico.",
        "fees_note_es": "Percha: $150 por paloma u 8 por $1,000. No se devuelve y no se admiten reservas. La "
                        "activación ($650 por paloma) se paga después del entrenamiento de activación de 100 millas.",
        "fees_note_en": "Perch fee: $150 per bird or 8 for $1,000. It is non-refundable and there are no back-ups. "
                        "Activation ($650 per bird) is due after the 100-mile activation trainer.",
        "prize_note_es": "$1,320,000 en premios garantizados, con 350 premios en la carrera final.",
        "prize_note_en": "$1,320,000 in guaranteed prizes, with 350 paid prizes in the final race.",
        "events": [
            {"kind": "intake", "date": "2026-02-15", "date_to": "2026-05-10"},
            {"kind": "race", "distance_miles": 125},
            {"kind": "race", "distance_miles": 150},
            {"kind": "race", "distance_miles": 190},
            {"kind": "race", "distance_miles": 235},
            {"kind": "race", "distance_miles": 350},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://hoosierclassicrace.com/", "https://hoosierclassicrace.com/mdr-rules/",
                        "https://hoosierclassicrace.com/contact-us/"],
            "notes": "Segunda lectura (reglas del Million Dollar Race 2026 y contacto). Se confirma percha, "
                     "activación «todo o nada» de $650 y la recepción; capacidad: solo acepta 4500 palomas. El "
                     "teléfono de la página de contacto es 219-733-0011 (la portada daba otro, 773-491-1274). "
                     "Siguen sin fecha las carreras y la temporada 2027 no está publicada."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "florida-pigeon-derby",
        "name": "Florida Pigeon Derby",
        "country": "US", "region": "FL", "city": "Miami",
        "address": "19322 SW 196 St", "postal_code": "33187",
        "season": 2026,
        "website": "https://www.floridapigeonderby.com/",
        "rules_url": "https://www.floridapigeonderby.com/rules",
        "results_url": "https://oneloft.com/florida-derby?tab=Results",
        "public_email": "floridapigeonderby@gmail.com", "public_phone": "+1 786 439 8651",
        "contact_email": "floridapigeonderby@gmail.com", "language": "en",
        "currency": "USD", "perch_fee": 150, "activation_fee": 500,
        "intake_from": "2026-03-01", "intake_to": "2026-06-30", "replacements_until": "2026-07-15",
        "clocking": "One Loft Clocking System / OneLoft.com",
        "summary_es": "Derby one loft en Miami, Florida. Los entrenamientos y las carreras siguen la ruta norte "
                      "por la I-95 y la final está prevista para la última semana de febrero.",
        "summary_en": "One loft race in Miami, Florida. Training tosses and races follow the north course along "
                      "I-95, and the final is projected for the last week of February.",
        "fees_note_es": "Percha: $150 por paloma u 11 palomas por $1,500; no se devuelve una vez que llegan las "
                        "palomas. La activación ($500 por paloma) se paga en los 10 días siguientes al "
                        "entrenamiento de activación de 103 millas. Envío: $85 una paloma, $95 dos y $105 tres. "
                        "Opcionales: competencia por equipos $300 ($100 por paloma), Gold Cup $200 por paloma y "
                        "La Guerrera $300 por paloma.",
        "fees_note_en": "Perch fee: $150 per bird or 11 birds for $1,500; non-refundable once the birds arrive. "
                        "Activation ($500 per bird) is due within 10 days after the 103-mile activation trainer. "
                        "Shipping: $85 for one bird, $95 for two and $105 for three. Optional: team competition "
                        "$300 ($100 per bird), Gold Cup $200 per bird and La Guerrera $300 per bird.",
        "prize_note_es": "La web no publica el total ni dice si los premios están garantizados. Se retiene el 20 % "
                         "de las inscripciones para gastos y los premios se pagan en los 21 días siguientes a la "
                         "final.",
        "prize_note_en": "The website does not publish the total or say whether prizes are guaranteed. 20% of "
                         "entry fees is retained for race expenses and prizes are paid within 21 days after the "
                         "final.",
        "rules_es": "Las palomas deben llegar vacunadas contra paramixovirus al menos 14 días antes. Al llegar se "
                    "vacunan de nuevo y se tratan contra coccidios, tricomonas y parásitos. No se admiten palomas "
                    "con signos de viruela.",
        "rules_en": "Birds must be vaccinated against PMV at least 14 days before arrival. On arrival they are "
                    "vaccinated again and treated for coccidiosis, canker and parasites. Birds showing signs of pox "
                    "are not accepted.",
        "events": [
            {"kind": "intake", "date": "2026-03-01", "date_to": "2026-06-30"},
            {"kind": "activation", "name": "Activation Trainer", "when": "enero de 2027", "distance_miles": 103},
            {"kind": "race", "distance_miles": 137},
            {"kind": "race", "distance_miles": 185},
            {"kind": "race", "distance_miles": 250},
            {"kind": "final", "when": "última semana de febrero de 2027", "distance_miles": 350},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.floridapigeonderby.com/", "https://www.floridapigeonderby.com/rules"],
            "notes": "Reglas de la temporada 2026 (final prevista en febrero de 2027). Percha, activación, "
                     "recepción y distancias confirmadas; las carreras no tienen fecha. No publica capacidad ni "
                     "total de premios. La propia página tiene dos incoherencias en las opcionales (plazo de la "
                     "carrera de 500 millas y distancia de la carrera 2 de La Guerrera): no se publican."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "flying-d-franchise-futurity",
        "name": "Flying D Franchise Futurity",
        "country": "US", "region": "TX", "city": "Chico",
        "address": "693 FM 2127", "postal_code": "76431",
        "season": 2026,
        "website": "https://www.flyingdpigeonfuturity.com/",
        "rules_url": "https://www.flyingdpigeonfuturity.com/rules",
        "public_email": "flyingdfranchise@gmail.com", "public_phone": "+1 918 640 3700",
        "manager": "Paul Daniel",
        "contact_email": "flyingdfranchise@gmail.com", "language": "en",
        "currency": "USD", "activation_fee": 1000, "prize_basis": "entries",
        "intake_from": "2026-05-01", "intake_to": "2026-06-15", "replacements_until": "2026-07-15",
        "summary_es": "Futurity por franquicias en Chico, Texas: cada dueño compra un puesto (máximo 200) y lo llena "
                      "cada año con un equipo de 3 palomas que vuelan desde el palomar Flying D. La carrera "
                      "principal es de 400 millas, el último fin de semana de enero.",
        "summary_en": "Franchise futurity in Chico, Texas: each owner buys a spot (200 at most) and fills it every "
                      "year with a 3-bird team flown from the Flying D loft. The main race is 400 miles, on the "
                      "last weekend of January.",
        "fees_note_es": "Franquicia: $1,500 una sola vez, más $500 al año para mantenerla. Percha: $500 por un "
                        "equipo de 3 palomas (obligatorio). Inscripción: $1,000 por paloma, en los 10 días "
                        "siguientes a la carrera de 200 millas. Serie de velocidad media (125, 150, 200 y 400): "
                        "$100 por equipo.",
        "fees_note_en": "Franchise: $1,500 one-time, plus $500 a year to keep it. Perch fee: $500 for a required "
                        "3-bird team. Entry fee: $1,000 per bird, due within 10 days after the 200-mile race. "
                        "Average speed series (125, 150, 200 and 400): $100 per team.",
        "prize_note_es": "La inscripción se paga al 100 % en premios. Si quedan premios sin pagar, se reparten a "
                         "partes iguales entre las palomas que vuelven. La web no publica el total.",
        "prize_note_en": "Entry fees are paid out 100%. Any prizes left unpaid are shared equally among the birds "
                         "that return. The website does not publish the total.",
        "rules_es": "Cada dueño puede tener como máximo dos franquicias y puede usarla, alquilarla o venderla. Los "
                    "15 primeros deben enviar un pichón de su ganadora a la subasta del año siguiente.",
        "rules_en": "Each owner may hold at most two franchises and may use, lease or sell them. The top 15 "
                    "winners must send a youngster from their winner to the next year's auction.",
        "events": [
            {"kind": "intake", "date": "2026-05-01", "date_to": "2026-06-15"},
            {"kind": "race", "distance_miles": 125},
            {"kind": "race", "distance_miles": 150},
            {"kind": "race", "distance_miles": 200},
            {"kind": "final", "when": "último fin de semana de enero de 2027", "distance_miles": 400},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.flyingdpigeonfuturity.com/", "https://www.flyingdpigeonfuturity.com/rules",
                        "https://www.flyingdpigeonfuturity.com/prizes",
                        "https://www.flyingdpigeonfuturity.com/updates",
                    ],
            "notes": "No es un one loft de percha y activación sino de franquicias: sus costos van en la nota. "
                     "La portada fija la carrera en enero de 2027 sin día; la página de calendario sigue con la "
                     "de enero de 2026. Los premios de 2024-2025 están en una imagen que no se pudo leer. 200 "
                     "franquicias como máximo (3 palomas cada una), no una capacidad de palomas publicada."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "who-dares-wins",
        "name": "Who Dares Wins One Loft Race",
        "country": "GB", "region": "Derbyshire", "city": "Blackbrook",
        "address": "Chapel Farm, Plains Lane", "postal_code": "DE56 2DD",
        "season": 2027,
        "website": "https://whodareswinsrace.com/",
        "rules_url": "https://whodareswinsrace.com/race-rules/",
        "results_url": "https://whodareswinsrace.com/results/",
        "public_email": "who.dares.wins@aol.com", "public_phone": "+44 1773 820539",
        "contact_email": "who.dares.wins@aol.com", "language": "en",
        "currency": "GBP", "activation_fee": 150,
        "intake_from": "2027-04-15", "intake_to": "2027-05-23",
        "clocking": "Benzing Live",
        "summary_es": "One loft en Derbyshire, Inglaterra, con cuatro hot spots y una final desde Penzance (263 "
                      "millas). Tras la final las palomas se subastan y el dueño recibe la mitad.",
        "summary_en": "One loft race in Derbyshire, England, with four hotspots and a final from Penzance (263 "
                      "miles). After the final the birds are auctioned and the owner receives half.",
        "fees_note_es": "Inscripción: £150 por paloma, o £500 por 4 palomas (3 activadas y 1 de reserva). La "
                        "reserva se activa hasta 3 días antes del hot spot 1. Depósito de £50 por cada 4 "
                        "palomas, que no se devuelve salvo casos excepcionales.",
        "fees_note_en": "Entry: £150 per bird, or £500 for 4 birds (3 activated and 1 reserve). The reserve must be "
                        "activated up to 3 days before Hotspot 1. A £50 deposit per 4 birds, non-refundable except "
                        "in exceptional circumstances.",
        "prize_note_es": "Los premios de la final 2027 están «por confirmar» hasta que se activen las reservas. Lo "
                         "que deja la subasta, después de gastos, se reparte 50/50 entre la organización y los "
                         "dueños; de las pools se descuenta un 10 %.",
        "prize_note_en": "2027 final prizes are «to be confirmed» once reserves are activated. Auction proceeds, "
                         "after expenses, are split 50/50 between the race and the owners; pools carry a 10% "
                         "admin charge.",
        "rules_es": "Vacuna contra paramixovirus (Colombovac o Nobilis) al menos 10 días antes de llegar. Solo "
                    "puntúan las palomas con anilla aprobada.",
        "rules_en": "PMV vaccine (Colombovac or Nobilis) at least 10 days before arrival. Only birds with an "
                    "approved ring qualify for points and prizes.",
        "events": [
            {"kind": "intake", "date": "2027-04-15", "date_to": "2027-05-23"},
            {"kind": "hotspot", "name": "Hot Spot 1 · Cheltenham", "date": "2027-09-12", "distance_km": 128},
            {"kind": "hotspot", "name": "Hot Spot 2 · Mangotsfield", "date": "2027-09-19", "distance_km": 185},
            {"kind": "hotspot", "name": "Hot Spot 3 · Honiton", "date": "2027-09-26", "distance_km": 265},
            {"kind": "hotspot", "name": "Hot Spot 4 · Okehampton", "date": "2027-10-03", "distance_km": 307},
            {"kind": "final", "name": "Penzance (Rosudgeon)", "date": "2027-10-17", "distance_km": 423},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": True, "contact_ok": True,
            "sources": ["https://whodareswinsrace.com/race-rules/", "https://whodareswinsrace.com/race-program/",
                        "https://whodareswinsrace.com/contact/", "https://whodareswinsrace.com/prize-money/",
                        "https://whodareswinsrace.com/news/16th-february-2/",
                    ],
            "notes": "Temporada 2027 según reglas y programa (los días de la semana cuadran con 2027). La portada "
                     "sigue con los datos de 2026 (recepción en febrero-abril y final desde Falaise): se usan las "
                     "reglas. Premios de la final sin cifras todavía. El formulario de inscripción 2027 es una "
                     "imagen que no se pudo leer."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "tar-heel-classic",
        "name": "Tar Heel Classic One Loft Race",
        "country": "US", "region": "NC", "city": "Enfield",
        "address": "73 Tippette Road", "postal_code": "27823",
        "season": 2026,
        "website": "https://tarheelclassicrace.com/",
        "rules_url": "https://tarheelclassicrace.com/rules",
        "public_email": "johnward@tarheelclassicrace.com", "public_phone": "+1 732 522 0542",
        "manager": "John Ward",
        "contact_email": "johnward@tarheelclassicrace.com", "language": "en",
        "currency": "USD", "perch_fee": 150, "activation_fee": 375,
        "prize_total": 300000, "prize_basis": "entries",
        "intake_from": "2026-02-17", "intake_to": "2026-06-22", "replacements_until": "2026-07-01",
        "clocking": "Benzing One Loft Race",
        "summary_es": "Derby one loft en Enfield, Carolina del Norte, con tres hot spots y una gran final por la "
                      "ruta sur de la I-95.",
        "summary_en": "One loft race in Enfield, North Carolina, with three hotspots and a grand finale on the "
                      "south course along I-95.",
        "fees_note_es": "Percha: $150 por paloma al llegar, no se devuelve. Pagando 5 se envían 2 gratis y 1 de "
                        "reserva (1 reserva por cada 5 palomas). La activación ($375 por paloma) se paga después "
                        "del entrenamiento de activación de 100 millas.",
        "fees_note_en": "Perch fee: $150 per bird on arrival, non-refundable. Pay for 5 and send 2 free plus 1 "
                        "reserve (1 reserve per 5 birds). Activation ($375 per bird) is due after the 100-mile "
                        "activation trainer.",
        "prize_note_es": "$300,000 en premios calculados sobre 1000 activaciones pagadas: suben o bajan según las "
                         "activaciones. Por encima de 1000, el 80 % de las inscripciones se suma a los premios. 100 "
                         "premios en la final.",
        "prize_note_en": "$300,000 in prizes based on 1000 paid activations: they go up or down with activations. "
                         "Above 1000, 80% of entry money is added to prizes. 100 prizes in the final.",
        "rules_es": "Se recomienda vacunar contra paramixovirus 14-21 días antes de llegar; el palomar vacuna a "
                    "todas contra paramixovirus, viruela y salmonela. La reserva ocupa el lugar de una paloma "
                    "perdida.",
        "rules_en": "PMV vaccination 14-21 days before arrival is recommended; the loft vaccinates all birds for "
                    "PMV, pox and salmonella. The reserve takes the perch of a lost bird.",
        "events": [
            {"kind": "intake", "date": "2026-02-17", "date_to": "2026-06-22"},
            {"kind": "activation", "name": "Activation Trainer", "when": "hacia el 1 de noviembre de 2026",
             "distance_miles": 100},
            {"kind": "hotspot", "name": "Hotspot 1"},
            {"kind": "hotspot", "name": "Hotspot 2"},
            {"kind": "hotspot", "name": "Hotspot 3"},
            {"kind": "final", "name": "Grand Finale", "when": "30 de noviembre de 2026 (fecha tentativa)"},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://tarheelclassicrace.com/", "https://tarheelclassicrace.com/rules",
                        "https://tarheelclassicrace.com/contact",
                        "http://img1.wsimg.com/blobby/go/7c53a8c9-05cb-439a-bfbd-ed9679172f98/Registration%20Form%20Simple%20Chinese.pdf",
                    ],
            "notes": "Ahora tiene web propia (antes solo se veía en WinCompanion). Reglas 2026, dirección del "
                     "palomar en Enfield (no Rocky Mount, como decía una noticia de 2025), email y teléfonos del "
                     "responsable del palomar y de la oficina. Las carreras no publican distancias ni fechas, "
                     "salvo la final tentativa. Pista inicial: inventario hecho con ChatGPT/Muse."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "naples-pigeon-derby",
        "name": "Naples Pigeon Derby",
        "country": "US", "region": "FL", "city": "Naples",
        "address": "3703 45th Ave NE", "postal_code": "34120",
        "season": 2026,
        "website": "https://www.naplespigeonderby.com/",
        "rules_url": "https://naplespigeonderby.com/rules/main-race",
        "public_email": "naplespigeonderby@gmail.com", "public_phone": "+1 239 234 0877",
        "contact_email": "naplespigeonderby@gmail.com", "language": "en",
        "currency": "USD", "perch_fee": 50, "activation_fee": 350,
        "intake_from": "2026-02-01", "intake_to": "2026-03-31", "replacements_until": "2026-05-10",
        "clocking": "Benzing One Loft Race / Wincompanion",
        "summary_es": "Derby one loft en Naples, Florida. La serie empieza a mediados de septiembre: activación de "
                      "100 millas, carreras de 150, 200 y 250 y final de 350 millas.",
        "summary_en": "One loft race in Naples, Florida. The series starts in mid-September: a 100-mile "
                      "activation race, races of 150, 200 and 250 miles and a 350-mile final.",
        "fees_note_es": "Percha: $50 por paloma de febrero al 15 de marzo y $100 después; no se devuelve. "
                        "Activación: $350 por paloma ($50 van a la percha de la final), después de la carrera de "
                        "activación y antes de la de 150 millas; se devuelve si la paloma se pierde antes. "
                        "Opcionales: Super Average Speed y Challenge, $100 por paloma cada uno. Envío de vuelta: $75 "
                        "más $10 por paloma adicional.",
        "fees_note_en": "Perch fee: $50 per bird from February to March 15 and $100 after; non-refundable. "
                        "Activation: $350 per bird ($50 goes to the final perch fee), due after the activation race "
                        "and before the 150-mile race; refunded if the bird is lost before then. Optional: Super "
                        "Average Speed and Challenge, $100 per bird each. Return shipping: $75 plus $10 per extra "
                        "bird.",
        "prize_note_es": "La web no publica el total ni dice si está garantizado. Cobra el 10 % de las palomas que "
                         "llegan a la final y se retiene el 20 % de las inscripciones para gastos.",
        "prize_note_en": "The website does not publish the total or say whether it is guaranteed. The top 10% of "
                         "birds going to the final are paid and 20% of entry fees is held for race expenses.",
        "rules_es": "Vacuna contra paramixovirus al menos 14 días antes de llegar; al llegar se vacunan otra vez.",
        "rules_en": "PMV vaccine at least 14 days before arrival; birds are vaccinated again on arrival.",
        "events": [
            {"kind": "intake", "date": "2026-02-01", "date_to": "2026-03-31"},
            {"kind": "activation", "when": "desde mediados de septiembre de 2026", "distance_miles": 100},
            {"kind": "race", "distance_miles": 150},
            {"kind": "race", "distance_miles": 200},
            {"kind": "race", "distance_miles": 250},
            {"kind": "final", "distance_miles": 350},
            {"kind": "race", "name": "Optional 500", "distance_miles": 500},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.naplespigeonderby.com/", "https://naplespigeonderby.com/rules/main-race"],
            "notes": "Reglas 2026. Dirección, email y teléfono en la portada (hay otro teléfono, 239-601-6753, "
                     "solo para Zelle). Las carreras empiezan a mediados de septiembre, sin fechas. No publica "
                     "responsable, capacidad ni total de premios. Pista inicial: inventario hecho con ChatGPT/Muse."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "texas-dash-for-cash",
        "name": "Texas Dash for Cash OLR",
        "country": "US", "region": "TX", "city": "Seguin",
        "address": "PO Box 1022", "postal_code": "78156",
        "season": 2026,
        "website": "https://www.txdashforcasholr.com/",
        "rules_url": "https://www.txdashforcasholr.com/rules",
        "public_email": "txdashforcasholr@gmail.com", "public_phone": "+1 707 310 2973",
        "manager": "Lelton Morse",
        "contact_email": "txdashforcasholr@gmail.com", "language": "en",
        "currency": "USD", "perch_fee": 125, "activation_fee": 300, "prize_basis": "entries",
        "intake_from": "2026-03-01", "intake_to": "2026-06-12", "replacements_until": "2026-06-12",
        "clocking": "Benzing",
        "summary_es": "Derby one loft de Texas con una serie de velocidad media de cinco carreras (150 a 350 "
                      "millas) por la ruta de la I-35, de norte a sur, y una serie sprint aparte.",
        "summary_en": "Texas one loft race with a five-race average speed series (150 to 350 miles) on the I-35 "
                      "course, north to south, and a separate sprint series.",
        "fees_note_es": "Percha: $125 por paloma; pagando 6, una gratis. No se devuelve. Inscripción: $300 por "
                        "paloma, después de la carrera de activación de 100/120 millas y al menos 3 días antes de "
                        "la primera carrera. Opcionales: pick bird $50, serie sprint $100 y PrimaLac 400 $200 por "
                        "paloma.",
        "fees_note_en": "Perch fee: $125 per bird; pay for 6 and get 1 free. Non-refundable. Entry fee: $300 per "
                        "bird, after the 100/120-mile activation race and at least 3 days before the first race. "
                        "Optional: pick bird $50, sprint series $100 and PrimaLac 400 $200 per bird.",
        "prize_note_es": "Los premios dependen de las palomas activadas; se retiene el 15 % de las inscripciones "
                         "para gastos. La web no publica el total.",
        "prize_note_en": "Payouts are based on activated birds; 15% of entry fees is held for race expenses. The "
                         "website does not publish the total.",
        "events": [
            {"kind": "intake", "date": "2026-03-01", "date_to": "2026-06-12"},
            {"kind": "activation", "distance_miles": 100},
            {"kind": "race", "distance_miles": 150},
            {"kind": "race", "distance_miles": 200},
            {"kind": "race", "distance_miles": 250},
            {"kind": "race", "distance_miles": 300},
            {"kind": "final", "distance_miles": 350},
            {"kind": "race", "name": "PrimaLac 400 (opcional)", "distance_miles": 400},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.txdashforcasholr.com/", "https://www.txdashforcasholr.com/rules"],
            "notes": "Reglas 2026. El lugar sale de la dirección postal (PO Box en Seguin, Texas); la web no dice "
                     "dónde está el palomar. Sin fechas de carreras ni capacidad. La serie sprint (56, 56, 71 y "
                     "100 millas) no se carga como evento. Pista inicial: inventario hecho con ChatGPT/Muse."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "alabama-slammer",
        "name": "Alabama Slammer OLR",
        "country": "US", "region": "AL", "city": "Midland City",
        "address": "11384 County Road 59", "postal_code": "36350",
        "season": 2027,
        "website": "https://alabamaslammerolr.com/",
        "rules_url": "https://alabamaslammerolr.com/rules",
        "public_email": "pigeondude34@yahoo.com", "public_phone": "+1 334 714 8946",
        "manager": "Scott & Dale Daughtry",
        "contact_email": "pigeondude34@yahoo.com", "language": "en",
        "currency": "USD", "perch_fee": 125, "activation_fee": 300, "capacity": 500,
        "intake_from": "2027-01-01", "intake_to": "2027-05-01",
        "summary_es": "Derby one loft de los hermanos Daughtry en Midland City, Alabama. Las carreras se vuelan en "
                      "octubre: 125, 150 y 200 millas y una final de 350.",
        "summary_en": "One loft race run by the Daughtry brothers in Midland City, Alabama. Races are flown in "
                      "October: 125, 150 and 200 miles and a 350-mile final.",
        "fees_note_es": "Percha: $125 por paloma o 6 por $600. Inscripción: $300 por paloma, después de la carrera "
                        "de activación de 100 millas y antes de la de 125.",
        "fees_note_en": "Perch fee: $125 per bird or 6 for $600. Entry fee: $300 per bird, after the 100-mile "
                        "activation race and before the 125-mile race.",
        "prize_note_es": "La web no publica el total. Se retiene el 15 % de las inscripciones para gastos; la final "
                         "se paga por la primera paloma que entra y luego por orden de marcaje.",
        "prize_note_en": "The website does not publish the total. 15% of entry fees is held for race expenses; the "
                         "final is paid on the first drop and then clocking order.",
        "rules_es": "Anilla 2027 cerrada. Vacunas de paramixovirus y viruela, con 45 días o más. Palomar para 700 "
                    "palomas; solo admiten 500, por orden de llegada.",
        "rules_en": "2027 seamless band. PMV and pox vaccines, 45 days or older. Loft for 700 birds; only 500 "
                    "entries accepted, first come, first served.",
        "events": [
            {"kind": "intake", "date": "2027-01-01", "date_to": "2027-05-01"},
            {"kind": "activation", "distance_miles": 100},
            {"kind": "race", "when": "octubre de 2027", "distance_miles": 125},
            {"kind": "race", "when": "octubre de 2027", "distance_miles": 150},
            {"kind": "race", "when": "octubre de 2027", "distance_miles": 200},
            {"kind": "final", "when": "octubre de 2027", "distance_miles": 350},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://alabamaslammerolr.com/", "https://alabamaslammerolr.com/rules",
                        "https://www.facebook.com/groups/332954433575441/permalink/2870561826481343/"],
            "notes": "Reglas 2027. La portada todavía dice recepción del 15 de febrero al 31 de mayo; se usan las "
                     "reglas (1 de enero al 1 de mayo). Carreras en octubre, sin día. Pista inicial: inventario "
                     "hecho con ChatGPT/Muse."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "kankakee-perch",
        "name": "Kankakee Perch",
        "country": "US", "region": "IL", "city": "Chebanse",
        "address": "5316 S. 2000W Rd.", "postal_code": "60922",
        "season": 2027,
        "website": "https://kankakeeperch.com/",
        "rules_url": "https://kankakeeperch.com/rules/main-rules",
        "public_email": "kankakeeperch@gmail.com", "public_phone": "+1 312 342 3976",
        "manager": "Jose Lopez",
        "contact_email": "kankakeeperch@gmail.com", "language": "en",
        "currency": "USD", "perch_fee": 100, "activation_fee": 250, "capacity": 1000,
        "intake_from": "2027-02-15", "intake_to": "2027-05-15", "replacements_until": "2027-05-30",
        "summary_es": "Derby one loft en Chebanse, Illinois, con cuatro carreras entre septiembre y octubre: 125, "
                      "174 y 247 millas y una final de 347.",
        "summary_en": "One loft race in Chebanse, Illinois, with four races between September and October: 125, "
                      "174 and 247 miles and a 347-mile final.",
        "fees_note_es": "Percha: $100 por paloma, 6 por $500 o 13 por $1,000; llega con la paloma y no se devuelve. "
                        "Activación: $250 por paloma, después del entrenamiento de activación de 100 millas, con 7 "
                        "días de plazo.",
        "fees_note_en": "Perch fee: $100 per bird, 6 for $500 or 13 for $1,000; sent with the bird and "
                        "non-refundable. Activation: $250 per bird, after the 100-mile activation training, within "
                        "7 days.",
        "prize_note_es": "La web no publica el total. Se retiene el 20 % de las inscripciones para gastos; la final "
                         "se paga por la primera paloma que entra y luego por orden de marcaje.",
        "prize_note_en": "The website does not publish the total. 20% of entry fees is held for race expenses; the "
                         "final is paid on the first drop and then clocking order.",
        "rules_es": "Vacuna contra paramixovirus al menos 14 días antes de llegar. Reemplazos del 15 al 30 de "
                    "mayo. Las palomas sin activar después del plazo pueden quedar para el palomar.",
        "rules_en": "PMV vaccine at least 14 days before arrival. Replacements from May 15 to May 30. Birds not "
                    "activated after the deadline may become loft property.",
        "events": [
            {"kind": "intake", "date": "2027-02-15", "date_to": "2027-05-15"},
            {"kind": "activation", "distance_miles": 100},
            {"kind": "race", "when": "septiembre-octubre de 2027", "distance_miles": 125},
            {"kind": "race", "when": "septiembre-octubre de 2027", "distance_miles": 174},
            {"kind": "race", "when": "septiembre-octubre de 2027", "distance_miles": 247},
            {"kind": "final", "when": "septiembre-octubre de 2027", "distance_miles": 347},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://kankakeeperch.com/", "https://kankakeeperch.com/rules/main-rules",
                        "https://www.facebook.com/jose.lopez.264364/posts/pfbid02dkaHtpofd4i3ue9bHN4rrK2Lix8M5B6xeDmAPoZJT2m1rYNNuaFntbELfgtCp21Ml"],
            "notes": "Reglas 2027 (la web también conserva las de 2026). Sin días de carrera ni total de premios. "
                     "Pista inicial: inventario hecho con ChatGPT/Muse."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "crooked-river-challenge",
        "name": "Crooked River Challenge",
        "country": "US", "region": "OR", "city": "Madras",
        "address": "1522 SE Grizzly Rd", "postal_code": "97741",
        "season": 2027,
        "website": "https://www.crookedriverchallenge.com/",
        "rules_url": "https://www.crookedriverchallenge.com/rules-1",
        "public_email": "crookedriverchallenge@gmail.com", "public_phone": "+1 503 510 2661",
        "manager": "Lucas Cramer",
        "contact_email": "crookedriverchallenge@gmail.com", "language": "en",
        "currency": "USD", "perch_fee": 150, "activation_fee": 450, "capacity": 1200, "prize_basis": "entries",
        "intake_from": "2027-03-01", "intake_to": "2027-05-07",
        "clocking": "Benzing / Wincompanion",
        "summary_es": "Derby one loft en Madras, Oregón, para 1200 palomas. Activación de 150 millas el 22 de "
                      "septiembre y serie de 200, 250, 300 y 371 millas hasta el 20 de octubre.",
        "summary_en": "One loft race in Madras, Oregon, for 1200 birds. 150-mile activation on September 22 and a "
                      "series of 200, 250, 300 and 371 miles through October 20.",
        "fees_note_es": "Percha: $150 por paloma, no se devuelve; solo se reserva prepagando desde el 1 de enero. "
                        "Inscripción: $450 por paloma, después de la activación de 150 millas y antes de la de 200. "
                        "Opcionales: serie sprint $150 y pick bird $100 por paloma.",
        "fees_note_en": "Perch fee: $150 per bird, non-refundable; perches are only confirmed by prepaying from "
                        "January 1. Entry fee: $450 per bird, after the 150-mile activation and before the 200-mile "
                        "race. Optional: sprint series $150 and pick bird $100 per bird.",
        "prize_note_es": "Premios según las inscripciones; se retiene el 15 % para gastos. La web reparte por "
                         "porcentajes en cada carrera y no publica un total.",
        "prize_note_en": "Prizes depend on entries; 15% is held for expenses. The website splits them by "
                         "percentages in each race and does not publish a total.",
        "rules_es": "Vacuna contra paramixovirus al menos 14 días antes de llegar.",
        "rules_en": "PMV vaccine at least 14 days before arrival.",
        "events": [
            {"kind": "intake", "date": "2027-03-01", "date_to": "2027-05-07"},
            {"kind": "activation", "date": "2027-09-22", "distance_miles": 150},
            {"kind": "race", "date": "2027-09-29", "distance_miles": 200},
            {"kind": "race", "date": "2027-10-06", "distance_miles": 250},
            {"kind": "race", "date": "2027-10-13", "distance_miles": 300},
            {"kind": "final", "date": "2027-10-20", "distance_miles": 371},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": True, "contact_ok": True,
            "sources": ["https://www.crookedriverchallenge.com/rules-1"],
            "notes": "Reglas 2027 con fechas (sujetas al clima). La web muestra dos emails (remarc80@ en la "
                     "cabecera y crookedriverchallenge@ en envíos); se usa el del derby. Pista inicial: inventario "
                     "hecho con ChatGPT/Muse."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "garden-state-classic",
        "name": "Garden State Classic OLR",
        "country": "US", "region": "NJ", "city": "Hammonton",
        "address": "PO Box 14", "postal_code": "08037",
        "season": 2026,
        "website": "https://www.gardenstateclassicolr.com/",
        "rules_url": "https://www.gardenstateclassicolr.com/rules",
        "public_email": "gardenstateclassicolr@gmail.com", "public_phone": "+1 609 517 1981",
        "manager": "Manuel Juárez (La Morita Loft)",
        "contact_email": "gardenstateclassicolr@gmail.com", "language": "en",
        "currency": "USD", "perch_fee": 150, "activation_fee": 300,
        "intake_from": "2026-02-18", "intake_to": "2026-05-18",
        "summary_es": "Derby one loft en Hammonton, Nueva Jersey, de La Morita Loft. Cinco carreras desde "
                      "mediados de octubre, con final de 350 millas y una opcional de 400.",
        "summary_en": "One loft race in Hammonton, New Jersey, run by La Morita Loft. Five races from mid-October, "
                      "with a 350-mile final and an optional 400-mile race.",
        "fees_note_es": "Percha: $150 por paloma o 7 por $750. Activación: $300 por paloma, después de la carrera "
                        "de activación y antes de la de 170 millas.",
        "fees_note_en": "Perch fee: $150 per bird or 7 for $750. Activation: $300 per bird, after the activation "
                        "race and before the 170-mile race.",
        "prize_note_es": "La web no publica el total. La final se paga por la primera paloma que entra y luego por "
                         "orden de marcaje; todo se paga en los 21 días siguientes a la final.",
        "prize_note_en": "The website does not publish the total. The final is paid on the first drop and then "
                         "clocking order; everything is paid within 21 days after the final.",
        "rules_es": "Vacuna contra paramixovirus al menos 14 días antes de llegar; al llegar se vacunan otra vez.",
        "rules_en": "PMV vaccine at least 14 days before arrival; birds are vaccinated again on arrival.",
        "events": [
            {"kind": "intake", "date": "2026-02-18", "date_to": "2026-05-18"},
            {"kind": "race", "when": "desde mediados de octubre de 2026", "distance_miles": 115},
            {"kind": "race", "distance_miles": 170},
            {"kind": "race", "distance_miles": 235},
            {"kind": "race", "distance_miles": 290},
            {"kind": "final", "distance_miles": 350},
            {"kind": "race", "name": "Optional 400", "distance_miles": 400},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.gardenstateclassicolr.com/", "https://www.gardenstateclassicolr.com/rules",
                        "https://www.facebook.com/lamorita.loft/posts/pfbid03UqpwHmqoFAdJp3CZx9FtcM6jnVZFC1Vr2Gr2XdguaDezf5urEhhVbbbVHdMLeEGl"],
            "notes": "Reglas 2026. El lugar sale del apartado postal de envío (PO Box 14, Hammonton). Las reglas "
                     "hablan de una «carrera de activación de 125 millas» pero la serie empieza en 115: se carga "
                     "la serie tal cual y sin la activación. Pista inicial: inventario hecho con ChatGPT/Muse."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "lucky-17-challenge",
        "name": "Lucky 17 Challenge",
        "country": "US", "region": "OK", "city": "Chandler",
        "address": "890584 S. 3390 Road", "postal_code": "74834",
        "season": 2027,
        "website": "https://lucky17challenge.com/",
        "rules_url": "https://lucky17challenge.com/rules",
        "public_email": "okpigeon@yahoo.com", "public_phone": "+1 405 627 9298",
        "manager": "Bob Roberson",
        "contact_email": "okpigeon@yahoo.com", "language": "en",
        "currency": "USD", "perch_fee": 100, "activation_fee": 200, "prize_basis": "entries",
        "intake_from": "2027-02-01", "intake_to": "2027-06-01",
        "summary_es": "Derby one loft de Bob Roberson en Chandler, Oklahoma. La serie empieza en octubre: 150, 200 "
                      "y 250 millas y una final de 300 a 350.",
        "summary_en": "One loft race run by Bob Roberson in Chandler, Oklahoma. The series starts in October: 150, "
                      "200 and 250 miles and a final of 300 to 350.",
        "fees_note_es": "Percha: $100 por paloma o 6 por $500. Activación: $200 por paloma, justo después del "
                        "entrenamiento de activación de 100 millas y antes de la primera carrera; se devuelve si la "
                        "paloma no llega a la primera carrera.",
        "fees_note_en": "Perch fee: $100 per bird or 6 for $500. Activation: $200 per bird, right after the "
                        "100-mile activation toss and before the first race; refunded if the bird does not make "
                        "the first race.",
        "prize_note_es": "Todo lo que queda de las inscripciones se paga en premios. La activación no da premios; la "
                         "final se paga por la primera paloma que entra y luego por orden de marcaje.",
        "prize_note_en": "All remaining race fees are paid out in prizes. The activation race pays no prizes; the "
                         "final is paid on the first drop and then clocking order.",
        "rules_es": "Vacunas de viruela y paramixovirus.",
        "rules_en": "Pox and PMV vaccines.",
        "events": [
            {"kind": "intake", "date": "2027-02-01", "date_to": "2027-06-01"},
            {"kind": "activation", "distance_miles": 100},
            {"kind": "race", "when": "desde octubre de 2027", "distance_miles": 150},
            {"kind": "race", "distance_miles": 200},
            {"kind": "race", "distance_miles": 250},
            {"kind": "final", "name": "300-350 millas"},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://lucky17challenge.com/", "https://lucky17challenge.com/rules",
                        "https://okpigeon.mystrikingly.com/"],
            "notes": "Reglas 2027 (el inventario traía las de 2026: percha 11 por $500; ahora son 6 por $500). La "
                     "portada dice «cinco carreras» en un sitio y «cuatro» en otro; se usan las reglas. Sin "
                     "capacidad ni total de premios. Pista inicial: inventario hecho con ChatGPT/Muse."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "cbr-one-loft-race",
        "name": "CBR One Loft Race",
        "country": "US", "region": "IL", "city": "Lynwood",
        "address": "20430 Burnham Ave", "postal_code": "60411",
        "season": 2026,
        "website": "https://www.cbroneloftrace.com/",
        "rules_url": "https://www.cbroneloftrace.com/rules",
        "public_email": "cbroneloftrace@yahoo.com", "public_phone": "+1 708 753 9231",
        "contact_email": "cbroneloftrace@yahoo.com", "language": "en",
        "currency": "USD", "perch_fee": 50, "activation_fee": 325, "capacity": 1000, "prize_basis": "entries",
        "intake_from": "2026-03-01", "intake_to": "2026-05-15", "replacements_until": "2026-06-15",
        "summary_es": "Derby one loft en Lynwood, Illinois, al sur de Chicago. Cuatro carreras de 150, 200, 250 y "
                      "350 millas por velocidad media.",
        "summary_en": "One loft race in Lynwood, Illinois, south of Chicago. Four races of 150, 200, 250 and 350 "
                      "miles by average speed.",
        "fees_note_es": "Percha inicial: $50 por paloma (no se devuelve). Inscripción: $325 por paloma después de "
                        "la carrera de activación de 125 millas; $75 son el resto de la percha y $250 van a premios. "
                        "Opcional: Grizzle $200. Envío de vuelta: $60 la primera paloma y $15 cada otra.",
        "fees_note_en": "Initial perch fee: $50 per bird (non-refundable). Race fee: $325 per bird after the "
                        "125-mile activation race; $75 completes the perch fee and $250 goes to prizes. Optional: "
                        "Grizzle $200. Return shipping: $60 for the first bird and $15 for each additional one.",
        "prize_note_es": "Los $250 por paloma van a premios, menos un 15 % para gastos. La final se paga por la "
                         "primera paloma que entra y luego por orden de marcaje.",
        "prize_note_en": "The $250 per bird goes to prizes, less 15% for expenses. The final is paid on the first "
                         "drop and then clocking order.",
        "events": [
            {"kind": "intake", "date": "2026-03-01", "date_to": "2026-05-15"},
            {"kind": "activation", "distance_miles": 125},
            {"kind": "race", "distance_miles": 150},
            {"kind": "race", "distance_miles": 200},
            {"kind": "race", "distance_miles": 250},
            {"kind": "final", "distance_miles": 350},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.cbroneloftrace.com/", "https://www.cbroneloftrace.com/rules"],
            "notes": "Reglas 2026. La descripción de la web dice «Chicago», pero la dirección de envío es Lynwood. "
                     "Sin fechas de carreras ni responsable. Pista inicial: inventario hecho con ChatGPT/Muse."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "blue-bucket-stampede",
        "name": "Blue Bucket Stampede",
        "country": "US", "region": "OR", "city": "Madras",
        "address": "8961 NE Old Highway 97", "postal_code": "97741",
        "season": 2026,
        "website": "https://www.rueterfamilyloft.com/",
        "rules_url": "https://www.rueterfamilyloft.com/2026-rules.html",
        "public_phone": "+1 541 419 0590",
        "manager": "Paul D. Rueter",
        "currency": "USD", "perch_fee": 120, "activation_fee": 300, "capacity": 760, "prize_basis": "entries",
        "intake_from": "2026-02-15", "intake_to": "2026-05-03",
        "clocking": "TauRIS / Wincompanion",
        "summary_es": "Derby one loft de la familia Rueter en Madras, Oregón, para 760 palomas. Serie de 150 a 350 "
                      "millas entre agosto y octubre.",
        "summary_en": "One loft race run by the Rueter family in Madras, Oregon, for 760 birds. A series from 150 "
                      "to 350 miles between August and October.",
        "fees_note_es": "Percha: $120 por paloma; enviando 6, la séptima gratis. No se devuelve. Inscripción (carrera "
                        "A): $300 por paloma después del entrenamiento de 120 millas; se devuelve si la paloma no "
                        "llega a la carrera de 200. Opcionales en la final: B $100 y C $200; pick bird $100.",
        "fees_note_en": "Perch fee: $120 per bird; send 6 and the seventh is free. Non-refundable. Entry (A race): "
                        "$300 per bird after the 120-mile toss; refunded if the bird does not make the 200-mile race. "
                        "Optional on the final: B $100 and C $200; pick bird $100.",
        "prize_note_es": "Se retiene el 8 % para gastos. Reparto: 3 % en 250 millas, 8 % al promedio de 2 palomas, "
                         "13 % en 300, 28 % al promedio de velocidad y 40 % en la final.",
        "prize_note_en": "8% is held for expenses. Split: 3% at 250 miles, 8% 2-bird average, 13% at 300, 28% "
                         "average speed and 40% on the final.",
        "events": [
            {"kind": "intake", "date": "2026-02-15", "date_to": "2026-05-03"},
            {"kind": "activation", "distance_miles": 120},
            {"kind": "race", "date": "2026-08-28", "distance_miles": 150},
            {"kind": "race", "date": "2026-09-04", "distance_miles": 200},
            {"kind": "race", "date": "2026-09-11", "distance_miles": 250},
            {"kind": "race", "date": "2026-09-18", "distance_miles": 300},
            {"kind": "final", "date": "2026-10-02", "distance_miles": 350},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": True, "contact_ok": True,
            "sources": ["https://www.rueterfamilyloft.com/", "https://www.rueterfamilyloft.com/2026-rules.html"],
            "notes": "Reglas 2026 con fechas. La portada ya anuncia 2027 y da fechas algo distintas (27 de agosto, "
                     "309 millas, 26 de octubre); se usan las reglas. El email está oculto: solo teléfono, así "
                     "que no recibe la bienvenida por correo. Pista inicial: inventario hecho con ChatGPT/Muse."
                     " Emails verificados por Muse el 12-12-2026: Sin email legible: la web lo protege (Cloudflare). "
                     "Solo teléfono.",
        },
    },
    {
        "kind": "club",
        "slug": "pingrong-racing-pigeon-association",
        "name": "屏榮信鴿聯誼會 (Pingrong)",
        "country": "TW", "region": "Pingtung County", "city": "Yanpu",
        "address": "No. 85, Xinpu Road, Xin'er Village",
        "season": 2026,
        "website": "https://www.prxg.org/",
        "rules_url": "https://www.prxg.org/Ruls.pdf",
        "public_email": "", "public_phone": "+886 8 793 2888",
        "contact_email": "", "language": "en",
        "currency": "TWD",
        "summary_es": "Club de carreras marítimas (海翔) en Yanpu, condado de Pingtung: los pichones se sueltan desde "
                      "un barco y vuelven al palomar de cada socio. Organiza temporadas de verano e invierno a cinco "
                      "sueltas.",
        "summary_en": "Sea-racing club (海翔) in Yanpu, Pingtung County: young birds are released from a boat and "
                      "fly back to each member's loft. It runs summer and winter seasons of five races.",
        "events": [
            {"kind": "race", "name": "冬季正五關 · 86 palomares, 562 palomas", "when": "invierno 115 (2026)"},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["http://www.prxg.org/", "https://www.prxg.org/"],
            "notes": "Web propia con dirección en el pie (n.º 85 de Xinpu Road; el inventario de ChatGPT/Muse decía "
                     "315), teléfono y email del club. Temporada 115 del calendario de Taiwán (= 2026): invierno a "
                     "cinco sueltas, la última con 86 palomares y 562 palomas. Los campos de cuotas de su web están "
                     "vacíos. Es un club de carrera marítima, no un one loft."
                     " Emails verificados por Muse el 12-12-2026: service@prxg.org ya no aparece en su web (portada y "
                     "about.php): se quita. Queda el teléfono.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "northern-premier-one-loft-race",
        "name": "Northern Premier One Loft Race",
        "country": "GB", "region": "Greater Manchester", "city": "Salford",
        "season": 2027,
        "website": "https://northernpremieroneloftrace.com/",
        "rules_url": "https://northernpremieroneloftrace.com/rules/",
        "public_email": "johncrehan@hotmail.co.uk", "public_phone": "+44 7932 552626",
        "contact_email": "johncrehan@hotmail.co.uk", "language": "en",
        "currency": "GBP", "activation_fee": 1000, "capacity": 250,
        "prize_total": 120000, "prize_basis": "entries",
        "intake_from": "2027-02-01", "intake_to": "2027-04-01", "replacements_until": "2027-05-01",
        "summary_es": "One loft en Salford con 250 plazas, tres hot spots y una gran final que se vuela junto a la "
                      "carrera de pichones del Midlands National Flying Club.",
        "summary_en": "One loft race in Salford with 250 places, three hotspots and a grand final flown with the "
                      "Midlands National Flying Club young bird race.",
        "fees_note_es": "£1.000 por paloma: £500 de depósito al reservar y £500 al entregarla. Máximo 10 palomas por "
                        "participante. El palomar no publica su dirección exacta; la da a los inscritos.",
        "fees_note_en": "£1,000 per bird: £500 deposit when booking and £500 on delivery. Maximum 10 birds per "
                        "entrant. The exact loft address is given only to confirmed entrants.",
        "prize_note_es": "£120.000 calculados sobre 250 palomas pagadas; si entran menos, los premios bajan en "
                         "proporción. Las 100 primeras se subastan con un 20 % de comisión y el resto se reparte "
                         "50/50.",
        "prize_note_en": "£120,000 based on 250 paid entries; with fewer entries prizes drop in proportion. The top "
                         "100 birds are auctioned at 20% commission and the rest is split 50/50.",
        "events": [
            {"kind": "intake", "date": "2027-02-01", "date_to": "2027-04-01"},
            {"kind": "final", "name": "Gran final con la carrera de pichones del MNFC", "when": "temporada 2027"},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://northernpremieroneloftrace.com/rules/", "https://northernpremieroneloftrace.com/"],
            "notes": "Reglas 2027 leídas en su web: precio, capacidad, fondo de premios según inscripciones, fechas "
                     "de recepción y reemplazos, contacto del organizador. Faltan las fechas de los hot spots."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "internationales-upland-derby",
        "name": "Internationales Upland-Derby",
        "country": "DE", "region": "Hessen", "city": "Willingen",
        "postal_code": "34508",
        "season": 2027,
        "website": "https://uplandderby.de/",
        "manager": "Theo Stappert (presidente)",
        "public_email": "theostappert@t-online.de", "contact_email": "theostappert@t-online.de", "language": "en",
        "currency": "EUR", "activation_fee": 120,
        "summary_es": "Derby del club «Die Upländer» en Willingen (Hesse). La final 2027 es del 10 al 12 de "
                      "septiembre en el Weltcuport de Willingen.",
        "summary_en": "Derby run by the club «Die Upländer» in Willingen (Hesse). The 2027 final is 10–12 September "
                      "at the Willingen Weltcuport.",
        "fees_note_es": "120 € por paloma. La inscripción 2027 está completa desde el 5 de mayo de 2026.",
        "fees_note_en": "€120 per bird. 2027 entries have been full since 5 May 2026.",
        "events": [
            {"kind": "final", "name": "Final · Weltcuport Willingen", "date": "2027-09-10", "date_to": "2027-09-12"},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": True, "contact_ok": True,
            "sources": ["https://uplandderby.de/", "https://uplandderby.de/Ueber-uns/Impressum/",
                        "https://www.upland-derby.de/.cm4all/uproc.php/0/Ausschreibung%20UD%202027.pdf?cdp=a&_=1a18c18ef36"],
            "notes": "Portada: temporada 2027, 120 € por paloma, cupo lleno. Impressum: club «Die Upländer», 34508 "
                     "Willingen, info@upland-derby.de. El único teléfono es el del presidente y no se guarda."
                     " Emails verificados por Muse el 12-12-2026: info@upland-derby.de ya no aparece: la convocatoria "
                     "2027 da el email del presidente Theo Stappert. Las inscripciones se envían a "
                     "klauswegener9@gmail.com (formulario 2027).",
        },
    },
    {
        "kind": "club",
        "slug": "sans-peur-herent",
        "name": "Sans Peur Herent",
        "country": "BE", "region": "Vlaams-Brabant", "city": "Herent",
        "address": "Tildonksesteenweg 155a", "postal_code": "3020",
        "season": 2026,
        "website": "https://www.sanspeurherent.be/",
        "public_email": "sanspeurherent@hotmail.com", "contact_email": "sanspeurherent@hotmail.com", "language": "en",
        "affiliation": "KBDB/RFCB", "currency": "EUR",
        "summary_es": "Sociedad colombófila de Herent (Brabante flamenco) con local propio y calendario de vuelos "
                      "2026 publicado en su web.",
        "summary_en": "Pigeon racing club in Herent (Flemish Brabant) with its own clubhouse and a 2026 race "
                      "calendar on its website.",
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.sanspeurherent.be/"],
            "notes": "Local en Tildonksesteenweg 155a y email del club en su web. El inventario decía "
                     "info@sanspeurherent.be; la web da sanspeurherent@hotmail.com y es el que se usa. El "
                     "calendario 2026 es un PDF que no se leyó. Sin teléfono del club."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "club",
        "slug": "land-van-aalst-lede",
        "name": "Koninklijke Duivenmaatschappij Land van Aalst",
        "country": "BE", "region": "Oost-Vlaanderen", "city": "Lede",
        "address": "Langeweestraat 51", "postal_code": "9340",
        "season": 2026,
        "website": "https://www.lva-lede.be/",
        "public_email": "info@lva-lede.be", "public_phone": "+32 468 32 84 00",
        "contact_email": "info@lva-lede.be", "language": "en",
        "affiliation": "KBDB/RFCB", "combine": "Fondclub Denderstreek", "currency": "EUR",
        "summary_es": "Sociedad de Lede (Flandes Oriental). Temporada 2026 con primera carrera desde Noyon y fondo "
                      "hasta Barcelona, Argenton y La Souterraine.",
        "summary_en": "Club in Lede (East Flanders). 2026 season opened from Noyon, with long-distance races to "
                      "Barcelona, Argenton and La Souterraine.",
        "events": [
            {"kind": "race", "name": "Noyon (primera carrera)", "date": "2026-04-12"},
            {"kind": "race", "name": "Barcelona", "date": "2026-07-03"},
            {"kind": "race", "name": "Argenton", "date": "2026-08-15"},
            {"kind": "race", "name": "La Souterraine", "date": "2026-08-29"},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": True, "contact_ok": True,
            "sources": ["https://www.lva-lede.be/", "https://www.lva-lede.be/contact",
                        "https://www.lva-lede.be/_downloads/ce0f14476b28ac2745f82b98c8d2f723"],
            "notes": "Contacto: local, email y teléfono del local. Primera carrera 2026 en su portada; fechas de "
                     "fondo según el programa del Fondclub Denderstreek citado en el inventario."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "club",
        "slug": "union-1506-mont-saint-guibert",
        "name": "Club Colombophile de Mont-Saint-Guibert Union 1506",
        "country": "BE", "region": "Brabant wallon", "city": "Mont-Saint-Guibert",
        "season": 2026,
        "website": "https://www.union1506.be/",
        "rules_url": "https://www.union1506.be/wafx_res/Files/ITI_2026_D_170526.pdf",
        "public_email": "mont.st.guibert@union1506.be", "contact_email": "mont.st.guibert@union1506.be",
        "language": "en", "affiliation": "RFCB/KBDB (01506)", "currency": "EUR",
        "summary_es": "Sociedad de Mont-Saint-Guibert (Brabante valón). Enceste con reserva previa y vuelos de "
                      "velocidad a gran fondo (Barcelona, Perpiñán).",
        "summary_en": "Club in Mont-Saint-Guibert (Walloon Brabant). Basketing by prior booking and races from "
                      "sprint to extreme distance (Barcelona, Perpignan).",
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.union1506.be/"],
            "notes": "Nombre y email del club en su web. No publica la dirección del local; solo la ciudad. El "
                     "único teléfono de la página es de una venta de pichones de un particular y no se guarda. El "
                     "itinerario 2026 es un PDF que no se leyó."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "club",
        "slug": "npo-duivensportbond",
        "name": "Nederlandse Postduivenhouders Organisatie (NPO)",
        "country": "NL", "region": "Gelderland", "city": "Arnhem",
        "address": "Postbus 60102", "postal_code": "6800 JC",
        "season": 2026,
        "website": "https://www.duivensportbond.nl/",
        "public_email": "info@duivensportbond.nl", "public_phone": "+31 85 273 8210",
        "contact_email": "info@duivensportbond.nl", "language": "en", "currency": "EUR",
        "summary_es": "Federación nacional de Países Bajos. Los colombófilos entran por su club y su afdeling; la "
                      "NPO fija el programa nacional (Pau, Barcelona, Bergerac…).",
        "summary_en": "The Dutch national federation. Fanciers join through their club and afdeling; the NPO sets "
                      "the national programme (Pau, Barcelona, Bergerac…).",
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.duivensportbond.nl/digitalisering", "https://www.duivensportbond.nl/"],
            "notes": "Federación, no club local: se lista como club porque es el contacto oficial del país. "
                     "Apartado de correos, email y teléfono de la oficina en su web. Cuota 2026/2027 no publicada "
                     "en la página leída."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "club",
        "slug": "rpra",
        "name": "The Royal Pigeon Racing Association (RPRA)",
        "country": "GB", "region": "Gloucestershire", "city": "Stonehouse",
        "address": "Unit 35-41, Upper Mills Trading Estate", "postal_code": "GL10 2BJ",
        "season": 2026,
        "website": "https://www.rpra.org/",
        "contact_email": "chrissutton@rpra.org",
        "public_email": "racingsupport@rpra.org",
        "public_phone": "+44 1452 713529", "language": "en", "currency": "GBP",
        "summary_es": "Federación nacional de Inglaterra y Gales: anillas, registro de socios y reglamento oficial.",
        "summary_en": "National body for England and Wales: rings, membership and the official rule book.",
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.rpra.org/contact-us/",
                        "https://www.rpra.org/wp-content/uploads/2026/09/2026-RPRA-OFFICIAL-RULE-BOOK-1.pdf"],
            "notes": "Federación, no club local. Oficina y teléfono en su página de contacto. Los emails están "
                     "ocultos y remiten a un formulario, así que no hay email para el aviso."
                     " Emails verificados por Muse el 12-12-2026: Reglamento oficial 2026 (RPRA contacts): "
                     "racingsupport@rpra.org para consultas de carreras (se muestra) y chrissutton@rpra.org, del "
                     "director ejecutivo (a quién escribimos).",
        },
    },
    {
        "kind": "club",
        "slug": "verband-deutscher-brieftaubenzuechter",
        "name": "Verband Deutscher Brieftaubenzüchter e.V. (VDB)",
        "country": "DE", "region": "Nordrhein-Westfalen", "city": "Essen",
        "address": "Katernberger Str. 115", "postal_code": "45327",
        "season": 2026,
        "website": "https://www.brieftaube.de/",
        "contact_email": "verband@brieftaube.de",
        "public_email": "verband@brieftaube.de",
        "public_phone": "+49 201 872240", "language": "en", "currency": "EUR",
        "summary_es": "Federación nacional alemana. Agrupa los Regionalverbände y las Reisevereinigungen del país.",
        "summary_en": "The German national federation, grouping the country's regional associations and race "
                      "unions.",
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.brieftaube.de/impressum", "https://www.germany2026.de/en/privacy-policy"],
            "notes": "Federación, no club local. Dirección y teléfono del Impressum. El impressum no da email "
                     "general (el inventario decía verband@brieftaube.de; sin confirmar)."
                     " Emails verificados por Muse el 12-12-2026: Email del Verband en la política de privacidad de "
                     "su web oficial de la feria 2026 (germany2026.de).",
        },
    },
    {
        "kind": "one_loft",
        "slug": "parra-negra-canarias-olc",
        "name": "Parra Negra Canarias O.L.C.",
        "country": "ES", "region": "Las Palmas", "city": "Arucas",
        "address": "Pasaje Galileo n.º 49, El Cardonal", "postal_code": "35413",
        "season": 2026,
        "website": "https://www.oneloftchallenge.com/",
        "rules_url": "https://www.oneloftchallenge.com/bases/gran-canaria-olr",
        "public_email": "comunicaciones@oneloftchallenge.com", "contact_email": "comunicaciones@oneloftchallenge.com",
        "language": "es", "currency": "EUR", "activation_fee": 100,
        "prize_total": 40500, "prize_basis": "entries",
        "intake_from": "2026-03-01", "intake_to": "2026-08-30",
        "clocking": "Anilla electrónica",
        "summary_es": "One loft de Gran Canaria con pichones de 2026: dos hot spots sobre Tenerife y una final de "
                      "invierno desde La Palma (260 km) en marzo de 2027.",
        "summary_en": "One loft race in Gran Canaria for 2026 youngsters: two hotspots over Tenerife and a winter final "
                      "from La Palma (260 km) in March 2027.",
        "fees_note_es": "Equipo de 8 palomas (5 + 3 gratis) por 500 €. Activación: 100 € por paloma para la carrera "
                        "general y el As Paloma. Apadrinar una paloma cuesta 100 € (120 € después del 1.º o 2.º hot "
                        "spot). El transporte lo paga el participante.",
        "fees_note_en": "Team of 8 birds (5 + 3 free) for €500. Activation: €100 per bird for the main race and Ace "
                        "Pigeon. Sponsoring a bird costs €100 (€120 after the 1st or 2nd hotspot). Shipping is paid "
                        "by the entrant.",
        "prize_note_es": "Calculados sobre 2.000 palomas activadas: se pagan al 100 % con 1.000, al 50 % con 500 y al "
                         "25 % con 250. La web da 40.500 € en total, aunque la tabla de la final suma 33.500 €.",
        "prize_note_en": "Based on 2,000 activated birds: paid at 100% with 1,000, 50% with 500 and 25% with 250. The "
                         "site gives €40,500 in total, though the final table adds up to €33,500.",
        "rules_es": "Solo anillas oficiales de 2026. Se recomienda vacunar 15 días antes del envío.",
        "rules_en": "Official 2026 rings only. Vaccination 15 days before shipping is recommended.",
        "events": [
            {"kind": "intake", "date": "2026-03-01", "date_to": "2026-08-30"},
            {"kind": "hotspot", "name": "I Hot Spot · Tenerife", "distance_km": 90, "when": "temporada 2026-27"},
            {"kind": "hotspot", "name": "II Hot Spot · Puerto de la Cruz", "distance_km": 110, "when": "temporada 2026-27"},
            {"kind": "final", "name": "La Palma", "distance_km": 260, "when": "marzo de 2027"},
        ],
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.oneloftchallenge.com/bases/gran-canaria-olr"],
            "notes": "Bases 2026-27: palomar en Arucas, email, equipo y activación, recepción y premios según "
                     "activadas. La web es inconsistente (el menú dice «Edición 2024» y el total de premios no "
                     "cuadra con la tabla de la final). Hot spots sin fecha. No hay teléfono.",
        },
    },
    {
        "kind": "club",
        "slug": "real-federacion-colombofila-espanola",
        "name": "Real Federación Colombófila Española (RFCE)",
        "country": "ES", "region": "Madrid", "city": "Madrid",
        "address": "C/ Eloy Gonzalo, 34", "postal_code": "28010",
        "season": 2026,
        "website": "https://www.realfede.com/",
        "public_email": "rfce@realfede.com", "public_phone": "+34 914 48 88 42",
        "contact_email": "rfce@realfede.com", "language": "es", "affiliation": "FCI", "currency": "EUR",
        "summary_es": "Federación nacional de colombofilia de España: licencias, anillas, campeonatos nacionales y "
                      "exposición nacional. No es la federación de colombicultura (palomo deportivo).",
        "summary_en": "Spain's national racing pigeon federation: licences, rings, national championships and the "
                      "national show. Not the sporting-pigeon (colombicultura) federation.",
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.realfede.com/politica-de-privacidad/"],
            "notes": "Federación, no club local. Dirección, email y teléfono de su política de privacidad.",
        },
    },
    {
        "kind": "club",
        "slug": "federacio-columbofila-catalana",
        "name": "Federació Columbòfila Catalana de Coloms Missatgers",
        "country": "ES", "region": "Barcelona", "city": "Barcelona",
        "address": "Passatge del Taulat, 7", "postal_code": "08019",
        "season": 2026,
        "website": "https://www.colomsmissatgers.cat/",
        "public_email": "info@colomsmissatgers.cat", "public_phone": "+34 636 26 23 47",
        "contact_email": "info@colomsmissatgers.cat", "language": "es", "affiliation": "RFCE", "currency": "EUR",
        "summary_es": "Federación catalana de palomas mensajeras. Publica su plan de vuelos de otoño 2026.",
        "summary_en": "The Catalan racing pigeon federation. It publishes its autumn 2026 race plan.",
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.colomsmissatgers.cat/", "https://www.colomsmissatgers.cat/contacte/"],
            "notes": "Federación autonómica. Dirección, teléfono y email en su página de contacto (el enlace del "
                     "email apunta a una dirección de ejemplo; se usa el texto visible). Plan de vuelos de otoño "
                     "2026 enlazado en la portada.",
        },
    },
    {
        "kind": "club",
        "slug": "federacion-colombofila-comunidad-valenciana",
        "name": "Federación Colombófila de la Comunidad Valenciana",
        "country": "ES", "region": "Valencia", "city": "Paterna",
        "address": "C/ Isaac Peral i Caballero, 5, despacho 18 (Centre de l'Esport)",
        "season": 2026,
        "website": "https://www.colombofiliacv.es/",
        "public_email": "colombofiliacv@colombofiliacv.es", "contact_email": "colombofiliacv@colombofiliacv.es",
        "language": "es", "affiliation": "RFCE", "currency": "EUR",
        "summary_es": "Federación valenciana de palomas mensajeras, con campeonatos, exposiciones y planes de "
                      "carrera en su web. No es la federación de colombicultura.",
        "summary_en": "The Valencian racing pigeon federation, with championships, shows and race plans on its "
                      "website. Not the sporting-pigeon federation.",
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.colombofiliacv.es/", "https://presidencia.gva.es/es/web/deporte/federaciones-autonomicas"],
            "notes": "Federación autonómica. Dirección y email en su web; la web no dice el municipio y Paterna "
                     "sale del registro de federaciones de la Generalitat. Sin teléfono en la web.",
        },
    },
    {
        "kind": "club",
        "slug": "federacion-canaria-colombofilia",
        "name": "Federación Canaria de Colombofilia",
        "country": "ES", "region": "Las Palmas", "city": "Las Palmas de Gran Canaria",
        "address": "C/ León y Castillo, 26-28, 3.ª", "postal_code": "35003",
        "season": 2025,
        "website": "https://fedcancol.es/",
        "public_email": "federacioncanariadecolombofili@gmail.com",
        "contact_email": "federacioncanariadecolombofili@gmail.com", "language": "es", "currency": "EUR",
        "summary_es": "Federación autonómica de Canarias, con federaciones insulares y planes de vuelo entre islas, "
                      "alta mar y Sagres.",
        "summary_en": "The Canary Islands federation, with island federations and race plans between the islands, "
                      "open sea and Sagres.",
        "rules_es": "En Canarias se exige licencia canaria (Ley 4/2011). Su relación con la RFCE está en disputa: "
                    "conviene confirmar qué licencia y anillas valen antes de competir.",
        "rules_en": "The Canaries require a Canarian licence (Law 4/2011). Its relationship with the RFCE is "
                    "disputed: check which licence and rings are valid before racing.",
        "audit": {
            "date": AUDITED_2, "complete": True,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://fedcancol.es/"],
            "notes": "Federación autonómica. Dirección y email en su web; el teléfono es un marcador «+000 000 000» "
                     "y no se guarda. El inventario daba info@fedcancol.com, pero la web da el gmail. Último plan "
                     "de vuelos citado: 2025.",
        },
    },
    # ---------------------------------------------------------------- en auditoría: no se ven hasta completarlas
    {
        "kind": "one_loft", "slug": "sooner-challenge", "name": "Sooner Challenge",
        "country": "US", "region": "OK", "city": "Mead", "address": "729 Streetman Rd.", "postal_code": "73449",
        "season": 2026, "website": "https://www.soonerchallengeolr.com/", "public_phone": "+1 918 470 3337",
        "manager": "Rex Urbany",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.soonerchallengeolr.com/"],
            "notes": "Segunda lectura: su web solo tiene portada, venta de kits y un formulario de contacto. Las "
                     "carreras, los entrenamientos y el archivo están en WinCompanion, que no se lee de forma "
                     "automática. Sin costos ni email: avisarle con el mensaje del panel (fichas sin email)."
                     " Emails verificados por Muse el 12-12-2026: Sigue sin email publicado: solo teléfono y "
                     "formulario.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "avirings-derby-pro",
        "name": "AviRings Derby Pro",
        "country": "HU",
        "season": 2027,
        "website": "https://derby.avirings.com/",
        "public_phone": "+386 41 744 721",
        "contact_email": "info@avirings.com",
        "public_email": "info@avirings.com",
        "currency": "EUR",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://derby.avirings.com/en/page/tender", "https://derby.avirings.com/en/Page/SeasonInfo",
                        "https://derby.avirings.com/en/Blog/Index/team-optimization"],
            "notes": "Revisado de nuevo el 12-12-2026: la convocatoria de 2027 sigue sin publicar. Teléfono "
                     "público +386 41 744 721. La convocatoria («tender») de 2027 todavía no está publicada: la "
                     "web dice que se subirá en unas semanas. La de 2026 pedía 250 € por paloma y volaba cruzando Hungría, con tres carreras "
                     "de más de 500 km en septiembre. La web no da la dirección del palomar y muestra dos emails "
                     "distintos (derby@ e info@avirings.com). Volver a revisarla cuando salga la convocatoria."
                     " Emails verificados por Muse el 12-12-2026: Email vigente en su blog oficial 2026 "
                     "(derby@avirings.com era de 2022). El club publica su dirección en Odranci (Eslovenia), pero "
                     "el país de la ficha sigue siendo Hungría, donde vuela el derby. Pendiente de actualizar con "
                     "la convocatoria 2027.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "pattaya-international-pigeon-race",
        "name": "Pattaya International Pigeon Race (PIPR)",
        "country": "TH", "region": "Chonburi", "city": "Bang Lamung",
        "address": "99, Moo 5, Pong", "postal_code": "20150",
        "season": 2026,
        "website": "https://www.pattayaoneloftrace.com/en",
        "contact_email": "info@pattayaoneloftrace.com",
        "public_email": "info@pattayaoneloftrace.com",
        "public_phone": "+66 83 028 8999",
        "currency": "THB",
        "events": [
            {"kind": "activation", "name": "Qualifying Toss", "date": "2026-10-24", "distance_km": 100},
            {"kind": "hotspot", "name": "Hotspot 1", "date": "2026-12-06", "distance_km": 280},
            {"kind": "hotspot", "name": "Hotspot 2", "date": "2026-12-13", "distance_km": 330},
            {"kind": "hotspot", "name": "Hotspot 3", "date": "2026-12-20", "distance_km": 440},
            {"kind": "race", "name": "Semi-Final", "date": "2026-12-29", "distance_km": 540},
            {"kind": "final", "date": "2027-01-09", "distance_km": 600},
            {"kind": "race", "name": "X'tra Race", "date": "2027-01-19", "distance_km": 630},
        ],
        "audit": {
            "date": AUDITED, "complete": False,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": True, "contact_ok": True,
            "sources": ["https://www.pattayaoneloftrace.com/en",
                        "https://www.pattayaoneloftrace.com/storage/brochure/9th/English_compressed.pdf"],
            "notes": "Dirección, teléfonos y calendario 2026-2027 confirmados en su web. Los costos no están en la "
                     "página (remite a un folleto) y el email sale oculto. Además, sus términos (sección 2) piden "
                     "consentimiento por escrito para difundir su contenido: no publicar hasta que PIPR lo dé "
                     "(mismo criterio que docs/fuentes/registro-revisiones.md)."
                     " Emails verificados por Muse el 12-12-2026: Email en su folleto oficial 2024-2025, con los "
                     "mismos teléfonos que la web actual. Sirve para pedirles el permiso por escrito.",
        },
    },
    {
        "kind": "one_loft",
        "slug": "derby-costa-del-sol",
        "name": "Derby Internacional FCI Costa del Sol",
        "country": "ES", "region": "Málaga", "city": "Málaga",
        "address": "Polígono 24, Parcela 129, Camino del Mallorquín, Campanillas", "postal_code": "29590",
        "season": 2027,
        "website": "https://www.derbycostadelsol.com/",
        "public_email": "info@derbycostadelsol.com", "public_phone": "+34 603 283 543",
        "contact_email": "info@derbycostadelsol.com", "language": "es",
        "currency": "EUR", "prize_total": 150000,
        "events": [
            {"kind": "race", "name": "Semifinal · Almendralejo", "date": "2027-09-15", "distance_km": 310},
            {"kind": "final", "name": "Castelo Branco (Portugal)", "date": "2027-09-25", "distance_km": 430},
        ],
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.derbycostadelsol.com/", "https://derbycostadelsol.com/info-general/",
                        "https://derbycostadelsol.com/formulario-de-inscripcion/",
                        "https://www.realfede.com/wp-content/uploads/2023/12/Campeonato-Nacional-de-Derbys-2024-NORMATIVA.pdf",
                    ],
            "notes": "15.ª edición, verano 2027: palomar en Campanillas (Málaga), email y teléfono confirmados; "
                     "150.000 € en premios calculados sobre 2.000 palomas activadas, con 20.000 € garantizados al "
                     "primero de la final. Falta el precio de inscripción y activación por paloma (no está en la "
                     "web; el dossier enlazado es de 2026). Además la web se contradice: inscripción desde el 1 de "
                     "febrero en la portada y desde el 1 de marzo en info general, y fechas y sueltas distintas "
                     "en la tabla de premios. Preguntar al organizador antes de publicar."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    # ---------------------------------------------------------------- pistas de EE. UU. (ChatGPT/Muse) por completar
    {
        "kind": "club",
        "slug": "gulfcoast-homing-club", "season": 2026,
        "name": "Gulfcoast Homing Club",
        "country": "US", "region": "FL",
        "website": "https://www.gulfcoasthomingclub.com/",
        "contact_email": "penn122567@aol.com",
        "members": 200,
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.gulfcoasthomingclub.com/", "https://www.gulfcoasthomingclub.com/discover/",
                        "https://app.pigeon.org/clubs/gulfcoast-homing-club"],
            "notes": "La web dice que el club está «35 millas al norte de Tampa» y que tiene 200 socios, pero no da "
                     "ciudad, local ni cuota; el contacto es solo un formulario. Tiene el calendario de pichones "
                     "2026 en PDF. Falta la ciudad del local y la afiliación (enlaza a AU e IF sin decir a cuál "
                     "pertenece)."
                     " Emails verificados por Muse el 12-12-2026: Email del secretario Tony Lash en la ficha del club "
                     "en AU (app.pigeon.org). Es personal: solo para escribirles, no se muestra.",
        },
    },
    {
        "kind": "club",
        "slug": "greater-atlanta-racing-pigeon-club", "season": 2026,
        "name": "Greater Atlanta Racing Pigeon Club",
        "country": "US", "region": "GA",
        "website": "https://sites.google.com/view/garpc/home",
        "affiliation": "AU · Dixie Southern RPA", "combine": "Peach State Combine",
        "currency": "USD", "dues": 30,
        "events": [
            {"kind": "race", "name": "Thompson, GA", "date": "2026-09-19", "distance_miles": 100},
            {"kind": "race", "name": "Thompson, GA", "date": "2026-09-26", "distance_miles": 100},
            {"kind": "race", "name": "Kent's Corner, SC", "date": "2026-10-03", "distance_miles": 150},
            {"kind": "race", "name": "Kent's Corner, SC (Dixie)", "date": "2026-10-10", "distance_miles": 150},
            {"kind": "race", "name": "Lugoff, SC", "date": "2026-10-17", "distance_miles": 200},
            {"kind": "race", "name": "Lugoff, SC (Dixie)", "date": "2026-10-24", "distance_miles": 200},
            {"kind": "race", "name": "Florence, SC", "date": "2026-10-31", "distance_miles": 250},
            {"kind": "race", "name": "Lumberton, NC (Dixie)", "date": "2026-11-07", "distance_miles": 300},
            {"kind": "race", "name": "Selma, NC", "date": "2026-11-14", "distance_miles": 350},
        ],
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": False, "fees_ok": True, "calendar_ok": True, "contact_ok": False,
            "sources": ["https://sites.google.com/view/garpc/home",
                        "https://sites.google.com/view/garpc/membership-information/garpc-dues",
                        "https://sites.google.com/view/garpc/race-information/garpc-race-schedule",
                        "https://sites.google.com/view/garpc/contact-us"],
            "notes": "Club fundado en 1984, afiliado a AU y Dixie Southern, vuela con el Peach State Combine. Cuota "
                     "del club $30 (más $25 de AU; Dixie $3 y combine $2 si se vuela). Calendario de pichones 2026 "
                     "confirmado (distancias aproximadas). La página de contacto está vacía y el enceste es en la "
                     "casa de una socia: no se publica esa dirección. Falta un contacto del club y la ciudad."
                     " Emails verificados por Muse el 12-12-2026: Sin email: ni la web ni la federación publican uno.",
        },
    },
    {
        "kind": "club", "slug": "indianapolis-racing-pigeon-club", "season": 2026, "name": "Indianapolis Racing Pigeon Club",
        "country": "US", "region": "IN", "city": "Indianapolis", "website": "https://indyrpc.com/",
        "contact_email": "schrotz@yahoo.com",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://indyrpc.com/"],
            "notes": "Web sin actualizar desde noviembre de 2023. Los contactos son emails y teléfonos personales "
                     "de dos socios y las reuniones son en una casa particular: no se cargan. Publicar solo si el "
                     "club da un contacto propio y confirma que sigue activo."
                     " Emails verificados por Muse el 12-12-2026: La web da dos emails personales (Rick Schroder, "
                     "presidente: schrotz@yahoo.com; Don Adams: bethelpond@gmail.com). Se guarda el del presidente "
                     "solo para escribirles; no se muestra.",
        },
    },
    {
        "kind": "one_loft", "slug": "usa-pigeon-derby", "name": "USA Pigeon Derby",
        "country": "US", "website": "https://usapigeonderby.com/", "season": 2026,
        "public_phone": "+1 407 738 5111",
        "contact_email": "usapigeonderby@yahoo.com",
        "public_email": "usapigeonderby@yahoo.com",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://usapigeonderby.com/"],
            "notes": "Pista del inventario hecho con ChatGPT/Muse, sin leer aquí: según ese inventario, reglas 2026 "
                     "con activación $400 y capacidad 7500, pero sin contacto y con el lugar (St. Cloud, FL) "
                     "sacado de un directorio de terceros. Revisar su web."
                     " Emails verificados por Muse el 12-12-2026: Email y teléfonos (español +1 407 556 5076, inglés "
                     "+1 407 738 5111) en el pie de su web, con dirección en St. Cloud (FL).",
        },
    },
    {
        "kind": "one_loft", "slug": "savers-one-loft-race", "name": "Savers One Loft Race",
        "country": "US", "website": "https://www.saverspigeononeloft.com/", "season": 2026,
        "public_phone": "+1 925 698 9042",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.saverspigeononeloft.com/"],
            "notes": "Pista del inventario hecho con ChatGPT/Muse, sin leer aquí: percha $100 y activación $300 "
                     "(2026), sin contacto y con el lugar (Brentwood, CA) sacado de terceros. Revisar su web."
                     " Emails verificados por Muse el 12-12-2026: Sin email publicado: solo teléfono y dirección de "
                     "envío en Brentwood (CA).",
        },
    },
    {
        "kind": "one_loft", "slug": "orlando-golden-classic", "season": 2025, "name": "Orlando Golden Classic",
        "country": "US", "region": "FL", "website": "https://www.orlandogoldenclassic.com/",
        "manager": "Roby Delgado",
        "public_phone": "+1 321 900 1849",
        "contact_email": "orlandogoldenclassic@gmail.com",
        "public_email": "orlandogoldenclassic@gmail.com",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.orlandogoldenclassic.com/"],
            "notes": "Pista del inventario hecho con ChatGPT/Muse, sin leer aquí: solo hay reglas de 2025 y no "
                     "publica contacto. Esperar a las de 2026 o 2027."
                     " Emails verificados por Muse el 12-12-2026: Email, teléfono y Roby Delgado en el pie de su web.",
        },
    },
    {
        "kind": "one_loft", "slug": "big-andys-one-loft-challenge", "season": 2025,
        "name": "Big Andy's International One Loft Challenge",
        "country": "US", "region": "FL", "website": "https://www.bigandysoneloftrace.com/",
        "manager": "Big Andy",
        "public_phone": "+1 352 345 6613",
        "contact_email": "bigandysolr@gmail.com",
        "public_email": "BigAndysOLR@gmail.com",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.bigandysoneloftrace.com/",
                        "https://www.bigandysoneloftrace.com/amp/march-28-update"],
            "notes": "Pista del inventario hecho con ChatGPT/Muse, sin leer aquí: reglas de la temporada 11 "
                     "(recepción 2025), palomar en Brooksville (FL), email y teléfono públicos. Falta la "
                     "temporada 2026 o 2027."
                     " Emails verificados por Muse el 12-12-2026: Email y teléfono en el bloque de contactos de su "
                     "web (entrada de 2021; los folletos recientes solo dan teléfono y web).",
        },
    },
    {
        "kind": "one_loft", "slug": "beaver-creek-olr", "season": 2026, "name": "Beaver Creek OLR",
        "country": "US", "region": "IL", "website": "https://www.beavercreekoneloft.com/",
        "manager": "Craig Mackenzie",
        "public_phone": "+1 815 977 1684",
        "contact_email": "beavercreekoneloft@gmail.com",
        "public_email": "Beavercreekoneloft@gmail.com",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.beavercreekoneloft.com/race-details", "https://www.beavercreekoneloft.com/"],
            "notes": "Pista del inventario hecho con ChatGPT/Muse, sin leer aquí: palomar en Winnebago (IL), pero "
                     "las reglas no dicen de qué temporada son y no hay contacto. Revisar su web."
                     " Emails verificados por Muse el 12-12-2026: Contact Us de su web: Craig Mackenzie, Winnebago "
                     "(IL), teléfono y email.",
        },
    },
    {
        "kind": "one_loft", "slug": "jerrys-one-loft-race", "name": "Jerry's One Loft Race", "season": 2026,
        "country": "US", "region": "TX", "city": "Eagle Lake", "address": "1218 E Main St", "postal_code": "77434",
        "website": "https://www.jerrys1loftrace.com/", "public_email": "nadiatorres192012@gmail.com",
        "public_phone": "+1 346 775 0184", "contact_email": "nadiatorres192012@gmail.com", "language": "en",
        "currency": "USD", "perch_fee": 100, "capacity": 1500,
        "intake_from": "2026-02-15", "intake_to": "2026-05-31", "replacements_until": "2026-06-10",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.jerrys1loftrace.com/", "https://www.jerrys1loftrace.com/rules/main-race"],
            "notes": "Reglas 2026: percha $100 (6 por $500, 12 por $1,000), 1500 palomas, carreras en "
                     "noviembre-diciembre. Falta la activación: hay un botón de pago pero la página no dice "
                     "cuánto (el inventario de ChatGPT/Muse decía $300, sin confirmar)."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft", "slug": "golden-valley-one-loft-race", "name": "Golden Valley One Loft Race",
        "season": 2027, "country": "US", "region": "AZ", "website": "https://goldenvalleyolr.com/",
        "manager": "Danny Lopez Valdes",
        "public_phone": "+1 702 863 9284",
        "contact_email": "goldenvalleyolr@gmail.com",
        "public_email": "goldenvalleyolr@gmail.com",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://goldenvalleyolr.com/", "https://www.goldenvalleyolr.com/"],
            "notes": "Pista del inventario hecho con ChatGPT/Muse, sin leer aquí: recepción 2027 (1 de marzo a 31 "
                     "de julio) pero reglas de 2025. Puede ser el mismo organizador que «Golden Valley Late Hatch "
                     "Race» y «North Golden Valley OLR», que salen en WinCompanion: comprobar antes de crear otra."
                     " Emails verificados por Muse el 12-12-2026: Contacto de su web: Danny Lopez Valdes, teléfono y "
                     "email.",
        },
    },
    {
        "kind": "one_loft", "slug": "royal-cup-race", "name": "Royal Cup Race", "season": 2026,
        "country": "US", "region": "CA", "website": "https://royalcupraceolr.com/",
        "public_email": "ccsdrace@yahoo.com", "public_phone": "+1 619 454 7696",
        "contact_email": "ccsdrace@yahoo.com",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://royalcupraceolr.com/rules/", "https://royalcupraceolr.com/"],
            "notes": "Pista del inventario hecho con ChatGPT/Muse, sin leer aquí: reglas sin temporada ($200 "
                     "percha, $400 activación) y sin contacto. Revisar su web."
                     " Emails verificados por Muse el 12-12-2026: Dos emails distintos en su web: ccsdrace@yahoo.com "
                     "en la portada (la más reciente) y calclassic.olr@gmail.com en el formulario de inscripción de "
                     "2024. Se usa el de la portada, que es la fuente más reciente (decisión del 12-12-2026).",
        },
    },
    {
        "kind": "club", "slug": "west-san-jose-racing-pigeon-club", "name": "West San Jose Racing Pigeon Club",
        "season": 2026, "country": "US", "region": "CA", "city": "San Jose", "website": "https://www.wsrpc.com/",
        "affiliation": "AU · CSRPO", "combine": "Bay Cities Combine", "currency": "USD", "dues": 230,
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": True, "fees_ok": True, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://www.wsrpc.com/membership.html", "https://www.wsrpc.com/contact-us.html"],
            "notes": "Cuota anual $230 para quien vuela y $170 para quien no (incluye $30 de AU y $10 de CSRPO), "
                     "antes del 31 de enero; la página no dice de qué año. Da una dirección en San Jose sin decir "
                     "si es el local del club, y como contacto solo los teléfonos personales del presidente y el "
                     "vicepresidente: no se cargan. Falta un contacto del club. Ojo: no confundir con «West Side "
                     "Racing Pigeon Club», que sale en los pendientes."
                     " Emails verificados por Muse el 12-12-2026: Sin email del club: solo teléfonos personales de la "
                     "directiva.",
        },
    },
    {
        "kind": "club", "slug": "denver-international-ca-racing-pigeon-club",
        "name": "Denver International CA Racing Pigeon Club", "season": 2026,
        "country": "US", "region": "CO", "city": "Denver", "website": "https://www.denverica.com/",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://www.denverica.com/about-5"],
            "notes": "Pista del inventario hecho con ChatGPT/Muse, sin leer aquí: afiliado a AU, 44 socios en 2026 "
                     "y calendario 2026 en PDF; sin cuota, local ni contacto del club. Revisar su web."
                     " Emails verificados por Muse el 12-12-2026: Sin email del club: la web y el PDF de 2026 solo "
                     "dan teléfonos personales de la directiva.",
        },
    },
    # ---------------------------------------------------------------- pistas de Polonia y Taiwán por completar
    {
        "kind": "one_loft", "slug": "mwg-giewont", "name": "MWG Giewont", "season": 2027,
        "country": "PL", "region": "Małopolskie", "city": "Pyzówka", "address": "Podhalańska 60c",
        "postal_code": "34-404", "website": "https://mwggiewont.pl/", "public_email": "wggiewont@gmail.com",
        "public_phone": "+48 539 878 655", "contact_email": "wggiewont@gmail.com", "language": "en",
        "currency": "PLN",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://mwggiewont.pl/", "https://mwggiewont.pl/rules", "https://mwggiewont.pl/privacy"],
            "notes": "Dirección, email y teléfonos confirmados en su web; inscripciones de 2027 abiertas. Las "
                     "reglas y el calendario se cargan con JavaScript y no se pudieron leer. El inventario de "
                     "ChatGPT/Muse da 800 PLN o 200 EUR por paloma y una final FCI de 503 km, pero sacado de un "
                     "agregador (oneloftracingworldleague.com): confirmar en su web."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft", "slug": "enduro-one-loft-race", "name": "Enduro One Loft Race", "season": 2026,
        "country": "PL", "city": "Dąbrówka Osuchowska", "website": "https://www.enduroolr.com/", "currency": "PLN",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://enduroolr.com/wp-content/uploads/2025/11/Regulamin-2026.pdf"],
            "notes": "Pista del inventario hecho con ChatGPT/Muse: reglamento 2026 con percha de 200 PLN y "
                     "activación de 400 PLN, pero con fechas de recepción de 2025 (posible errata) y sin contacto. "
                     "Su web no respondió aquí: revisarla."
                     " Emails verificados por Muse el 12-12-2026: Sin email en su web ni en el reglamento 2026.",
        },
    },
    {
        "kind": "one_loft", "slug": "mwg-mazury", "name": "Międzynarodowy Wspólny Gołębnik Mazury", "season": 2027,
        "country": "PL", "city": "Popowo", "website": "http://www.mwgmazury.cba.pl/", "currency": "PLN",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["http://www.mwgmazury.cba.pl/", "https://mwgmazury.cba.pl/wyniki_2024.html",
                        "https://mwgmazury.cba.pl/trening_9_2024.html"],
            "notes": "Pista del inventario hecho con ChatGPT/Muse, sin leer aquí: temporada 2027, palomar en Popowo "
                     "(Grajewo), con email y teléfono, pero sin costos. Revisar su web."
                     " Emails verificados por Muse el 12-12-2026: Dos emails en su web con personas distintas: "
                     "mwgmazury@poczta.fm (Piotr Sipowicz, resultados 2024) y kontakt@mwgmazury.nazwa.pl (W. "
                     "Ziobroniewicz y S. Zieliński, entrenamientos 2024). No se carga ninguno hasta confirmar.",
        },
    },
    {
        "kind": "one_loft", "slug": "frankenderby", "name": "Frankenderby", "season": 2027,
        "country": "DE", "region": "Bayern", "city": "Leutenbach", "address": "Oberehrenbach 41",
        "postal_code": "91359", "website": "https://www.frankenderby-steger.de/",
        "manager": "Irene Steger",
        "public_phone": "+49 9199 696801",
        "public_email": "info@frankenderby-steger.de", "contact_email": "info@frankenderby-steger.de",
        "currency": "EUR",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.frankenderby-steger.de/",
                        "https://www.frankenderby-steger.de/pages/derby-infos/ausschreibung.php"],
            "notes": "Taubensport Steger, Oberehrenbach 41, Leutenbach; email del derby. La Ausschreibung de la web "
                     "es la de 2025 (140 € por paloma, premios según palomas entregadas, 50 % de reparto). La "
                     "edición 2026 terminó; falta la de 2027."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en la fuente oficial.",
        },
    },
    {
        "kind": "one_loft", "slug": "bremen-masters-olr", "name": "Bremen Masters OLR", "season": 2026,
        "country": "DE", "region": "Niedersachsen", "city": "Grasberg", "postal_code": "28879",
        "website": "https://www.bremenmastersolr.de/", "public_email": "info@bremenmastersolr.de",
        "manager": "Maik Miesner",
        "contact_email": "info@bremenmastersolr.de", "currency": "EUR", "capacity": 600,
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.bremenmastersolr.de/",
                        "https://www.bremenmastersolr.de/_downloads/a52dc0591f7936adebdbd04c337c4233"],
            "notes": "Pista del inventario ChatGPT/Muse, sin leer aquí: Grasberg, 600 palomas en 100 equipos, "
                     "email propio. Precio no publicado."
                     " Emails verificados por Muse el 12-12-2026: Email reconfirmado en las condiciones de "
                     "participación 2027 (organizador Maik Miesner).",
        },
    },
    {
        "kind": "one_loft", "slug": "uk-premier-one-loft-race", "name": "The UK Premier One Loft Race",
        "season": 2026, "country": "GB", "region": "Worcestershire", "city": "Birtsmorton",
        "website": "https://www.theukpremieroneloftrace.com/",
        "manager": "Jeremy Davies (loft manager)",
        "public_phone": "+44 7739 148679",
        "contact_email": "theukpremierolr@gmail.com",
        "public_email": "theukpremierolr@gmail.com",
        "postal_code": "WR13 6AS", "currency": "GBP",
        "rules_url": "https://sturgeon-bassoon-lp8g.squarespace.com/s/2TheUKPremierOneLoftRaceRules2026.pdf",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://sturgeon-bassoon-lp8g.squarespace.com/s/2TheUKPremierOneLoftRaceRules2026.pdf",
                        "https://www.theukpremieroneloftrace.com/race-rules"],
            "notes": "Pista del inventario: reglas 2026 en PDF (£155 por paloma, mitad palomar y mitad premios, "
                     "£30 de depósito). Sin email ni teléfono públicos localizados."
                     " Emails verificados por Muse el 12-12-2026: Web oficial encontrada: las reglas 2027 dan email, "
                     "teléfono y loft manager (Jeremy Davies).",
        },
    },
    {
        "kind": "one_loft", "slug": "autumn-ace-pigeon-challenge", "name": "Autumn Ace Pigeon Challenge",
        "season": 2026, "country": "GB", "region": "Cornwall", "city": "Liskeard", "postal_code": "PL14 5RN",
        "website": "https://www.autumnaceolr.co.uk/", "public_email": "AutumnAcePigeons@Outlook.com",
        "manager": "Lee & Stacy Luscombe",
        "public_phone": "+44 7920 584822",
        "contact_email": "AutumnAcePigeons@Outlook.com", "currency": "GBP",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.autumnaceolr.co.uk/enter.html"],
            "notes": "Pista del inventario: palomar en Pensilva (Liskeard) y email propio; precios 2026 sin "
                     "publicar."
                     " Emails verificados por Muse el 12-12-2026: Email publicado en su página de inscripción, con el "
                     "teléfono del palomar.",
        },
    },
    {
        "kind": "club", "slug": "scottish-national-flying-club", "name": "Scottish National Flying Club (SNFC)",
        "season": 2026, "country": "GB", "region": "Scotland", "website": "https://snfc.online/",
        "contact_email": "secretary@snfc.co.uk",
        "public_email": "secretary@snfc.co.uk",
        "currency": "GBP", "dues": 45,
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": False, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://snfc.online/rules/",
                        "https://snfc.online/wp-content/uploads/2026/01/Non-Member-Inland-Only-Form-1.pdf"],
            "notes": "Reglas: abierto a palomares de Escocia socios de la SHU, cuota £45 al año y £6 de entrada. El "
                     "email está oculto y el único contacto es el teléfono personal de la secretaria (no se "
                     "guarda). Falta un email del club y una sede."
                     " Emails verificados por Muse el 12-12-2026: Email de la secretaría en el formulario oficial "
                     "2026 (secretaria Donna Thomson).",
        },
    },
    {
        "kind": "club", "slug": "north-road-championship-club", "name": "North Road Championship Club (NRCC)",
        "season": 2026, "country": "GB", "website": "https://www.nrcc.org.uk/", "currency": "GBP",
        "contact_email": "admin@nrcc.org.uk",
        "public_email": "admin@nrcc.org.uk",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.nrcc.org.uk/where-we-are/",
                        "https://nrcc.org.uk/wp-content/uploads/2026/05/2026_Handboook_web_TP.pdf"],
            "notes": "Programa 2025 (Dunbar a Lerwick) y 30 % de premios garantizados en su web, pero sin email "
                     "visible ni sede. El inventario daba admin@nrcc.org.uk y Dereham: sin confirmar."
                     " Emails verificados por Muse el 12-12-2026: Email de la secretaría en el handbook oficial 2026 "
                     "(Mrs Dilys King).",
        },
    },
    {
        "kind": "club", "slug": "british-barcelona-club", "name": "British Barcelona Club", "season": 2027,
        "country": "GB", "website": "https://britishbarcelonaclub.com/", "currency": "GBP",
        "contact_email": "secretary@britishbarcelonaclub.com",
        "public_email": "secretary@britishbarcelonaclub.com",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://britishbarcelonaclub.com/", "https://britishbarcelonaclub.com/committee_rules.shtml",
                        "http://britishbarcelonaclub.com/comm_rules/committee.pdf"],
            "notes": "La web enlaza el programa 2027 pero las páginas leídas no muestran email ni sede. El "
                     "inventario daba secretary@britishbarcelonaclub.com (Southampton): sin confirmar."
                     " Emails verificados por Muse el 12-12-2026: Email de la secretaría en el handbook 2026 de su "
                     "web (Clare Norman).",
        },
    },
    {
        "kind": "club", "slug": "kbdb-rfcb", "name": "KBDB / RFCB (Bélgica)", "season": 2026,
        "country": "BE", "region": "Vlaams-Brabant", "city": "Halle", "website": "https://www.kbdb.be/",
        "public_phone": "+32 2 537 62 11",
        "contact_email": "nationaal@kbdb.be",
        "public_email": "nationaal@kbdb.be",
        "currency": "EUR",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.kbdb.be/", "https://www.kbdb.be/contact", "https://www.kbdb.be/contact-2/"],
            "notes": "Federación nacional. La página de contacto se carga con JavaScript y no se pudo leer. El "
                     "inventario daba Gaasbeeksesteenweg 52-54, Halle, y nationaal@kbdb.be: sin confirmar."
                     " Emails verificados por Muse el 12-12-2026: Email y teléfono en su página de contacto oficial.",
        },
    },
    {
        "kind": "club", "slug": "afdeling-zuidwest", "name": "Afdeling Zuidwest (NPO)", "season": 2026,
        "country": "NL", "region": "Noord-Brabant", "city": "Rucphen", "website": "https://www.afdelingzuidwest.nl/",
        "contact_email": "secretariaat@afdelingzuidwest.nl",
        "public_email": "secretariaat@afdelingzuidwest.nl",
        "currency": "EUR",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.afdelingzuidwest.nl/"],
            "notes": "La web no deja leer su robots.txt y no se abrió. El inventario daba el centro de transporte "
                     "(Gastelsebaan 21a, Rucphen), secretariaat@afdelingzuidwest.nl y cuota 2026 de 34 €."
                     " Emails verificados por Muse el 12-12-2026: Email de la secretaría en el pie de su web (P. van "
                     "Kastel).",
        },
    },
    {
        "kind": "club", "slug": "de-luchtpost-boxtel", "name": "PV De Luchtpost (Boxtel)", "season": 2026,
        "country": "NL", "region": "Noord-Brabant", "city": "Boxtel", "website": "http://www.deluchtpost.nl/",
        "public_phone": "+31 411 688 588",
        "contact_email": "pvdeluchtpost@hotmail.com",
        "public_email": "pvdeluchtpost@hotmail.com",
        "currency": "EUR",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["http://www.deluchtpost.nl/contact.htm"],
            "notes": "La web no deja leer su robots.txt y no se abrió. El inventario daba clubgebouw en "
                     "Molenwijkseweg 3A y pvdeluchtpost@hotmail.com."
                     " Emails verificados por Muse el 12-12-2026: Email y teléfono del clubgebouw en su página de "
                     "contacto.",
        },
    },
    {
        "kind": "one_loft", "slug": "europa-master-pigeons-winter-race", "language": "es", "name": "Europa Master Pigeons Winter Race",
        "season": 2026, "country": "ES", "website": "https://europamasterpigeons.com/",
        "public_email": "office@europamasterpigeons.com", "contact_email": "office@europamasterpigeons.com",
        "currency": "EUR", "activation_fee": 100,
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": False, "fees_ok": True, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://europamasterpigeons.com/"],
            "notes": "Web: «Winter Race 2026/2027, Spain», equipo de 12 por 500 € + 150 € de transporte o 50 € por "
                     "paloma, activación 100 €, recogidas 20 de septiembre y 20 de octubre de 2026, premios con "
                     "ajuste si hay más de 1.100 activadas. La dirección que da la web es la del palomar de Rumanía; "
                     "falta saber dónde está el palomar de invierno en España (el inventario decía Coria del Río).",
        },
    },
    {
        "kind": "club", "slug": "federacion-andaluza-colombofilia", "language": "es", "name": "Federación Andaluza de Colombofilia",
        "season": 2026, "country": "ES", "region": "Sevilla", "city": "Salteras", "postal_code": "41909",
        "website": "https://wp-fcandalucia.fcandalucia.es/", "currency": "EUR",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://wp-fcandalucia.fcandalucia.es/"],
            "notes": "Federación autonómica, temporada 2026 en su web. Sede en el mapa (C/ Baleares, nave 17, Pol. "
                     "Los Llanos, Salteras), pero sin email ni teléfono visibles.",
        },
    },
    {
        "kind": "club", "slug": "reial-club-columbofil-de-catalunya", "language": "es", "name": "Reial Club Columbòfil de Catalunya",
        "season": 2025, "country": "ES", "region": "Barcelona", "city": "Sant Julià de Vilatorta",
        "website": "https://www.coloms.cat/",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://www.coloms.cat/"],
            "notes": "La portada no trae contacto y su temporada más reciente es 2021. El inventario daba "
                     "info@coloms.cat (de un PDF de 2023) y carreras 2025 en Topigeon.",
        },
    },
    {
        "kind": "club", "slug": "mensaxeiras-de-cambre", "language": "es", "name": "Club Colombófilo Mensaxeiras de Cambre",
        "season": 2026, "country": "ES", "region": "A Coruña", "city": "Cambre",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://cambre.es/clubes-deportivos-activos-do-municipio/"],
            "notes": "Pista: el Concello de Cambre lo lista como club activo con mensaxeirascambre@hotmail.com. "
                     "No tiene web propia; confirmar el email con el club.",
        },
    },
    {
        "kind": "club", "slug": "federacion-colombofila-galega", "language": "es", "name": "Federación Colombófila Galega",
        "season": 2026, "country": "ES", "region": "A Coruña", "city": "Santiago de Compostela",
        "website": "https://fcgalega.com/",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://fcgalega.com/wp-content/uploads/2024/09/MIEMBROS-COMISION-DEPORTIVA-2023-2026.pdf"],
            "notes": "Pista: un PDF de su web (comisión 2023-2026) da sede en Plaza de León 1, Santiago, y "
                     "secretariafcgalega@gmail.com. Sin leer aquí.",
        },
    },
    {
        "kind": "club", "slug": "federacion-colombofila-de-cuba", "name": "Federación Colombófila de Cuba (FCC)", "season": 2026,
        "country": "CU", "region": "La Habana", "city": "La Habana", "language": "es",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://www.EcuRed.cu/Federaci%C3%B3n_Colomb%C3%B3fila_de_Cuba"],
            "notes": "Sin web propia. EcuRed y Páginas Amarillas dan sede en Escobar 104 (Centro Habana) y un teléfono sin fecha. Casi 8.000 miembros (prensa, dic. 2025). Hace falta un contacto oficial vigente.",
        },
    },
    {
        "kind": "one_loft", "slug": "derby-del-yayabo", "name": "Derby del Yayabo", "season": 2026,
        "country": "CU", "region": "Sancti Spíritus", "city": "Sancti Spíritus", "language": "es",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://www.pampa.live/derby_loft.php?lang=es&idDerby=94&seasonID=4"],
            "notes": "Activo en PAMPA.live en 2026. El cartel 2025 (4.500 CUP por paloma) solo está en grupos de Facebook. Sin web ni email.",
        },
    },
    {
        "kind": "one_loft", "slug": "derby-sancti-spiritus", "name": "Derby Sancti Spíritus", "season": 2026,
        "country": "CU", "region": "Sancti Spíritus", "city": "Sancti Spíritus", "language": "es",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["http://pampa.live/derby_race.php?idDerby=25&seasonID=12&raceID=261001169017"],
            "notes": "Gran final Moa (489 km) el 2 de octubre de 2026 en PAMPA.live. La convocatoria 2027 solo está en un Facebook personal.",
        },
    },
    {
        "kind": "one_loft", "slug": "derby-ciego-de-avila", "name": "Derby Ciego de Ávila", "season": 2026,
        "country": "CU", "region": "Ciego de Ávila", "city": "Ciego de Ávila", "language": "es",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["http://pampa.live/derby_race.php?idDerby=29&seasonID=12&raceID=261206140239"],
            "notes": "Gran final Maisí (508 km) el 7 de diciembre de 2026 en PAMPA.live. Sin costos, web ni email.",
        },
    },
    {
        "kind": "one_loft", "slug": "derby-bayamo-granma", "name": "Derby Bayamo Granma", "season": 2026,
        "country": "CU", "region": "Granma", "city": "Bayamo", "language": "es",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://pampa.live/derby_race.php?idDerby=101&seasonID=2&raceID=261203037221"],
            "notes": "Final Aguada de Pasajeros (490 km) el 4 de diciembre de 2026 en PAMPA.live. La 2.ª edición (4.000 palomas) solo está en Facebook.",
        },
    },
    {
        "kind": "one_loft", "slug": "holguin-olr", "name": "Holguín One Loft Race Derby", "season": 2026,
        "country": "CU", "region": "Holguín", "city": "Holguín", "language": "es",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://www.facebook.com/permalink.php?story_fbid=pfbid0YpKgYEreZpFnrKju8S9LT9mHwKmnvB4Lff3KucULiGVJejWT5muoY7sB3MFp7Gi8l&id=61575890261586"],
            "notes": "Plan de vuelos 2026 en su página de Facebook (10 a 510 km). Sin costos ni contacto oficial.",
        },
    },
    {
        "kind": "one_loft", "slug": "derby-la-villa-del-undoso", "name": "Derby La Villa del Undoso", "season": 2026,
        "country": "CU", "region": "Villa Clara", "city": "Sagua la Grande", "language": "es",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://www.facebook.com/reel/1198998272800563/"],
            "notes": "Su página de Facebook confirma sede en Sagua la Grande. Los costos 2027 solo circulan en grupos y no cuadran entre sí.",
        },
    },
    {
        "kind": "one_loft", "slug": "del-toro-pigeons-derby-loft", "name": "Del Toro Pigeons Derby Loft", "season": 2026,
        "country": "CU", "region": "Santiago de Cuba", "city": "Santiago de Cuba", "language": "es",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["http://pampa.live/derby_race.php?idDerby=85&seasonID=1&raceID=261003096252"],
            "notes": "Activo en PAMPA.live en 2026. La convocatoria 2027 (equipos de 10, 2.000 plazas) no se pudo abrir.",
        },
    },
]
