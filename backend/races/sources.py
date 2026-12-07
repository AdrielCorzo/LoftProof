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
        "note": (
            f"Revisado {REVIEWED}: no se pudo leer robots.txt y no hay página de términos visible. "
            "Desactivada hasta confirmar robots.txt y pedir permiso al organizador."
        ),
    },
]
