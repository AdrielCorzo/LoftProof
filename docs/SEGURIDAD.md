# Seguridad de LoftProof

Todas las protecciones del sitio, qué hacen y dónde están. Los **números** se cambian en un solo archivo, `backend/config/security.py`, o con una variable del mismo nombre en `/etc/loftproof/loftproof.env` del servidor (y luego `systemctl restart loftproof`).

## 1. Cuentas y acceso

| Protección | Qué hace | Regla | Código |
|---|---|---|---|
| Panel solo para el administrador | Al panel solo entra el superusuario; un criador nunca. Mismo límite de intentos que la web (5 fallos, 15 min) | `ADMIN_SUPERUSER_ONLY` = 1 | `core/admin_site.py` |
| Datos de cada cuenta | Nadie ve ni cambia el palomar, las fotos, las notas ni las subidas de otra cuenta (comprobado con pruebas en cada página) | — | `web/tests/test_access.py` |
| Registro abierto con invitación opcional | Cualquiera crea cuenta; con `SIGNUP_OPEN=0` solo quien traiga el código general o el de un palomero activo | `SIGNUP_OPEN` = 1, `SIGNUP_INVITE_CODE` | `web/forms.py`, `web/views.py` (signup) |
| Premio por invitar | 3 créditos para quien invita, cuando el invitado activa su cuenta; una vez por cuenta invitada, como mucho 20 cada 30 días y nunca a cuentas suspendidas | `CREDITS_REFERRAL` = 3, `REFERRALS_PER_MONTH` = 20 | `credits/services.py` (grant_referral) |
| Límite de registros | Frena altas masivas desde una conexión | `SIGNUPS_PER_IP_PER_HOUR` = 5 | `web/throttle.py` |
| Intentos de contraseña | Tras 5 fallos, 15 minutos de espera | `LOGIN_ATTEMPTS_LIMIT` = 5 | `web/views.py` (ThrottledLoginView) |
| Contraseñas | 10 caracteres o más, no comunes, no parecidas al email | `PASSWORD_MIN_LENGTH` | `config/settings.py` |
| Activar la cuenta | Hay que confirmar el email antes de subir pedigríes | `ACTIVATION_LINK_DAYS` = 3 | `web/views.py` (activate) |
| Restablecer contraseña | Enlace de un solo uso que caduca en 2 horas; no revela si el email existe | `PASSWORD_RESETS_PER_IP_PER_HOUR` = 5 | `web/views.py`, `web/forms.py` (ResetForm) |
| Aceptación de políticas | Sin aceptar la versión vigente no se sube nada; se guarda fecha, IP y huella del texto | — | `legal/services.py` |

## 2. Subida de pedigríes e inteligencia artificial

| Protección | Qué hace | Regla | Código |
|---|---|---|---|
| Foto segura | Solo JPG/PNG/WebP; se reduce y se le quitan los metadatos (ubicación GPS) | `PEDIGREE_MAX_UPLOAD_MB` = 12 | `pedigrees/images.py` |
| Fotos privadas | La foto solo la ven quien la subió y el equipo | — | `web/views.py` (upload_photo) |
| Foto de la paloma en el pedigrí | Solo si la paloma está en tu palomar; se reduce a 900 px y pierde los metadatos (GPS); solo la ve tu cuenta; una foto inválida se rechaza antes de cobrar y la nueva reemplaza (y borra) la anterior | `PIGEON_PHOTO_MAX_SIDE` = 900, `PEDIGREE_MAX_UPLOAD_MB` = 12 | `web/views_credits.py` (pedigree_download, pigeon_photo), `loft/services.py` |
| Gasto de IA | Máximo de lecturas con IA por cuenta y día | `AI_READS_PER_USER_PER_DAY` = 10 | `web/views.py` (upload_start) |
| **Fotos que no son pedigríes** | 3 en 24 h pausan las subidas 1 hora | `BAD_IMAGES_LIMIT` = 3, `BAD_IMAGES_BLOCK_MINUTES` = 60 | `core/security.py` |
| **Reincidencia** | A los 3 bloqueos la cuenta pasa a revisión del administrador | `UPLOAD_BLOCKS_BEFORE_REVIEW` = 3 | `core/security.py` |
| Pedigríes en conflicto | 3 pedigríes que chocan con el registro mandan la cuenta a revisión | `PEDIGREE_CONFLICTS_BEFORE_REVIEW` = 3 | `pedigrees/services.py` |
| Declaración de veracidad | Obligatoria en cada pedigrí; queda sellada en el registro | — | `web/forms.py`, `pedigrees/services.py` |
| IA no manipulable | Lo que escriben los usuarios se pasa a la IA como datos, nunca como órdenes | — | `pedigrees/cases.py` |

