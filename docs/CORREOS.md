# Correos y avisos automáticos

Los textos están en `backend/notify/emails.py` (español) y su inglés en `backend/locale/en/LC_MESSAGES/django.po`.
Todos usan la plantilla `backend/notify/templates/notify/email.html`, que se adapta a móvil y a escritorio.

## Idioma

Cada cuenta guarda su idioma en la base de datos (`User.language`, «es» o «en»):

- Al registrarse, el de la página: español en `/`, inglés en `/en/`. Quien llega con el navegador en español ve
  la web en español; con inglés o cualquier otra lengua, en inglés.
- Después se actualiza solo con lo que la persona usa: las páginas que visita o, en la aplicación, la cookie del
  selector y el idioma del navegador (`Accept-Language`). El panel, `robots.txt`, `healthz` y los avisos de pago
  no lo cambian.
- El administrador puede corregirlo en Panel → Cuentas → la cuenta → «Subidas y avisos» → idioma.

Los avisos y correos se escriben en ese idioma, también el botón y el enlace (`/caso/5/` o `/en/caso/5/`).
Las campañas llevan los dos textos y cada cuenta recibe el suyo.

## Qué se envía en cada situación

«Aviso» es la campana de la web. «Al momento» sale en la misma petición; el resto entra en la cola, que el
servidor vacía cada minuto (`manage.py enviar_correos`).

| Situación | Correo | Aviso | Texto (`emails.py`) | Dónde se dispara |
|---|---|---|---|---|
| Registro con confirmación de email activada | Sí, al momento | No | `activation` | `web/views.py` (send_activation) |
| Cuenta creada (o activada, si se pide confirmar el email) | Sí | No | `welcome` | `web/views.py` (send_welcome) |
| Pide restablecer la contraseña | Sí, al momento | No | `password_reset` | `web/forms.py` (ResetForm) |
| Contraseña cambiada desde el enlace | Sí | No | `password_changed` | `web/views.py` (PasswordChangedView), `api/views_auth.py` |
| Otro palomar declara un padre o una madre distintos | Sí | Sí | `case_opened` | `pedigrees/cases.py` (announce_new) |
| Anilla dudosa en un pedigrí subido por otro palomar | Sí | Sí | `case_opened` | `pedigrees/cases.py` (announce_new) |
| Mensaje nuevo en el chat de un caso | Sí, uno por hora y caso, sin el texto del mensaje | Sí, con el texto | `case_message` | `pedigrees/cases.py` (post_message) |
| Piden una prueba de ADN en un caso | Sí | Sí | `case_dna` | `pedigrees/cases.py` (do_action) |
| Una parte indica que no hay acuerdo | Sí | Sí | `case_no_agreement` | `pedigrees/cases.py` (do_action) |
| Las dos partes sin acuerdo: decide LoftProof | Sí, a las dos | Sí | `case_escalated` | `pedigrees/cases.py` (do_action) |
| Caso cerrado (retirado, corregido, aceptado, rechazado o sin cambios) | Sí | Sí | `case_closed` | `pedigrees/cases.py` (do_action) |
| 3 fotos seguidas que no son pedigríes: subidas en pausa 1 hora | No | Sí | `uploads_paused` | `core/security.py` |
| Cuenta a revisión por fotos no válidas | Sí | Sí | `account_in_review("images")` | `core/security.py` |
| Cuenta a revisión por pedigríes en conflicto | Sí | Sí | `account_in_review("conflicts")` | `pedigrees/services.py` (save_upload) |
| El administrador pasa la cuenta a revisión, la suspende o la reactiva | Sí | Sí | `account_in_review`, `account_suspended`, `account_reactivated` | `accounts/admin.py` (_announce_status) |
| El administrador agrega o quita créditos | Sí | Sí | `credits_added`, `credits_removed` | `accounts/admin.py` (credits_view) |
| Compra de créditos con tarjeta pagada | Sí | Sí | `purchase_paid` | `credits/payments.py` (fulfill) |
| Alguien se registra con tu código de invitación | Sí | Sí | `referral` | `credits/services.py` (grant_referral) |
| Pedido de dueño aprobado o rechazado | Sí | Sí | `claim_approved`, `claim_rejected` | `loft/admin.py` |
| El organizador sube los resultados de una carrera | Sí | Sí | `results_received` | `directory/results.py` (save_upload) |
| El equipo importa o rechaza esos resultados | Sí | Sí | `results_imported`, `results_rejected` (con el motivo) | `directory/results.py` |
| Un one loft sube su lista de inscritos y hay palomas tuyas sin padre o madre | Sí | Sí | `entry_without_parents` | `directory/entries.py` (notify_owners), una vez por temporada y ficha |
| Recordatorio del cierre de declaraciones (ver abajo) | Sí | No | `deadline_weekly`, `deadline_last`, `deadline_one_week` | `loft/reminders.py` (run) |
| El organizador de una ficha del directorio pide entrar | Sí, al momento, al email de contacto de la ficha | No | `organizer_access` | `web/views_directory.py` (listing_access) |
| Novedades y avisos de servicio que escribe el administrador | Según la campaña | Según la campaña | El de la campaña (ES y EN) | Panel → Marketing y avisos → Campañas |

