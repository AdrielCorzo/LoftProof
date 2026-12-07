# Registro de revisiones de fuentes de resultados

Criterio acordado: se importa solo si robots.txt lo permite **y** los términos no dicen nada que lo prohíba. Si hay
una disputa con una fuente, se elimina la información importada de ella. Las copias de las políticas se guardan con
`python manage.py archivar_politicas` (carpeta `politicas_fuentes/` con huella SHA-256).

Revisión del 2026-12-06 (lecturas con un servicio de copias guardadas; se vuelven a comprobar en vivo desde el servidor).

| Fuente | robots.txt | Términos | Resultados | Estado |
|---|---|---|---|---|
| Victoria Falls WCPR (victoriafallswcpr.com) | Permite /results.php y /news.php | /terms.php: nada sobre scraping | Tablas HTML con anilla (top 20 por tabla) | Activa si robots lo permite en vivo |
| AviRings Derby Pro (derby.avirings.com) | No se pudo leer | Sin página de términos visible | Sin tabla vista | Desactivada |
| Pattaya International Pigeon Race (pattayaoneloftrace.com) | `Disallow:` vacío | Sección 2: copyright, exige consentimiento escrito para difundir; no aclara scraping de resultados | Filas cargadas con JavaScript | Desactivada; pedir permiso a PIPR |
| Pyramids International OLR (pyramidsinternationalolr.com) | Solo `Crawl-Delay: 20` | Sin términos; privacidad no menciona scraping | Solo fotos y titulares, sin tablas | No cargable |
| BENZING OneLoftRace (oneloftrace.live) | No se pudo leer (error del servidor) | No encontrados | Filas cargadas con JavaScript | No cargable |

Resuelto: `fetch.py` respeta `Crawl-delay` y `Request-rate` (PR #7).

Revisión del 2026-12-06 en el servidor (Victoria Falls): la temporada se elige en el desplegable `seasonId` y la web la guarda en la cookie de sesión. Cada evento tiene enlaces Basketing (`opt=5`), Results (`opt=1&id=…`) y Prizes (`opt=3`). La página de resultados es la lista completa (país, puesto, criador, anilla, paloma, estado, competiciones, velocidad, llegada) e indica las palomas enjauladas. Se importan solo carreras (hot spots y final), no los Training Flights: `rastrear_fuente --fuente ID --todas`.

Revisión del 2026-12-06 (temporada 2026 en el servidor): los eventos se llaman «ACTIVATION RACE», «Race N» y «Race N - HOTSPOT K»; la final, «Race N - FINAL». Decisión: solo carreras de más de 150 millas (241,4 km), sean hot spot, final o «Race N» (esta cuenta como carrera normal). La distancia sale de la columna «Distance».

Cambio del 2026-12-06: el mínimo baja a 100 millas (160,9 km).