Las cuentas en revisión se ven en el panel: **Pendiente → Cuentas en revisión**. Para reactivar: Cuentas → seleccionar → «Reactivar». Cada detección queda en **Registro y seguridad → Eventos de seguridad**.

## 2 bis. Palomar por años, fotos de registros y notas

| Protección | Qué hace | Regla | Código |
|---|---|---|---|
| Palomar privado | Los años, apartados, situación (vendida, perdida…) y notas solo los ve su dueño | — | `web/views_loft.py`, `loft/profile.py` |
| Foto revisada antes de la IA | Fotos pequeñas, oscuras o borrosas se rechazan sin gastar IA y se pide otra | `LOFT_PHOTO_MIN_SIDE` = 700, `LOFT_PHOTO_MIN_BRIGHTNESS` = 40, `LOFT_PHOTO_MIN_SHARPNESS` = 120 | `loft/quality.py` |
| La IA no inventa | Copia solo lo escrito; si duda, deja el campo en blanco. El servidor borra anillas con «?» o «_» | — | `loft/reader.py` |
| Confirmación final | El criador rellena lo que quedó en blanco y marca la casilla; se guarda todo o nada | — | `web/views_loft.py` (record_review) |
| Mismo límite de IA | Pedigríes y fotos de registros comparten las lecturas del día | `AI_READS_PER_USER_PER_DAY` | `loft/services.py` (ai_reads_left) |
| Fotos que no son registros | Cuentan igual que las fotos que no son pedigríes (pausa de 1 hora, revisión) | `BAD_IMAGES_LIMIT` | `core/security.py` |
| Parejas como prueba | Una pareja solo cuenta como declaración de pichones si la cuenta es dueña del macho y de la hembra | — | `loft/services.py` (add_pair) |
| Padres ajenos | Nadie pone padres a una paloma de otra cuenta ni cambia padres ya registrados | — | `loft/services.py` (add_youngster) |
| Reclamar palomas importadas | Se reclama sola solo si el palomar de los resultados coincide con el de la cuenta; si no, pedido al administrador. Vale también al subir el pedigrí | — | `loft/services.py` (register_pigeon), `pedigrees/services.py` |
| Cuenta en revisión | Puede ver su palomar pero no añadir datos | — | `web/views_loft.py` |
| Variantes de anilla | Solo se guardan variantes completas (federación o país, año y, en EE. UU., club) y que no sean la anilla o la variante de otra paloma. Así una variante nunca apunta a la paloma de otro criador | — | `pigeons/lookup.py` (add_alias), `pigeons/models.py` (RingAlias.clean) |
| Anillas cortas de la libreta | «015/26» se reconoce solo dentro del palomar de la cuenta y solo si coincide con una única paloma suya (mismo año, número y club compatible). Si hay dos, no adivina | — | `pigeons/lookup.py` (own_match) |
| Importación asistida | Solo desde la consola del servidor. Sin `--aplicar` simula y deshace todo. Usa las mismas reglas del panel (no toca palomas de otras cuentas ni cambia padres registrados), todo entra sin verificar, se puede repetir sin duplicar y queda en el registro encadenado. El archivo con datos del criador no se sube al repositorio | — | `loft/management/commands/importar_palomar.py` |

