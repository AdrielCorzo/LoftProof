# API de LoftProof (`/api/v1/`)

JSON para la aplicación propia de LoftProof. Usa los mismos servicios que la web: mismas reglas de créditos,
verificación, disputas, límites y permisos. Seguridad: `docs/SEGURIDAD.md`, sección «2 nonies».

## Puesta en marcha

1. La aplicación se sirve en un subdominio de loftproof.com con HTTPS (p. ej. `https://app.loftproof.com`).
   En otro dominio (`*.run.app`, `*.vercel.app`…) la cookie de sesión no viaja y no se puede iniciar sesión.
2. En `/etc/loftproof/loftproof.env` del servidor:

   ```
   API_CORS_ORIGINS=https://app.loftproof.com
   ```

   y `systemctl restart loftproof`. Sin esa línea la API solo responde a la propia web.
3. Si la aplicación se sirve en el mismo dominio (p. ej. `https://loftproof.com/app/`), no hace falta nada.

## Sesión y CSRF

- Todas las peticiones con `credentials: "include"`.
- `GET /auth/csrf/` → `{csrf_token}`. Cada POST, PATCH o DELETE lleva la cabecera `X-CSRFToken: <token>`.
- Al entrar, salir o registrarse el token cambia: usa el `csrf_token` que devuelve esa respuesta.
- Idioma: el de la cookie del selector (`lp_lang`) o, si no hay, la cabecera `Accept-Language`: español → `es`; inglés o cualquier otra lengua → `en`. Sin ninguna de las dos, el idioma guardado de la cuenta. Los textos de error y las etiquetas llegan traducidos, y ese idioma queda guardado en la cuenta para escribirle los correos.

## Errores

```json
{"detail": "Texto para mostrar", "code": "codigo_estable", "fields": {"campo": ["texto"]}}
```

| Estado | Códigos | Qué hacer |
|---|---|---|
| 400 | `invalid`, `invalid_login`, `bad_token`, `bad_image`, `bad_json`, `bad_cursor`, `empty`, `not_saved` | Mostrar `detail` y `fields` junto a cada campo (`non_field` = general) |
| 401 | `not_authenticated` | Ir a entrar |
| 402 | `locked` (`price`), `not_enough_credits` (`needed`, `balance`) | Ofrecer desbloquear o comprar créditos |
| 403 | `csrf_failed`, `email_not_verified`, `policies_pending` (`policies`), `not_owner`, `not_yours`, `signup_closed` | CSRF: pedir token nuevo. Políticas: `POST /auth/policies/accept/` |
| 404 | `not_found`, `pigeon_not_found`, `no_more_info` | `no_more_info`: «No tenemos más información; no se cobró nada» |
| 409 | `ring_taken`, `not_reviewed`, `still_reading`, `closed`, `not_ready`, `cannot_edit`, `cannot_remove`, `action_not_available`, `already_authenticated` | Mostrar `detail` |
| 422 | `not_pedigree`, `too_complex`; fotos de registros con `problem` | Pedir otra foto |
| 423 | `uploads_blocked` (`retry_after_minutes`), `account_review` | Mostrar `detail` |
| 429 | `rate_limited`, `ai_limit` | Esperar |
| 502/503 | `payment_error`, `payments_unavailable`, `email_unavailable` | Probar más tarde |

## Paginación

`{"results": [...], "next": "cursor" | null, "previous": "cursor" | null}`. Siguiente página: `?cursor=<next>`.
Máximo 100 páginas por consulta.

## Datos comunes

- **Anillas**: `ring` es la clave para las direcciones (`/pigeons/<ring>/`); `ring_raw` es como apareció, sin
  abreviar, y es lo que se muestra. Se acepta cualquier forma de escribirla (`be 23 1000004` encuentra `BE-23-1000004`).
- **Sexo**: `"M"` macho, `"H"` hembra, `""` sin indicar.
- **link_status**: `verified`, `pending` (sin prueba todavía), `disputed`, `rejected`.
- **Puntuaciones**: números con 2 decimales (mostrar «97,50» en español y «97.50» en inglés).

`PigeonMini`: `{ring, ring_raw, name, sex, year, country, loft_name, score, link_status}`

`PairScore`: `{position, region, year, age, sire: PigeonMini, dam: PigeonMini, loft_name, score, score_returned,
score_delta, confidence, confidence_returned, children, children_competed, children_returned, seasons, complete,
results, updated_at}`

## Cuenta

