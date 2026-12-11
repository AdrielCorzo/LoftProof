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
| Novedades y avisos de servicio que escribe el administrador | Según la campaña | Según la campaña | El de la campaña (ES y EN) | Panel → Marketing y avisos → Campañas |

Los cambios importantes de las políticas se avisan con una campaña de tipo «Aviso de servicio».

## Para añadir un correo

1. Escribe su función en `emails.py`: devuelve `(asunto, texto)`. Asunto de 70 caracteres como mucho, con la
   anilla o el dato delante.
2. Llama a `notify(cuenta, emails.la_funcion, url=…, email=True)` (correo y aviso) o a `email_user(…)` (solo correo).
3. Añade el inglés en `django.po`, compila (`compilemessages`) y apúntalo en la tabla de arriba.
4. Añádelo a `CATALOG` en `backend/notify/tests/test_emails.py`: la prueba falla si le falta el inglés.