Los pedidos de dueño están en el panel: **Pendiente → Pedidos de dueño** (acciones «Aprobar» y «Rechazar»).

## 2 ter. Importación de resultados (scraping)

| Protección | Qué hace | Regla | Código |
|---|---|---|---|
| Solo LoftProof añade resultados | Ningún criador sube resultados; los importa el temporizador o el equipo | — | `races/ingest.py` |
| Permiso de la fuente | Cada web empieza desactivada; con «No lo permite» no se importa nada | — | `races/models.py` (ResultSource) |
| robots.txt | Se respeta con el nombre de nuestro robot; si lo prohíbe, la importación queda bloqueada. Se vuelve a pedir cada hora | `SCRAPER_USER_AGENT`, `SCRAPER_ROBOTS_CACHE_MINUTES` = 60 | `races/fetch.py` |
| Pausa entre visitas | Entre dos visitas a la misma web pasan al menos 3 segundos, o lo que pida su robots.txt (Crawl-delay, Request-rate). Si pide más de 60 segundos, esa web no se lee | `SCRAPER_DELAY_SECONDS` = 3, `SCRAPER_MAX_DELAY_SECONDS` = 60 | `races/fetch.py` |
| Sin acceso a la red interna | Solo http/https, solo el dominio de la fuente, nunca direcciones privadas ni redirecciones a otra web | — | `races/fetch.py` |
| Límites de descarga | Tiempo y tamaño máximos por página; pocas páginas por ejecución | `SCRAPER_TIMEOUT_SECONDS` = 20, `SCRAPER_MAX_MB` = 5, `SCRAPER_JOBS_PER_RUN` = 5 | `races/fetch.py`, `races/ingest.py` |
| Sellado | Cada importación queda en el registro encadenado | — | `races/ingest.py` |
| Inspección sin importar | `inspeccionar_fuente` lee páginas de una fuente activa con las mismas reglas y no guarda nada en la base de datos; la copia del HTML (`--guardar`) queda en la carpeta privada | — | `races/outline.py` |
| Cookies de la fuente | Para elegir una temporada en un desplegable se guardan las cookies de esa web solo en memoria y solo durante esa lectura. Nunca se inicia sesión ni se envían a otra web | — | `races/fetch.py` (new_session) |

## 2 quater. Copias de seguridad

| Protección | Qué hace | Regla | Código |
|---|---|---|---|
| Copia diaria | Cada noche (03:30) base de datos + fotos + credenciales, comprobada antes de darla por buena | `loftproof-backup.timer` | `deploy/backup.sh` |
| Cuánto se guardan | 14 días de copias diarias y 8 semanas de copias de domingo, en `/var/backups/loftproof` (solo root) | `KEEP_DAILY`, `KEEP_WEEKLY` | `deploy/backup.sh` |
| Espacio en disco | Si no hay espacio suficiente, no se hace la copia y salta el aviso | — | `deploy/backup.sh` |
| Aviso en el panel | La portada del panel muestra la última copia; en rojo si falló o tiene más de 36 h | `BACKUP_MAX_AGE_HOURS` = 36 | `core/admin_dashboard.py` |
| Copia fuera del servidor | Opcional y **muy recomendable**: `BACKUP_REMOTE` en `/etc/loftproof/backup.conf` (rsync por SSH), o las copias automáticas del VPS en Hostinger | — | `deploy/backup.sh` |
| Restaurar | Pide escribir RESTAURAR, hace antes una copia de lo actual, para la web y la vuelve a arrancar | — | `deploy/restore.sh` |

Restaurar: `bash /srv/loftproof/app/deploy/restore.sh` lista las copias; `bash … restore.sh 20261206-033012` restaura esa.

## 2 quinquies. Navegador y consultas