Los cambios importantes de las políticas se avisan con una campaña de tipo «Aviso de servicio».

## Para añadir un correo

1. Escribe su función en `emails.py`: devuelve `(asunto, texto)`. Asunto de 70 caracteres como mucho, con la
   anilla o el dato delante.
2. Llama a `notify(cuenta, emails.la_funcion, url=…, email=True)` (correo y aviso) o a `email_user(…)` (solo correo).
3. Añade el inglés en `django.po`, compila (`compilemessages`) y apúntalo en la tabla de arriba.
4. Añádelo a `CATALOG` en `backend/notify/tests/test_emails.py`: la prueba falla si le falta el inglés.

## Correos a organizadores del directorio

Son cuatro y sus textos (ES y EN) se editan en Panel → Marketing y avisos → Correos a organizadores. **Empiezan
desactivados**: mientras un correo no esté activo no sale ninguno, ni a mano ni con el temporizador. Cada organizador
lo recibe en el idioma de su ficha (inglés por defecto en Estados Unidos y Canadá, español en los países de habla
hispana; se cambia en la ficha).

| Correo | A quién | Cuándo |
|---|---|---|
| Bienvenida: ficha publicada, usuario y enlace para crear la contraseña (`listed`) | Fichas publicadas con email de contacto que todavía no lo recibieron | Una sola vez por ficha |
| Invitación a subir resultados (`results`) | Fichas que recibieron la bienvenida y no subieron ningún resultado | Una sola vez, 14 días después de la bienvenida (`DIRECTORY_RESULTS_INVITE_DAYS`) |
| Pedigríes de los participantes antes de la inscripción (`pedigrees`) | Fichas que recibieron la bienvenida y tienen una fecha límite próxima: el día en que el one loft empieza a recibir pichones (`intake_from`) o el cierre de declaraciones de su país (primer día de la temporada de pichones de la región) | Una vez por temporada (300 días), 45 días antes de esa fecha (`DIRECTORY_PEDIGREE_INVITE_DAYS`). Si no hay ninguna fecha, no sale |
| Recordatorio anual (`yearly`) | Fichas que ya recibieron la bienvenida | Cuando pasan 330 días del último correo, salvo que el organizador haya actualizado su ficha en los últimos 90 días |

- Pedigríes de los participantes: el correo explica que, si los palomeros declaran sus parejas y pichones antes de la inscripción, cada paloma que vuela en el one loft o el club queda con sus padres reales y, si gana o sale a subasta, con los resultados de su familia. Su botón lleva a la sección «El pedigrí de cada paloma que vuela contigo» de la ficha (`#pedigris`), donde el organizador copia un mensaje en español y en inglés para sus participantes con su enlace de invitación (`/cuenta/registro/?ref=CÓDIGO`): cada palomero que se registra con él le da `CREDITS_REFERRAL` créditos, hasta `REFERRALS_PER_MONTH` al mes. La bienvenida lleva también un párrafo sobre esto.
- Entre dos correos a la misma ficha pasan al menos 7 días: la invitación de pedigríes y el recordatorio anual se esperan entre sí y a la invitación de resultados.
- Usuario y contraseña: la bienvenida dice cuál es el usuario (`{usuario}`, su email) y su botón abre la página donde
  crea la contraseña y acepta las Normas para one loft y clubes. El enlace vale 30 días
  (`DIRECTORY_PASSWORD_LINK_DAYS`) y un solo uso: en cuanto hay contraseña deja de servir. No se envía una contraseña
  escrita: quedaría en el buzón del organizador y en nuestra cola de correos.
