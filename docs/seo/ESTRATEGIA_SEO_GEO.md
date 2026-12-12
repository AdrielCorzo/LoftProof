# Estrategia SEO-GEO de LoftProof

Objetivo: que Google y Bing indexen las páginas públicas de loftproof.com y que los asistentes de IA que citan la fuente (búsqueda de ChatGPT, Claude, Perplexity, AI Overviews de Google, Copilot de Bing) puedan entenderlas y enlazarlas, **sin** ceder los datos de las palomas para entrenar IA ni para copiarlos.

## 1. Qué se indexa

| Página | Dirección | Indexa | En el sitemap | Buscadores con IA |
|---|---|---|---|---|
| Inicio | `/` y `/en/` | Sí | Sí | Sí |
| Ranking (sin filtros ni páginas) | `/ranking/` y `/en/ranking/` | Sí | Sí | Sí |
| Ranking con filtros o `?p=` | `/ranking/?…` | No (`noindex, follow`) | No | No |
| Ficha de paloma con resultados | `/paloma/<anilla>/` y `/en/…` | Sí (`noai, noimageai`) | Sí | No (403) |
| Ficha de paloma sin resultados | igual | Sí, pero no se lista | No | No (403) |
| Directorio de one loft y de clubes (raíz, país, estado, ciudad) | `/one-loft/…`, `/clubes/…` y `/en/…` | Sí; con `?p=` no | Sí (`sitemap-directorio.xml`) | No |
| Ficha de un one loft o de un club publicada | `/one-loft/<ficha>/`, `/clubes/<ficha>/` | Sí | Sí | No |
| Páginas del organizador (enlace del correo) | `/directorio/ficha/…` | No (y fuera de robots.txt) | No | No |
| Preguntas frecuentes | `/preguntas/` | No (`noindex`) | No | Sí (para citar la fórmula) |
| Políticas, registro, cuenta, parejas, buscador… | — | No | No | No |

Todo está en `backend/web/seo.py` (`INDEXABLE`, `PAGES`) y `backend/web/sitemaps.py`. Para indexar una página nueva: añadir su nombre de ruta a `INDEXABLE`, su título y descripción a `PAGES` y su nombre a `StaticPagesSitemap.items()`; después aplicar la estructura de abajo y añadir sus pruebas en `web/tests/test_seo.py`.

## 2. Estructura de cada página que se indexa (10 puntos)

1. **Title** «[búsqueda]: [lo que obtienen] (año)», 60 caracteres como máximo. El año se pone solo (`%(year)s`).
2. **H1 = la búsqueda exacta.** El titular ingenioso va en anuncios y redes, no en el H1.
3. **Respuesta primero:** 40-60 palabras bajo el H1 (`<p class="answer">`), con «[búsqueda] es [respuesta]» y al menos un número real.
4. **Ideas clave:** 3-5 viñetas, cada una con un número (`.ticks` en el inicio, `.keys` en el ranking).
5. **La cosa por encima del pliegue:** el botón de crear palomar en el inicio; la tabla del ranking.
6. **4-6 H2 en forma de pregunta**, respondidas en sus 2 primeras frases. Cada sección se entiende sola.
7. **Pasos numerados o tabla:** «¿Cómo se verifica el pedigrí de una paloma?» (4 pasos) y la gráfica de pesos.
8. **Prueba propia:** cifras reales de la base de datos (palomas, carreras, países, parejas) en cuanto hay 1.000 palomas; ranking y pesos reales del panel.
9. **FAQ con schema FAQPage:** 5-7 preguntas (`web/faq.py` → `HOME_QUESTIONS`, `RANKING_QUESTIONS`). Son las mismas de /preguntas/: un solo texto, ya traducido, que nunca se desfasa del cálculo.
10. **Bloque de confianza** (`_trust.html`): Equipo LoftProof, fecha del último cálculo, fuentes (política de fuentes y fórmula) y 3+ enlaces internos.

Las fichas de paloma son páginas de datos: llevan título y descripción propios, ruta de navegación visible y `BreadcrumbList` en JSON-LD.

Qué ve cada uno en la ficha de paloma (lo que indexa Google es lo de «sin cuenta»):

| Quién | Ve |
|---|---|
| Sin cuenta | Anilla, nombre, sexo, año y nombre del palomar. La descripción para Google no lleva la puntuación. |
| Con cuenta gratis | Además: puntuación y sus 3 partes, parejas en las que es reproductora y la declaración de veracidad. |
| Pagando 1 crédito (o si es suya) | Además: estado de verificación, disputas abiertas, árbol, resultados y parientes. |

La API (`/api/v1/pigeons/<anilla>/`) sigue las mismas reglas: `link_status` solo sale en lo que el usuario pagó o es suyo.

## 3. Datos estructurados (JSON-LD)

- Inicio: `WebSite`, `Organization`, `WebPage` (con `dateModified`) y `FAQPage`.
- Ranking: `WebPage`, `BreadcrumbList` y `FAQPage`.
- Ficha de paloma: `WebPage` y `BreadcrumbList`.

Sin valoraciones ni reseñas inventadas: no se usa `AggregateRating`.

## 4. Sitemaps

- `/sitemap.xml` es el índice. Secciones: `/sitemap-paginas.xml` y `/sitemap-palomas.xml` (`?p=2`, `?p=3`…).
- Cada dirección va en español y en inglés con sus `hreflang` y `x-default`, y con `lastmod` (el último cálculo de la puntuación).
- 10.000 direcciones por archivo (5.000 palomas × 2 idiomas). Se generan por trozos, sin cargar millones de palomas en memoria, y se guardan una hora en caché.
- Las fichas nuevas entran solas en cuanto tienen resultados (`score_results > 0`); las que el equipo saca del ranking, no.

## 5. Robots

| Quién | Qué puede leer | Dónde |
|---|---|---|
| Googlebot, Bingbot, Applebot y navegadores | Todo lo público menos las zonas privadas | robots.txt (`User-agent: *`) |
| Buscadores con IA que citan con enlace (OAI-SearchBot, ChatGPT-User, Claude-SearchBot, Claude-User, PerplexityBot, Perplexity-User, DuckAssistBot, MistralAI-User) | Inicio, ranking, preguntas y `/llms.txt` | robots.txt + 403 en el resto (`web/botblock.py`) |
| Entrenamiento de IA (GPTBot, ClaudeBot, Google-Extended, CCBot, Bytespider…) y herramientas SEO | Nada | robots.txt + 403 |

- Bloquear Google-Extended no quita a LoftProof de Google ni de AI Overviews: esas respuestas usan Googlebot.
- Google y Bing recorren el sitemap desde pocas IP. Para que el límite de 300 fichas por conexión y hora no los corte, `web/crawlers.py` los verifica por DNS (inverso y directo) y los deja pasar. Quien solo copia su nombre sigue limitado.
- `/llms.txt` resume LoftProof para asistentes de IA con cifras reales del panel (créditos, mínimo de palomas por carrera, pichones mínimos) y dice qué pueden leer y qué no.

## 6. Después de cada despliegue que toque esto

1. Abrir `https://loftproof.com/robots.txt`, `/sitemap.xml` y `/llms.txt`.
2. Google Search Console: enviar `https://loftproof.com/sitemap.xml` (una sola vez) y revisar «Páginas» y «Sitemaps».
3. Bing Webmaster Tools: importar el sitio desde Search Console y enviar el mismo sitemap (Bing alimenta Copilot y parte de la búsqueda de ChatGPT).
4. Probar el inicio y el ranking en la Prueba de resultados enriquecidos de Google (FAQ y migas de pan).