| Protección | Qué hace | Regla | Código |
|---|---|---|---|
| Política de contenido (CSP) | El navegador solo ejecuta scripts del propio sitio y no deja meter la web dentro de otra | `CONTENT_SECURITY_POLICY` | `web/middleware.py` |
| Permisos del navegador | Cámara, micrófono, ubicación y pagos desactivados para la página | `PERMISSIONS_POLICY` | `web/middleware.py` |
| Límite de búsquedas | Frena que una cuenta se lleve la base de datos a base de búsquedas | `SEARCHES_PER_USER_PER_HOUR` = 300 | `web/views.py` (search_view) |
| Búsquedas guardadas | Cada búsqueda de una cuenta (texto, filtros y ficha abierta) se guarda para ver su actividad y detectar copias en bloque. Solo las ve el administrador y se borran solas al año (cada día, con el temporizador de rastreo) | `SEARCH_LOG_DAYS` = 365 | `accounts/activity.py`, `accounts/management/commands/limpiar_busquedas.py` |
| Fichas públicas | Sin cuenta, máximo de fichas de paloma por conexión y hora. Googlebot, Bingbot y Applebot verificados por DNS (inverso y directo) no se cortan, para que puedan recorrer el sitemap; quien solo copia su nombre sí | `PIGEON_PAGES_PER_IP_PER_HOUR` = 300 | `web/views.py` (pigeon_detail), `web/crawlers.py` |
| Robots de IA y de extracción | Los de entrenamiento de IA y las herramientas SEO reciben 403 en todo (y el robots.txt se lo prohíbe). Los buscadores con IA que citan con enlace (ChatGPT, Claude, Perplexity…) solo leen inicio, ranking, preguntas y /llms.txt; las fichas de paloma, las parejas y lo demás les dan 403. Las fichas llevan además `noai, noimageai` | — | `web/botblock.py`, `web/middleware.py`, `web/views_seo.py` |
| Emparejar solo con palomas visibles | La página «Emparejar» solo calcula con palomas que la cuenta ve completas (suyas, de su palomar o desbloqueadas): no sirve para leer gratis el árbol de una paloma ajena. Las candidatas salen solo del palomar de la cuenta. No guarda nada | — | `web/pairing.py` (find, candidates), `web/tests/test_pairing.py` |
| Límite de parejas probadas | Parejas y listas de candidatas por cuenta y hora; el cálculo carga como mucho 10 generaciones y 4.000 antepasados, y se corta si el pedigrí es demasiado enrevesado | `PAIRINGS_PER_USER_PER_HOUR` = 120, `PAIRING_GENERATIONS` = 9, `PAIRING_MAX_ANCESTORS` = 4000, `PAIRING_CANDIDATES` = 60 | `web/views_pairing.py`, `pigeons/kinship.py` |
| Páginas de error propias | 404, 403, 400, 500 y formulario caducado, sin mostrar detalles técnicos | — | `web/views.py`, `templates/500.html` |
| Exportar a CSV | Solo los datos propios; los textos que empiezan por «=», «+», «-» o «@» no se ejecutan como fórmulas | — | `web/views_loft.py`, `loft/services.py` (csv_cell) |
| Corregir una paloma | Solo el dueño; el sexo no cambia si ya figura como padre o madre; queda en el registro | — | `loft/services.py` (edit_pigeon) |

## 2 septies. Disponibilidad

| Protección | Qué hace | Regla | Código |
|---|---|---|---|
| Aviso «Temporalmente fuera de servicio» | Si la aplicación no responde, Nginx muestra el aviso en vez de un error | — | `deploy/fuera-de-servicio.html`, `deploy/deploy.sh` |
| Modo mantenimiento | `mantenimiento.sh on/off` muestra el aviso a todos; deploy.sh y restore.sh lo activan solos mientras trabajan | — | `deploy/mantenimiento.sh` |
| IA en segundo plano | Las fotos se leen en una cola: una lectura lenta no bloquea la web. El panel avisa si hay fotos esperando más de 5 minutos | `AI_BACKGROUND` | `core/management/commands/procesar_lecturas.py` |
| Versiones fijadas | El servidor instala exactamente las librerías probadas, comprobando su huella | — | `backend/requirements.lock` |

