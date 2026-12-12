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
    # ---------------------------------------------------------------- en auditoría: no se ven hasta completarlas
    {
        "kind": "one_loft",
        "slug": "tar-heel-classic",
        "name": "Tar Heel Classic One Loft Race",
        "country": "US", "region": "NC", "city": "Rocky Mount",
        "season": 2025,
        "currency": "USD", "perch_fee": 150, "activation_fee": 375, "prize_total": 300000, "prize_basis": "entries",
        "clocking": "Benzing One Loft Race",
        "audit": {
            "date": AUDITED, "complete": False,
            "site_ok": False, "place_ok": True, "fees_ok": False, "calendar_ok": False, "contact_ok": False,
            "sources": ["https://auctions.bestpigeons.com/news-and-videos/tarheel-classic-one-loft-race_11261"],
            "notes": "Los únicos datos legibles son de la temporada 2025 (final prevista el 30-11-2025): percha "
                     "$150, activación $375 y $300,000 en premios calculados sobre 1000 activaciones. Su página "
                     "actual está en WinCompanion, que no permite la lectura automática. Falta confirmar costos, "
                     "fechas y contacto de la temporada 2027: leer la página en el navegador y completarla en el "
                     "panel, o esperar a que responda el organizador.",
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
            "date": AUDITED, "complete": False,
            "site_ok": True, "place_ok": False, "fees_ok": False, "calendar_ok": False, "contact_ok": True,
            "sources": ["https://derby.avirings.com/en/page/tender", "https://derby.avirings.com/en/Page/SeasonInfo"],
            "notes": "La convocatoria («tender») de 2027 todavía no está publicada: la web dice que se subirá en "
                     "unas semanas. La de 2026 pedía 250 € por paloma y volaba cruzando Hungría, con tres carreras "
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
]