| Método y ruta | Cuerpo | Respuesta |
|---|---|---|
| GET `/auth/csrf/` | — | `{csrf_token}` |
| GET `/auth/me/` | — | `{loft_name, name, email, country, role, language, status, email_verified, can_upload, credits, referral_code, marketing_opt_in, unread_notifications, pending_policies}` |
| POST `/auth/login/` | `{email, password}` | me + `csrf_token`. 5 fallos en 15 min por email e IP → 429 |
| POST `/auth/logout/` | — | `{csrf_token}` |
| POST `/auth/signup/` | `{email, name, loft_name, country, role?, password, referral_code?, marketing?, accept_terms: true, attest: true}` | 201: me + `csrf_token`, `welcome_credits`, `activation_required` |
| POST `/auth/activate/` | `{token}` (el del enlace del email) | `{activated, welcome_credits}` |
| POST `/auth/activate/resend/` | — | `{sent}` |
| POST `/auth/password/reset/` | `{email}` | `{sent: true}` siempre (no revela si el email existe). El enlace del email abre la web |
| POST `/auth/password/reset/confirm/` | `{uid, token, new_password}` | `{changed}` |
| GET `/auth/policies/` | — | `{policies}` pendientes |
| POST `/auth/policies/accept/` | `{accept: true}` | `{accepted}` |

`country`: US, PR, CU, MX, ES, BE, NL, DE, GB, FR, PL, PT, IT, ZA, CN, TW, OT. `role`: breeder, racer, organizer, buyer.

## Público (sin sesión)

| Ruta | Parámetros | Respuesta |
|---|---|---|
| GET `/home/` | — | `{stats, region, top_pairs: [PairScore], top_listing, zones, young_season, young: [PigeonMini + position], prices}` |
| GET `/regions/` | — | regiones activas (una por país) con `continent`, `continent_name`, `dates_verified` (false = fecha provisional) y `deadlines` (cierre de declaraciones, días que faltan, temporadas) |
| GET `/ranking/pairs/` | `region, year (0 = actual), age (all\|young\|old), metric (score\|score_returned), listing (main\|open), country, limit, cursor` | `{results: [PairScore], years, filters, rules}`, 100 por página |
| GET `/ranking/young/` | — | mejores pichones de la última temporada |
| GET `/pairs/<sire>/<dam>/` | `region` | `{sire, dam, overall, scores, breakdown, children}` |
| GET `/pigeons/<ring>/` | — | ficha básica (sin padres, parientes ni resultados) + `{has_more_info, unlocked, is_mine, access_until, open_disputes, pairs, prices}` |
| GET `/faq/` | — | `{results: [{number, question, answer_text, answer_html}]}` |
| GET `/policies/<kind>/` | `terms`, `privacy`, `sources` | `{title, version, effective_date, body_markdown, body_html, toc}` |
| GET `/verify/<code>/` | — | `{valid, issued_at, fingerprint, pigeon, parents, grandparents}` |

`answer_html` y `body_html` los genera el servidor con el texto escapado; aun así, la aplicación puede pasarlos
por un sanitizador antes de pintarlos.

## Palomas (con sesión)

| Método y ruta | Cuerpo / parámetros | Respuesta |
|---|---|---|
| GET `/pigeons/` | `q, in (all\|ring\|name\|loft), loft, country, year, sex, link_status, min_score, with_results, order (score\|ring\|new\|name), mine, situation, cursor` | `PigeonMini` paginado. Sin filtros, lista vacía |
| POST `/pigeons/<ring>/unlock/` | — | `{unlocked, charged, access_until, balance}`. 1 crédito durante 30 días; gratis si es tuya |
| GET `/pigeons/<ring>/full/` | — | ficha + `{sire, dam, results, relatives, score_detail, in_my_loft}`. 402 `locked` si no está desbloqueada |
| GET `/pigeons/<ring>/pedigree/` | — | `{tree: [15 nodos], status_notes, price, free_redownload_until}`. Árbol como montón binario: 0 la paloma; de i salen 2i+1 (padre) y 2i+2 (madre) |
| POST `/pigeons/<ring>/pedigree/pdf/` | multipart: `photo?` o `use_saved_photo=1` (solo palomas de tu palomar) | el PDF (`application/pdf`), cabeceras `X-Verification-Code` y `X-Credits-Charged` |
| GET `/pigeons/<ring>/photo/` | — | JPEG de tu paloma |
| GET/POST `/pigeons/<ring>/notes/` | `{category: sold\|gifted\|lost\|dead\|other, body?, happened_on?}` | notas privadas (solo palomas que son o fueron tuyas) |
| POST `/pigeons/<ring>/back-in-loft/` | — | vuelve a «en el palomar» |
| PATCH `/pigeons/<ring>/edit/` | `{name?, sex?}` | solo el dueño |

## Mi palomar