## 2 sexies. Puntuación y ranking

| Protección | Qué hace | Regla | Código |
|---|---|---|---|
| Parámetros con límites | Cada parámetro tiene un rango permitido; cada cambio queda en el registro con su motivo | — | `pigeons/models.py` (ScoringConfig) |
| Ajuste manual acotado | Máximo ±10 puntos (editable), motivo obligatorio, se muestra en la ficha pública | `manual_adjust_limit` | `pigeons/scoring.py`, `pigeons/admin.py` |
| Fuera del ranking | El equipo puede sacar una pareja (o una paloma) mientras investiga | `ranking_hidden` | `web/ranking.py`, `pigeons/admin.py` |
| Datos mínimos | Solo entran parejas con un mínimo de parientes que compitieron; un pariente con un solo resultado pesa menos | `pair_min_competitors` = 2, `pair_result_k` = 1 | `pigeons/pairs.py` |
| Parejas afectadas | Tras un resultado se recalculan al momento las más cercanas; el resto, cada 10 minutos (una paloma famosa toca a miles) | `loftproof-pairs.timer` | `pigeons/pairs.py` |
| Ranking sin cuenta | Mismo límite por conexión que las fichas públicas, con la misma excepción para buscadores verificados | `PIGEON_PAGES_PER_IP_PER_HOUR` | `web/views.py` (ranking_view) |
| Recálculo continuo | Cada hora, por lotes de 20.000, las palomas con datos que no se recalcularon desde el último cambio de parámetros o desde hace 7 días | `loftproof-scores.timer` | `pigeons/management/commands/recalcular_puntuaciones.py` |
| Avisos de errores | Con `ERROR_ALERT_EMAILS` y el correo configurado, cada error 500 llega por email, sin los datos de formularios | `ERROR_ALERT_EMAILS` | `config/settings.py`, `core/errors.py` |

## 2 octies. Créditos y pagos

| Protección | Qué hace | Regla | Código |
|---|---|---|---|
| Saldo que no se toca a mano | El saldo solo cambia con un movimiento (compra, ajuste del administrador con motivo, consulta o pedigrí); en el panel es de solo lectura | — | `credits/services.py` |
| Nunca en negativo | Se bloquea la cuenta en la base de datos mientras se cobra, y una restricción impide un saldo menor que cero | `user_credits_not_negative` | `credits/services.py`, `accounts/models.py` |
| Sin cobros dobles | Dos clics seguidos no cobran dos veces; si la paloma ya está desbloqueada o el pedigrí se pagó hace menos de 7 días, no se cobra | `LOOKUP_ACCESS_DAYS` = 30, `PEDIGREE_REDOWNLOAD_DAYS` = 7 | `credits/services.py` |
| Sin información, sin cobro | Si la paloma no tiene padres, hijos ni resultados, no se ofrece pagar y el servidor rechaza el cobro aunque se llame a mano | — | `credits/services.py` (has_more_info) |
| Créditos de bienvenida | Una sola vez por cuenta (la referencia `welcome:ID` no se repite); con verificación de email, al activarla, no al registrarse | `CREDITS_WELCOME` = 5 | `credits/services.py`, `web/views.py` |
| Primero el PDF, después el cobro | Si el PDF falla al generarse, no se cobra nada | — | `web/views_credits.py` |
| Tarjeta fuera de LoftProof | El pago se hace en la página de Stripe; nunca vemos ni guardamos la tarjeta | — | `credits/payments.py` |
| Aviso de Stripe firmado | Sin firma válida no se suma nada; se comprueba el importe y la moneda; el mismo pago nunca suma dos veces | `STRIPE_WEBHOOK_SECRET` | `credits/payments.py` |
| Límites | Descargas de pedigrí por cuenta y hora, intentos de pago por hora y comprobaciones de códigos por conexión | `PEDIGREES_PER_USER_PER_HOUR` = 30, `CREDIT_CHECKOUTS_PER_USER_PER_HOUR` = 20, `PEDIGREE_VERIFICATIONS_PER_IP_PER_HOUR` = 60 | `config/payments.py` |
| Pedigrí comprobable | Cada PDF guarda una copia de lo impreso y su huella SHA-256; la página pública /verificar/CÓDIGO dice si coincide y no muestra quién lo descargó | — | `credits/pedigree.py` |
| Ajustes del administrador | Solo un superusuario (ni el equipo con todos los permisos, ni un criador, ni la API: no existe ninguna ruta pública que sume créditos); motivo obligatorio; cada ajuste queda en el registro encadenado, que no se puede editar ni borrar | — | `accounts/admin.py` (credits_view) |
| Contraseña en cada ajuste | Para poner o quitar créditos hay que escribir la contraseña del administrador cada vez: una sesión abierta o un teléfono desbloqueado no bastan. Tras 5 contraseñas incorrectas, 15 minutos de espera; cada fallo queda como evento de seguridad con la cuenta afectada y la IP | `LOGIN_ATTEMPTS_LIMIT` = 5 | `accounts/admin.py` (_credit_guard) |
| Tope de ajustes por hora | Limita el daño si alguien llegara a tener la sesión y la contraseña | `ADMIN_CREDIT_ADJUSTS_PER_HOUR` = 30 | `accounts/admin.py` (_credit_guard) |
| Lista de créditos puestos a mano | Panel → Créditos y pagos → «Créditos puestos a mano»: a quién, cuántos, cuándo, por qué y quién lo hizo. Solo lectura | — | `credits/admin.py` (ManualAdjustmentAdmin) |

