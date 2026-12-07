"""Fuentes de resultados revisadas (robots.txt y términos). Cada una lleva la evidencia y la fecha de revisión.

Regla acordada: se activa solo si robots.txt lo permite y los términos no prohíben la extracción.
Las fuentes sin revisar completa quedan desactivadas hasta que alguien confirme el permiso.
"""
REVIEWED = "2026-12-06"

SOURCES = [
    {
        "name": "Victoria Falls World Challenge Pigeon Race",
        "base_url": "https://www.victoriafallswcpr.com",
        "check_url": "https://www.victoriafallswcpr.com/results.php",
        "enable": True,
        "policy_urls": {
            "robots": "https://www.victoriafallswcpr.com/robots.txt",
            "terms": "https://www.victoriafallswcpr.com/terms.php",
        },
        # Temporadas en el desplegable seasonId (la web la recuerda en una cookie de sesión); cada evento lleva
        # su enlace «Results» (results.php?opt=1&id=…). Revisado en el servidor el 2026-12-06.
        "config": {
            "crawl": {
                "list_url": "https://www.victoriafallswcpr.com/results.php?opt=1",
                "season_field": "seasonId",
                "results_href": "opt=1&id=",
                "country": "ZW",
                "race_prefix": "Victoria Falls",
            },
        },
        "note": (
            f"Revisado {REVIEWED}: robots.txt (User-agent: *) solo bloquea /agent/, /fancier/, /admin/, /includes/ y "
            "carpetas técnicas; /results.php y /news.php están permitidos. Los términos "
            "(https://www.victoriafallswcpr.com/terms.php) no dicen nada sobre scraping ni reutilización de resultados. "
            "Las tablas incluyen anilla (Final, Super Ace, Grand Average)."
        ),
    },
    {
        "name": "AviRings Derby Pro",
        "base_url": "https://derby.avirings.com",
        "check_url": "https://derby.avirings.com/en/Results",
        "enable": False,
        "policy_urls": {"robots": "https://derby.avirings.com/robots.txt"},
        "note": (
            f"Revisado {REVIEWED}: no se pudo leer robots.txt y no hay página de términos visible. "
            "Desactivada hasta confirmar robots.txt y pedir permiso al organizador."
        ),
    },
    {
        "name": "Pattaya International Pigeon Race (PIPR)",
        "base_url": "https://www.pattayaoneloftrace.com",
        "check_url": "https://www.pattayaoneloftrace.com/en/flight",
        "enable": False,
        "policy_urls": {
            "robots": "https://www.pattayaoneloftrace.com/robots.txt",
            "terms": "https://www.pattayaoneloftrace.com/en/terms",
            "privacy": "https://www.pattayaoneloftrace.com/en/privacy",
        },
        "note": (
            f"Revisado {REVIEWED}: robots.txt no bloquea nada. Los términos (/en/terms) no mencionan scraping, pero la "
            "sección 2 (Propiedad Intelectual) protege el contenido y exige consentimiento previo por escrito de PIPR "
            "para difundirlo; no aclaran que se puedan scrapear los resultados. Además, las tablas de resultados se "
            "cargan con JavaScript (sin filas en el HTML). Desactivada. Si hay una disputa con la fuente, se elimina "
            "la información importada de ella."
        ),
    },
]
