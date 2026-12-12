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
            ],
            "notes": "Serie 2027. La portada dice que se corre en Zimbabue; la ciudad no aparece en una dirección "
                     "postal, sale del nombre de la carrera y de sus noticias («birds still at Victoria Falls»). "
                     "No publica capacidad, teléfono ni las fechas de los hot spots. No dice si los premios están "
                     "garantizados: se deja sin indicar. Las palomas entran por agentes de cada país.",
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
                     "terminar: volver a revisarla antes de abrir la recepción.",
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
                     "Siguen sin fecha las carreras y la temporada 2027 no está publicada.",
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
                     "carrera de 500 millas y distancia de la carrera 2 de La Guerrera): no se publican.",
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
                        "https://www.flyingdpigeonfuturity.com/prizes"],
            "notes": "No es un one loft de percha y activación sino de franquicias: sus costos van en la nota. "
                     "La portada fija la carrera en enero de 2027 sin día; la página de calendario sigue con la "
                     "de enero de 2026. Los premios de 2024-2025 están en una imagen que no se pudo leer. 200 "
                     "franquicias como máximo (3 palomas cada una), no una capacidad de palomas publicada.",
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
                        "https://whodareswinsrace.com/contact/", "https://whodareswinsrace.com/prize-money/"],
            "notes": "Temporada 2027 según reglas y programa (los días de la semana cuadran con 2027). La portada "
                     "sigue con los datos de 2026 (recepción en febrero-abril y final desde Falaise): se usan las "
                     "reglas. Premios de la final sin cifras todavía. El formulario de inscripción 2027 es una "
                     "imagen que no se pudo leer.",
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
                        "https://tarheelclassicrace.com/contact"],
            "notes": "Ahora tiene web propia (antes solo se veía en WinCompanion). Reglas 2026, dirección del "
                     "palomar en Enfield (no Rocky Mount, como decía una noticia de 2025), email y teléfonos del "
                     "responsable del palomar y de la oficina. Las carreras no publican distancias ni fechas, "
                     "salvo la final tentativa. Pista inicial: inventario hecho con ChatGPT/Muse.",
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
                     "responsable, capacidad ni total de premios. Pista inicial: inventario hecho con ChatGPT/Muse.",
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
                     "100 millas) no se carga como evento. Pista inicial: inventario hecho con ChatGPT/Muse.",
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
            "sources": ["https://alabamaslammerolr.com/", "https://alabamaslammerolr.com/rules"],
            "notes": "Reglas 2027. La portada todavía dice recepción del 15 de febrero al 31 de mayo; se usan las "
                     "reglas (1 de enero al 1 de mayo). Carreras en octubre, sin día. Pista inicial: inventario "
                     "hecho con ChatGPT/Muse.",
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
            "sources": ["https://kankakeeperch.com/", "https://kankakeeperch.com/rules/main-rules"],
            "notes": "Reglas 2027 (la web también conserva las de 2026). Sin días de carrera ni total de premios. "
                     "Pista inicial: inventario hecho con ChatGPT/Muse.",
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
                     "automática. Sin costos ni email: avisarle con el mensaje del panel (fichas sin email).",
        },
    },
    {
        "kind": "one_loft",
        "slug": "avirings-derby-pro",
        "name": "AviRings Derby Pro",
        "country": "HU",
        "season": 2027,
        "website": "https://derby.avirings.com/",
        "currency": "EUR",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://derby.avirings.com/en/page/tender", "https://derby.avirings.com/en/Page/SeasonInfo"],
            "notes": "Revisado de nuevo el 12-12-2026: la convocatoria de 2027 sigue sin publicar. Teléfono "
                     "público +386 41 744 721. La convocatoria («tender») de 2027 todavía no está publicada: la "
                     "web dice que se subirá en unas semanas. La de 2026 pedía 250 € por paloma y volaba cruzando Hungría, con tres carreras "
                     "de más de 500 km en septiembre. La web no da la dirección del palomar y muestra dos emails "
                     "distintos (derby@ e info@avirings.com). Volver a revisarla cuando salga la convocatoria.",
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
            "sources": ["https://www.pattayaoneloftrace.com/en"],
            "notes": "Dirección, teléfonos y calendario 2026-2027 confirmados en su web. Los costos no están en la "
                     "página (remite a un folleto) y el email sale oculto. Además, sus términos (sección 2) piden "
                     "consentimiento por escrito para difundir su contenido: no publicar hasta que PIPR lo dé "
                     "(mismo criterio que docs/fuentes/registro-revisiones.md).",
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
                        "https://derbycostadelsol.com/formulario-de-inscripcion/"],
            "notes": "15.ª edición, verano 2027: palomar en Campanillas (Málaga), email y teléfono confirmados; "
                     "150.000 € en premios calculados sobre 2.000 palomas activadas, con 20.000 € garantizados al "
                     "primero de la final. Falta el precio de inscripción y activación por paloma (no está en la "
                     "web; el dossier enlazado es de 2026). Además la web se contradice: inscripción desde el 1 de "
                     "febrero en la portada y desde el 1 de marzo en info general, y fechas y sueltas distintas "
                     "en la tabla de premios. Preguntar al organizador antes de publicar.",
        },
    },
    # ---------------------------------------------------------------- pistas de EE. UU. (ChatGPT/Muse) por completar
    {
        "kind": "club",
        "slug": "gulfcoast-homing-club", "season": 2026,
        "name": "Gulfcoast Homing Club",
        "country": "US", "region": "FL",
        "website": "https://www.gulfcoasthomingclub.com/",
        "members": 200,
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://www.gulfcoasthomingclub.com/", "https://www.gulfcoasthomingclub.com/discover/"],
            "notes": "La web dice que el club está «35 millas al norte de Tampa» y que tiene 200 socios, pero no da "
                     "ciudad, local ni cuota; el contacto es solo un formulario. Tiene el calendario de pichones "
                     "2026 en PDF. Falta la ciudad del local y la afiliación (enlaza a AU e IF sin decir a cuál "
                     "pertenece).",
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
                     "casa de una socia: no se publica esa dirección. Falta un contacto del club y la ciudad.",
        },
    },
    {
        "kind": "club", "slug": "indianapolis-racing-pigeon-club", "season": 2026, "name": "Indianapolis Racing Pigeon Club",
        "country": "US", "region": "IN", "city": "Indianapolis", "website": "https://indyrpc.com/",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": True, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://indyrpc.com/"],
            "notes": "Web sin actualizar desde noviembre de 2023. Los contactos son emails y teléfonos personales "
                     "de dos socios y las reuniones son en una casa particular: no se cargan. Publicar solo si el "
                     "club da un contacto propio y confirma que sigue activo.",
        },
    },
    {
        "kind": "one_loft", "slug": "usa-pigeon-derby", "name": "USA Pigeon Derby",
        "country": "US", "website": "https://usapigeonderby.com/", "season": 2026,
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://usapigeonderby.com/"],
            "notes": "Pista del inventario hecho con ChatGPT/Muse, sin leer aquí: según ese inventario, reglas 2026 "
                     "con activación $400 y capacidad 7500, pero sin contacto y con el lugar (St. Cloud, FL) "
                     "sacado de un directorio de terceros. Revisar su web.",
        },
    },
    {
        "kind": "one_loft", "slug": "savers-one-loft-race", "name": "Savers One Loft Race",
        "country": "US", "website": "https://www.saverspigeononeloft.com/", "season": 2026,
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://www.saverspigeononeloft.com/"],
            "notes": "Pista del inventario hecho con ChatGPT/Muse, sin leer aquí: percha $100 y activación $300 "
                     "(2026), sin contacto y con el lugar (Brentwood, CA) sacado de terceros. Revisar su web.",
        },
    },
    {
        "kind": "one_loft", "slug": "orlando-golden-classic", "season": 2025, "name": "Orlando Golden Classic",
        "country": "US", "region": "FL", "website": "https://www.orlandogoldenclassic.com/",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://www.orlandogoldenclassic.com/"],
            "notes": "Pista del inventario hecho con ChatGPT/Muse, sin leer aquí: solo hay reglas de 2025 y no "
                     "publica contacto. Esperar a las de 2026 o 2027.",
        },
    },
    {
        "kind": "one_loft", "slug": "big-andys-one-loft-challenge", "season": 2025,
        "name": "Big Andy's International One Loft Challenge",
        "country": "US", "region": "FL", "website": "https://www.bigandysoneloftrace.com/",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://www.bigandysoneloftrace.com/"],
            "notes": "Pista del inventario hecho con ChatGPT/Muse, sin leer aquí: reglas de la temporada 11 "
                     "(recepción 2025), palomar en Brooksville (FL), email y teléfono públicos. Falta la "
                     "temporada 2026 o 2027.",
        },
    },
    {
        "kind": "one_loft", "slug": "beaver-creek-olr", "season": 2026, "name": "Beaver Creek OLR",
        "country": "US", "region": "IL", "website": "https://www.beavercreekoneloft.com/",
        "audit": {
            "date": AUDITED_2, "complete": False,
            "site_ok": False, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://www.beavercreekoneloft.com/race-details"],
            "notes": "Pista del inventario hecho con ChatGPT/Muse, sin leer aquí: palomar en Winnebago (IL), pero "
                     "las reglas no dicen de qué temporada son y no hay contacto. Revisar su web.",
        },
    },
]