## 2 nonies. API para aplicaciones (/api/v1/)

La API la usa la aplicación propia de LoftProof (p. ej. un frontend en `https://app.loftproof.com`). Aplica las mismas reglas que la web porque llama a los mismos servicios. Contrato completo en `docs/API.md`.

| Protección | Qué hace | Regla | Código |
|---|---|---|---|
| Misma sesión que la web | Cookie HttpOnly, Secure y SameSite=Lax; sin tokens en el navegador. Nunca SameSite=None | — | `config/security.py`, `api/views_auth.py` |
| CSRF en cada escritura | POST, PATCH y DELETE llevan `X-CSRFToken` (de `GET /api/v1/auth/csrf/`); sin él, 403 en JSON | — | `api/views_auth.py`, `web/views.py` (csrf_failure) |
| CORS solo para orígenes propios | Solo responde con credenciales a los orígenes de la lista, y solo en `/api/`; esos orígenes pasan a ser de confianza para CSRF | `API_CORS_ORIGINS` (vacío = nadie) | `api/cors.py`, `config/settings.py` |
| Cada cuenta, lo suyo | Palomar, fotos, subidas, notas, avisos, créditos y casos se buscan siempre filtrando por la cuenta de la sesión; lo ajeno responde 404 | — | `api/views_*.py`, `api/tests/test_api.py` (AccessTests) |
| Campos explícitos | Solo se aceptan los campos de cada formulario (no se puede enviar `credits`, `is_staff`, `role=admin`…); las respuestas no llevan emails de otros, IDs de cuenta ni ajustes internos | — | `api/serializers.py` |
| Precios en el servidor | El cliente elige un paquete; el importe lo calcula el servidor y el cobro sigue las reglas de créditos | `CREDIT_PACKS` | `api/views_account.py`, `credits/` |
| Mismos límites | Intentos de entrada, registros, búsquedas, fichas, emparejar, lecturas con IA, PDF y mensajes: los mismos contadores que la web | ver secciones anteriores | `api/http.py` (throttled) |
| Sin volcado de datos | Paginación de 20–100 filas, máximo 100 páginas; el buscador exige sesión y algún filtro | `MAX_PAGES` = 100 | `api/http.py` |
| Disputas | Por la API solo actúan las partes; lo que decide LoftProof se hace en el panel | — | `api/views_account.py` |
| Fuera de buscadores | `/api/` está bloqueada en robots.txt y sus respuestas llevan `noindex` | — | `web/views_seo.py` |