| Método y ruta | Cuerpo / parámetros | Respuesta |
|---|---|---|
| GET `/loft/seasons/` | — | `{results: [temporadas], birds_by_status, deadlines}` (`deadlines`: solo las regiones de las parejas del criador, o su región habitual) |
| POST `/loft/seasons/` | `{year}` | 201 `{year}` |
| GET `/loft/seasons/<year>/` | `tab (pairs\|young\|all\|other), cursor` | temporada + parejas con pichones (40) o palomas (60) |
| POST `/loft/seasons/<year>/birds/` | `{ring, name?, sex?, category (loft\|other), attest: true}` | 201 |
| DELETE `/loft/seasons/<year>/birds/<id>/` | — | `{removed}` |
| POST `/loft/seasons/<year>/pairs/` | `{number?, sire, dam, region?, attest: true}` | 201 pareja. Sin `region`: la de su última pareja, la del país de la cuenta o la de por defecto |
| DELETE `/loft/seasons/<year>/pairs/<id>/` | — | `{removed}` (los pichones siguen en el año) |
| POST `/loft/seasons/<year>/pairs/<id>/young/` | `{rings: [...] o "a, b", attest: true}` | `{added, errors}` (máx. 40) |
| POST `/loft/seasons/<year>/ring-series/` | `{prefix, first, last, attest: true}` | 201 serie |
| DELETE `/loft/seasons/<year>/ring-series/<id>/` | — | `{removed}` |
| POST `/loft/seasons/<year>/records/` | multipart `photo` | 202 en cola, 201 leída, 422 foto no válida (`problem`, `problem_tip`) |
| GET `/loft/records/<id>/` | — | `{status, outcome, problem, slow, data: {pairs, birds}}`. Consultar cada 3 s mientras `status = queued` |
| GET `/loft/records/<id>/photo/` | — | JPEG |
| POST `/loft/records/<id>/confirm/` | `{pairs: [{number, sire, dam, young: []}], birds: [{ring, name, sex, category}], region?, attest: true}` | todo o nada: `{saved, notices}` |
| POST `/loft/records/<id>/discard/` | — | `{discarded}` |
| GET `/loft/history/` | `q, situation (active\|sold\|gifted\|lost\|dead), cursor` | palomas que son o fueron tuyas con `loft_status` |

## Pedigríes

| Método y ruta | Cuerpo | Respuesta |
|---|---|---|
| GET `/pedigrees/uploads/` | — | subidas sin terminar |
| POST `/pedigrees/uploads/` | multipart `photo`, o `{manual: true}` | 202 en cola / 201 leída. 422 `not_pedigree`; 3 fotos que no son pedigríes en 24 h pausan las subidas 1 hora (423) |
| GET `/pedigrees/uploads/<id>/` | — | `{status, outcome, slow, root, nodes: [14 posiciones con confidence y doubtful], verification, loft_choices, saved_pigeon}` |
| POST `/pedigrees/uploads/<id>/manual/` | — | deja de esperar a la IA y sigue a mano |
| POST `/pedigrees/uploads/<id>/review/` | `{ring, name?, sex?, year?, nodes: {"S": {ring, name}, "D": {...}, "SS": ...}, attest: true}` | verifica el árbol; `verification` y `loft_choices`. 409 `ring_taken` |
| POST `/pedigrees/uploads/<id>/save/` | `{loft_positions: ["root", "S", ...]}` | 201 `{pigeon, has_conflicts, loft_added, loft_skipped}`. Solo se añaden al palomar las marcadas |
| POST `/pedigrees/uploads/<id>/discard/` | — | `{discarded}` |
| GET `/pedigrees/uploads/<id>/photo/` | — | JPEG |

Posiciones: `S` padre, `D` madre, `SS` abuelo paterno, `SD` abuela paterna, `DS`, `DD`, y así hasta la 3.ª
generación (14 en total). En `loft_choices`, `selectable: false` lleva el motivo (en disputa, dudosa o de otro palomar).

## Disputas, avisos, créditos y emparejar

| Método y ruta | Cuerpo / parámetros | Respuesta |
|---|---|---|
| GET `/disputes/` | `status (open\|resolved\|rejected)` | casos en los que eres parte, con tu `role` |
| GET `/disputes/<id>/` | — | caso + `messages`, `actions`, `issues`, `typo_suggestion` |
| POST `/disputes/<id>/messages/` | `{body}` (máx. 2.000) | caso actualizado |
| POST `/disputes/<id>/actions/` | `{action: withdraw\|confirm_typo\|accept_declared\|no_agreement\|dna}` | caso actualizado |
| GET `/notifications/` | `unread, cursor` | avisos + `unread` |
| POST `/notifications/read/` | `{ids: [...]}` o `{all: true}` | `{marked}` |
| GET/PATCH `/notifications/preferences/` | `{marketing_opt_in}` | preferencias |
| GET `/credits/` | `cursor` | `{balance, packs, card_payments, prices, unlocked, downloads, referral, results: movimientos}` |
| POST `/credits/checkout/` | `{credits: 5\|10\|25\|50}` | 201 `{checkout_url}` de Stripe. Al pagar, Stripe vuelve a la página de créditos de la web |
| GET `/pairing/` | sin parámetros | tus palomas activas para proponer (`sires`, `dams`) |
| GET `/pairing/` | `sire, dam` | COI, antepasados comunes, perfil por distancia, historial, avisos (`checks`) |
| GET `/pairing/` | solo `sire` o solo `dam`, `order=coi` | candidatas de tu palomar con su COI |

Emparejar solo usa palomas que la cuenta ve completas (suyas o desbloqueadas).
