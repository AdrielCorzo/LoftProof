# Dónde está cada cosa

| Quiero cambiar… | Archivo |
|---|---|
| Un límite o regla de seguridad | `backend/config/security.py` (explicado en `docs/SEGURIDAD.md`) |
| El correo saliente | `backend/config/email.py` |
| Qué apps y ajustes generales hay | `backend/config/settings.py` |
| Las direcciones (URLs) de la web | `backend/web/urls.py` |
| La API JSON para aplicaciones (`/api/v1/`): sesión, palomar, pedigríes, créditos, disputas y emparejar | `backend/api/` (rutas en `backend/api/urls.py`, CORS en `backend/api/cors.py`); contrato en `docs/API.md` |
| Una página de la web | `backend/web/templates/web/` y su vista en `backend/web/views.py` |
| Colores y diseño de la web | `backend/static/css/loftproof.css` |
| Qué páginas salen en Google (solo inicio, ranking y ficha de paloma), sus títulos, descripciones y JSON-LD | `backend/web/seo.py` (todo lo demás sale con `noindex`); guía en `docs/seo/ESTRATEGIA_SEO_GEO.md` |
| `sitemap.xml` (índice) y sus secciones: páginas y fichas de paloma con resultados, en los dos idiomas | `backend/web/sitemaps.py` (publicado en `backend/config/urls.py`) |
| `robots.txt` y `llms.txt` (resumen para asistentes de IA) | `backend/web/views_seo.py` |
| Robots de IA: entrenamiento y extracción bloqueados (robots.txt y 403); buscadores con IA solo en inicio, ranking y preguntas | listas en `backend/web/botblock.py`, aplicadas en `backend/web/middleware.py` |
| Buscadores verificados por DNS (no los corta el límite de fichas por hora) | `backend/web/crawlers.py` |
| Idioma en la dirección: español en `/`, inglés en `/en/` | `backend/config/urls.py` (`i18n_patterns`); cambio de idioma en `switch_language` (`backend/web/views.py`) |
| Logo, favicon e imagen para compartir en redes | `backend/static/img/` (`logo.svg`, `favicon.svg`, `favicon.ico`, `og-image.png`) |
| Textos en inglés | `backend/locale/en/LC_MESSAGES/django.po` (luego `compilemessages`) |
| El buscador y sus filtros | `backend/web/search.py` |
| Cómo se lee un pedigrí con IA | `backend/pedigrees/reader.py` (instrucciones a la IA) y `backend/core/ai.py` (qué modelo se usa) |
| Cómo se verifica un pedigrí | `backend/pedigrees/verify.py` |
| Qué pasa al guardar un pedigrí | `backend/pedigrees/services.py` |
| Las disputas y su chat | `backend/pedigrees/cases.py` |
| Bloqueos automáticos de cuentas | `backend/core/security.py` |
| Las anillas: se enseñan tal como aparecen (`Pigeon.ring_display`); por dentro, una clave para no duplicar palomas (`ring_key`: PAÍS-AA-NÚMERO en las estándar, letras y números en las personalizadas) y qué prefijos de país se reconocen | `backend/pigeons/rings.py` y `backend/pigeons/models.py` |
| La puntuación familiar | `backend/pigeons/scoring.py`; sus **parámetros se cambian en el panel** (Palomas y pedigríes → Parámetros de la puntuación) |
| El ranking de parejas (portada y /ranking/) | `backend/web/ranking.py` y `backend/web/templates/web/_ranking_rows.html` |
| Cómo se puntúa una pareja (tabla de parentesco) | `backend/pigeons/pairs.py`; los pesos se cambian en el panel |
| Qué palomas cuentan en el ranking de una región (declaradas antes de la temporada de pichones, perdidas marcadas, palomar completo) | `backend/pigeons/pairs.py` (`declared_in`, `compute_pair`) |
| La página «Emparejar» (/emparejar/): consanguinidad de una pareja, antepasados comunes, perfil, historial y candidatas del palomar | `backend/web/views_pairing.py`, `backend/web/pairing.py` y `backend/web/templates/web/pairing.html` |
| Cómo se calcula la consanguinidad (coeficiente de Wright), los tramos (baja, moderada, alta, muy alta) y el reparto por antepasado | `backend/pigeons/kinship.py`; generaciones y límites en `backend/config/security.py` (`PAIRING_…`) |
| Regiones y sus fechas (cría, pichones, adultas; cierre = primer día de pichones) | Panel → Palomas y pedigríes → Regiones y temporadas; modelo `Region` en `backend/pigeons/models.py` |
| Regiones iniciales (una por país), con la fuente o el motivo de cada fecha | `backend/pigeons/migrations/0015_regiones_del_mundo.py`; después se cambian desde el panel («fechas confirmadas» quita el aviso de fecha provisional) |
| Región habitual de cada criador y tarjetas de cierre del panel; página pública «Regiones» (`/regiones/`) | `backend/loft/deadlines.py` (`home_region`, `for_dashboard`, `for_all`); `backend/web/templates/web/regions.html` |
| Fechas y días que faltan en el panel del criador | `backend/loft/deadlines.py`, `backend/web/templates/web/_deadline.html` y `backend/static/js/countdown.js` |
| Series de anillas y «palomar completo» | `backend/loft/services.py` (`add_ring_series`, `update_coverage`); el porcentaje se cambia en Parámetros de la puntuación |
| Revisión de coherencia (pichones declarados después de correr, demasiados pichones, anillas de otro año…) | `backend/loft/coherence.py`; Panel → Revisión → Revisión de coherencia |
| La lectura de fotos en segundo plano | `backend/core/management/commands/procesar_lecturas.py`, `backend/pedigrees/processing.py`, `backend/loft/processing.py` |
| El aviso de fuera de servicio | `deploy/fuera-de-servicio.html` y `deploy/mantenimiento.sh` |
| La nota de cambio de las políticas | `docs/legal/cambio.json` (qué versión, si es importante y qué cambió) |
| Las versiones exactas de las librerías | `backend/requirements.lock` |
| Las preguntas frecuentes (/preguntas/) | `backend/web/faq.py`: las cifras salen de los parámetros del panel |
| Ajuste manual de una paloma o sacarla del ranking | Panel → Palomas → la paloma → «Ajuste manual y ranking» |
| Añadir a mano un resultado que falta (lo pide el criador a soporte) | Panel → Palomas → la paloma → «Resultados de esta paloma» → elegir la carrera y el puesto (vacío = perdida). Al guardar se recalcula la paloma, su familia y sus parejas |
| Cortes de distancia (velocidad, medio fondo, fondo), lote sin tope, mínimo de 100 palomas por carrera, mínimo de pichones, antigüedad y temporadas del ranking actual de parejas | Panel → Parámetros de la puntuación → «Distancias» y «Ranking de parejas: reglas» |
| Las pruebas automáticas en GitHub | `.github/workflows/pruebas.yml` |
| Avisos, correos y campañas | `backend/notify/services.py`; plantilla del email en `backend/notify/templates/notify/email.html` |
| El texto de cada correo automático y en qué situación se envía | `backend/notify/emails.py`; la lista completa, en `docs/CORREOS.md` |
| En qué idioma se escribe a cada cuenta (se guarda en `User.language`) | `backend/web/middleware.py` (RememberLanguageMiddleware, spoken_language) |
| Las políticas | `docs/legal/*.md` (al desplegar se publican como versión nueva si cambiaron) |
| El registro encadenado | `backend/ledger/services.py` |
| El palomar por años (reglas de parejas, pichones, reclamar palomas, notas) | `backend/loft/services.py` |
| Sus páginas | `backend/web/views_loft.py` y `backend/web/templates/web/loft_*.html` |
| Cómo se revisa la nitidez de una foto antes de la IA | `backend/loft/quality.py` |
| Cómo se leen con IA las fotos de registros | `backend/loft/reader.py` |
| Lo que se ve debajo del buscador (puntuación, parientes, resultados, notas) | `backend/loft/profile.py` y `backend/web/templates/web/_pigeon_panel.html` |
| Descargar páginas de resultados (robots.txt, dominios, pausa entre visitas) | `backend/races/fetch.py` |
| Revisar una web nueva antes de darla de alta (robots.txt, términos, tablas) | `python manage.py revisar_web URL` (`backend/races/management/commands/revisar_web.py`) |
| Ver cómo está hecha una página antes de importarla (tablas, enlaces, desplegables) | `python manage.py inspeccionar_fuente` y `backend/races/outline.py` |
| Leer tablas o CSV de resultados (y las palomas enjauladas) | `backend/races/parse.py` |
| Encontrar solas las carreras de una fuente por temporadas y qué cuenta como carrera (final, hot spot, carrera normal, entrenamiento; mínimo 100 millas en `RACE_MIN_DISTANCE_KM`, `config/settings.py`) | `backend/races/crawl.py` y `python manage.py rastrear_fuente`; cómo es cada web, en la configuración de la fuente (`races/sources.py`, clave `crawl`) |
| Guardar resultados y crear palomas sin reclamar | `backend/races/ingest.py` |
| Las copias de seguridad y cómo restaurarlas | `deploy/backup.sh` y `deploy/restore.sh` |
| Las páginas de error | `backend/web/templates/web/error.html` y `backend/templates/500.html` |
| Las cabeceras de seguridad del navegador | `backend/web/middleware.py` (valores en `backend/config/security.py`) |
| Exportar el palomar a CSV | `backend/web/views_loft.py` (season_export, loft_export) |
| Los créditos (saldo, cobrar, desbloquear, precios del pedigrí) | `backend/credits/services.py`; precios en `backend/config/payments.py` |
| El pedigrí en PDF (datos y diseño) y la explicación de cada estado | `backend/credits/pedigree.py` |
| La foto opcional de la paloma en el pedigrí (subida, guardado privado, dónde se dibuja en el PDF) | `backend/web/views_credits.py` (pedigree_download, pigeon_photo), `backend/loft/services.py` (save_bird_photo), `backend/loft/models.py` (LoftBird.photo) y `backend/credits/pedigree.py` (_photo); tamaño en `PIGEON_PHOTO_MAX_SIDE` |
| El pedigrí de 4 generaciones en pantalla (/paloma/ANILLA/pedigri/) | `backend/web/views_credits.py` (pedigree_view) y `backend/web/templates/web/pedigree.html` |
| La compra con Stripe y su aviso (webhook) | `backend/credits/payments.py` |
| Sus páginas (desbloquear, descargar, Mis créditos, /verificar/) | `backend/web/views_credits.py` y `backend/web/templates/web/credits.html`, `_unlock.html`, `_pedigree_button.html`, `verify_pedigree.html` |
| El código de invitación de cada cuenta y los créditos por invitar | `backend/accounts/models.py` (referral_code), `backend/credits/services.py` (grant_referral); cantidades en `backend/config/payments.py` y `config/security.py` |
| Buscar una cuenta por email, teléfono o palomar | Portada del panel → «Buscar una cuenta», o Panel → Cuentas (`backend/accounts/admin.py`, get_search_results) |
| Agregar o quitar créditos a una cuenta | Panel → Cuentas → busca la cuenta → «Créditos» (`backend/accounts/admin.py`, credits_view; pide tu contraseña) |
| La lista de créditos puestos a mano | Panel → Créditos y pagos → «Créditos puestos a mano» (`backend/credits/admin.py`, ManualAdjustmentAdmin) |
| La actividad de una cuenta (todo lo que hizo) | Panel → Cuentas → «Actividad» (`backend/accounts/activity.py` y `backend/templates/admin/accounts/user/activity.html`) |
| Las búsquedas guardadas y su borrado al año | `backend/accounts/activity.py` (log_search, purge_searches); plazo en `SEARCH_LOG_DAYS` |
| El directorio de one loft (/one-loft/) y de clubes (/clubes/): filtro por país, estado y ciudad, y la ficha de cada uno | `backend/web/views_directory.py`, `backend/web/directory.py` y `backend/web/templates/web/directory.html`, `listing.html` |
| Qué guarda una ficha (costos, fechas, calendario, auditorías) y sus reglas (publicar, cuenta del organizador, baja, eliminar) | `backend/directory/models.py` y `backend/directory/services.py` |
| Cómo se ve cada país en el directorio (nombre de sus regiones, estados, moneda, millas o km, aviso propio) | `backend/directory/countries.py` |
| Las fichas auditadas que se cargan en cada despliegue | `backend/directory/listings.py` (`python manage.py cargar_directorio`); registro en `docs/directorio/auditorias.md` |
| Añadir o auditar una ficha a mano, publicarla o marcarla como partner | Panel → Directorio → Fichas del directorio (la auditoría va dentro de la ficha; «Publicar» es una acción de la lista) |
| Los correos a organizadores (texto, activarlos, prueba) y cuándo salen | Panel → Marketing y avisos → Correos a organizadores; `backend/directory/outreach.py` |
| Resultados que sube el organizador (leer Excel o CSV, guardarlos para revisión, importarlos o rechazarlos) | `backend/directory/results.py`; se revisan en Panel → Revisión → Resultados subidos por organizadores |
| Las Normas para one loft y clubes | `docs/legal/normas-organizadores.es.md` y `organizer-rules.en.md` (se publican como las demás políticas; solo las acepta el organizador, al crear su contraseña) |
| Lo que hace el organizador con su ficha (entrar, corregirla, baja de correos, eliminarla) | `backend/web/views_directory.py`, `backend/web/forms_directory.py` y `backend/web/templates/web/listing_*.html` |
| La organización del panel | `backend/core/admin_categories.py` |
| La portada del panel | `backend/core/admin_dashboard.py` y `backend/templates/admin/index.html` |
| Colores del panel | `backend/static/admin_loftproof/admin.css` |
| La instalación en el servidor | `deploy/setup-server.sh` (una vez) y `deploy/deploy.sh` (cada actualización) |

Cada app tiene sus pruebas en su carpeta `tests/`. Para ejecutarlas todas: `python manage.py test` dentro de `backend/`.