## 2 decies. Directorio de one loft y clubes

Las fichas son información pública del organizador. Lo privado es el email al que le escribimos y su cuenta.

| Protección | Qué hace | Regla | Código |
|---|---|---|---|
| Nada se publica sin auditar | Una ficha solo pasa a «Publicada» si su última auditoría está completa (web oficial, lugar, contacto y, en un one loft, costos). Los borradores y las eliminadas dan 404 | — | `directory/services.py` (publish), `directory/models.py` (Audit) |
| Correos desactivados por defecto | Los correos a organizadores no salen hasta que el administrador activa cada uno en el panel; con tope diario y sin repetirse | `DIRECTORY_EMAILS_PER_RUN` = 40 | `directory/outreach.py` |
| Enlaces firmados | Los enlaces del correo (gestionar, baja, eliminar) van firmados con la clave del servidor; uno manipulado da 404. Los de entrar y eliminar caducan a los 400 días | `TOKEN_MAX_AGE` | `directory/services.py` |
| Bienvenida sin contraseña escrita | El correo da el usuario y un enlace firmado para crear la contraseña. Vale 30 días y un solo uso: con contraseña creada ya no sirve. Al crearla el organizador acepta las normas y queda registrado | `DIRECTORY_PASSWORD_LINK_DAYS` = 30 | `directory/services.py` (setup_path, read_setup_token), `web/views_directory.py` (listing_password) |
| Fichas sin email | El enlace que se pasa por WhatsApp o formulario deja poner el email una sola vez (3 intentos por hora); después ya no se puede cambiar desde el enlace | `DIRECTORY_ACCESS_EMAILS_PER_HOUR` | `directory/services.py` (claim_email), `web/views_directory.py` (listing_manage) |
| Resultados del organizador, siempre a revisión | El archivo (Excel o CSV) se guarda en privado y no cuenta hasta que el equipo lo importa desde el panel; se puede rechazar con un motivo. Una carrera del mismo organizador y día no se importa dos veces | — | `directory/results.py`, `directory/admin.py` (ResultsUploadAdmin) |
| Archivos de resultados acotados | Solo .xlsx, .csv o .txt, hasta 5 MB, 30 al día por ficha; se abren sin ejecutar nada (sin macros ni fórmulas), con tope de filas y de tamaño al descomprimir; se guardan con un nombre aleatorio y solo se descargan desde el panel | `DIRECTORY_RESULTS_MAX_MB`, `DIRECTORY_RESULTS_PER_DAY` | `directory/results.py`, `web/forms_directory.py` (ResultsForm) |
| La contraseña solo llega al buzón del organizador | Desde el enlace se pide un correo para elegir contraseña, que se envía únicamente al email de contacto de la ficha; caduca en 2 horas | `DIRECTORY_ACCESS_EMAILS_PER_HOUR` = 3 por ficha | `web/views_directory.py` (listing_access) |
| Baja y eliminación con confirmación | Abrir el enlace no hace nada: hay que pulsar el botón (POST con CSRF). Así un antivirus que abre enlaces no borra fichas | — | `web/views_directory.py` |
| Eliminar borra de verdad | Se borran costos, fechas, contacto y auditorías; queda solo nombre, país y web para no volver a darla de alta ni escribirle. La cuenta que creó el directorio se borra; si la cuenta es de un criador con palomar o créditos, se conserva | — | `directory/services.py` (remove) |
| Cada organizador, su ficha | Solo la cuenta enlazada a la ficha puede editarla; a los demás les da 404. No puede cambiar el nombre, el lugar, el estado ni la marca de partner | — | `web/views_directory.py` (listing_edit), `web/forms_directory.py` |
| Cambios del organizador, a revisión | Lo que cambia se ve al momento, queda marcado «pendiente de auditoría» y anotado en el registro encadenado | — | `directory/services.py` (organizer_saved) |
| El email de contacto no se muestra | La ficha solo enseña el email y el teléfono que el organizador publica; el de contacto es privado | — | `web/templates/web/listing.html` |
| Páginas del organizador fuera de buscadores | `/directorio/` está bloqueado en robots.txt y sale con `noindex` | — | `web/views_seo.py`, `web/seo.py` |