- Qué lo dispara: el temporizador diario `loftproof-directory` (`manage.py correos_directorio`, hacia las 10:40) o la
  acción «Enviar el aviso de ficha publicada» en la lista de fichas.
- Tope: `DIRECTORY_EMAILS_PER_RUN` correos al día (40), para no dañar la reputación del remitente.
- Cómo se para: desactivando el correo en el panel. Cada envío queda apuntado en la ficha y en el registro
  encadenado, así que ejecutarlo dos veces no repite ninguno. Los errores de envío se ven en la cola de correos.
- Con la bienvenida se crea el usuario del organizador (sin contraseña hasta que la crea desde el enlace).
- Fichas sin email (el organizador solo publica teléfono o un formulario): no reciben correos. En su página del
  panel sale un mensaje listo, en inglés y español, con su enlace, para enviarlo por WhatsApp, SMS o su formulario.
  Al abrirlo, el organizador escribe su email, se crea su usuario y le llega el enlace para la contraseña. La lista de
  fichas se puede filtrar por «email de contacto: vacío».
- Marcas que se sustituyen en el texto: `{nombre}`, `{tipo}`, `{lugar}`, `{fecha}` (última revisión), `{temporada}`,
  `{usuario}` y `{cierre}` (la fecha límite para declarar parejas y pichones).
- Al pie de cada correo van siempre dos enlaces: «No recibir más correos sobre esta ficha» y «Eliminar mi ficha y mi
  usuario de LoftProof». Los dos piden un clic de confirmación en la página (un antivirus que abre el enlace no da de
  baja ni borra nada).
- Dirección postal: en Estados Unidos la ley CAN-SPAM la exige en correos comerciales como estos. Se pone con
  `MAIL_POSTAL_ADDRESS` en `/etc/loftproof/loftproof.env` (vale un apartado de correos) y sale al pie de todos los
  correos. El panel avisa mientras falte.

## Recordatorio del cierre de declaraciones a palomeros

Correo automático `deadline` (Panel → Marketing y avisos → Correos automáticos a palomeros). **Empieza apagado**.
Lo envía cada día el temporizador del directorio (`manage.py recordatorios_cierre`), como mucho
`DEADLINE_REMINDERS_PER_RUN` correos al día (1000).

- A quién: cuentas activas de criadores y competidores que no lo desactivaron. Región: la de su última pareja o, si
  no tiene parejas, la de su país. Solo regiones disponibles y con «fechas confirmadas» marcado.
- Quien todavía no subió nada a su palomar: uno cada semana (a 7, 14, 21… días del cierre) y el último el día anterior.
  Empieza 8 semanas antes del cierre (`DEADLINE_REMINDER_WEEKS`; con 0 no hay tope y saldría todo el año, lo que
  lleva los correos a spam).
- Quien ya subió algo (palomas, parejas o pichones): solo el de una semana antes.
- No se repite: la cuenta guarda la fecha prevista del último (`deadline_reminded_on`). Si el temporizador no corre un
  día, el siguiente lo recupera dentro de la misma semana.
- Baja: enlace propio al pie y en la cabecera `List-Unsubscribe` (`/avisos/cierre/baja/<token>/`, pide un clic), o la
  casilla en Avisos. No toca la baja de novedades.
- Prueba: acción «Enviarme una prueba a mi email» en el panel (envía los 3 correos).

## Lista de inscritos de un one loft

El organizador sube desde su ficha (`#inscritos`) un Excel o CSV por temporada. Se guardan solo la anilla y el
palomar. El informe dice cuántas tienen padre y madre en LoftProof y cuáles no, por palomar. A los dueños con cuenta
de palomas inscritas sin padres se les avisa una vez por temporada y ficha (`entry_without_parents`). Límites:
`DIRECTORY_ENTRIES_MAX_ROWS` (20 000 filas) y `DIRECTORY_ENTRIES_PER_DAY` (10 listas al día).