## 3. Disputas

| Protección | Qué hace | Regla | Código |
|---|---|---|---|
| Las resuelven los palomeros | Solo las partes del caso pueden verlo y actuar; nadie cambia el árbol de otro sin su acuerdo | — | `pedigrees/cases.py` |
| Intervención de LoftProof | Solo tras 3 meses sin acuerdo, o si las dos partes indican que no hay acuerdo | `DISPUTE_STAFF_AFTER_DAYS` = 90 | `pedigrees/cases.py`, `pedigrees/models.py` |
| Chat | Límite de mensajes por hora; emails ocultos entre las partes | `CASE_MESSAGES_PER_HOUR` = 30 | `web/views.py` (case_detail) |
| Correo por mensajes del chat | Como mucho uno por hora, caso y persona, y sin el texto del mensaje (lo escribió otra persona: se lee dentro del caso) | `MESSAGE_EMAIL_EVERY_SECONDS` | `pedigrees/cases.py` |

## 4. Datos y registro

| Protección | Qué hace | Código |
|---|---|---|
| Registro encadenado | Cada acción importante se sella con SHA-256; la base de datos impide editar o borrar entradas | `ledger/`, migración `0002_append_only_guard` |
| Panel en ruta secreta | La dirección del panel es aleatoria y está solo en el servidor | `DJANGO_ADMIN_URL` |
| Cambios del administrador | Todo cambio hecho en el panel queda en el registro | `core/admin_mixins.py` |
| Actividad de una cuenta | Panel → Cuentas → «Actividad»: todo lo que hizo (palomas, parejas, pedigríes, búsquedas, créditos, seguridad). Solo lectura y solo para el superusuario | `accounts/admin.py` (activity_view), `accounts/activity.py` |
| Teléfono de la cuenta | Opcional; lo anota el administrador y solo se ve en el panel. No sale en la web, en la API ni en el CSV | `accounts/models.py` (phone) |
| Buscador con sesión | Solo busca quien tiene cuenta: evita copiar la base de datos desde fuera | `web/views.py` (search_view) |
| Secretos fuera del código | Claves y contraseñas solo en `/etc/loftproof/loftproof.env` | `deploy/` |

## 5. Navegador y servidor

HTTPS obligatorio con certificado renovado solo, cookies seguras, protección CSRF, cabeceras contra incrustación y rastreo (`config/security.py`); firewall con solo SSH/HTTP/HTTPS, Fail2ban y actualizaciones automáticas (`deploy/setup-server.sh`); la app corre con un usuario sin privilegios (`deploy/deploy.sh`).

## 6. Correo

Sin configurar el correo saliente **no sale ningún email**: quedan en cola (panel → Marketing y avisos → Cola de correos) y la activación por email queda desactivada. Para activarlo, crea el buzón y añade en `/etc/loftproof/loftproof.env`:

```
EMAIL_HOST=smtp.hostinger.com
EMAIL_PORT=465
EMAIL_HOST_USER=contact@loftproof.com
EMAIL_HOST_PASSWORD=la-contraseña-del-buzón
```

Después: `systemctl restart loftproof`. Las novedades (marketing) solo se envían a quien marcó la casilla y cada email lleva enlace de baja; los avisos de servicio se envían siempre.

## Pendiente (no implementado todavía)

- Doble factor para el administrador.
- Copias de seguridad diarias fuera del servidor.
- Antivirus sobre las fotos subidas (hoy se reprocesan, lo que elimina contenido incrustado).
