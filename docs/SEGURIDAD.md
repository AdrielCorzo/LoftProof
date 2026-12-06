# Seguridad de LoftProof

Todas las protecciones del sitio, qué hacen y dónde están. Los **números** se cambian en un solo archivo, `backend/config/security.py`, o con una variable del mismo nombre en `/etc/loftproof/loftproof.env` del servidor (y luego `systemctl restart loftproof`).

## 1. Cuentas y acceso

| Protección | Qué hace | Regla | Código |
|---|---|---|---|
| Registro por invitación | Solo crea cuenta quien tenga el código | `SIGNUP_INVITE_CODE`, `SIGNUP_OPEN` | `web/views.py` (signup) |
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
| Gasto de IA | Máximo de lecturas con IA por cuenta y día | `AI_READS_PER_USER_PER_DAY` = 10 | `web/views.py` (upload_start) |
| **Fotos que no son pedigríes** | 3 en 24 h pausan las subidas 1 hora | `BAD_IMAGES_LIMIT` = 3, `BAD_IMAGES_BLOCK_MINUTES` = 60 | `core/security.py` |
| **Reincidencia** | A los 3 bloqueos la cuenta pasa a revisión del administrador | `UPLOAD_BLOCKS_BEFORE_REVIEW` = 3 | `core/security.py` |
| Pedigríes en conflicto | 3 pedigríes que chocan con el registro mandan la cuenta a revisión | `PEDIGREE_CONFLICTS_BEFORE_REVIEW` = 3 | `pedigrees/services.py` |
| Declaración de veracidad | Obligatoria en cada pedigrí; queda sellada en el registro | — | `web/forms.py`, `pedigrees/services.py` |
| IA no manipulable | Lo que escriben los usuarios se pasa a la IA como datos, nunca como órdenes | — | `pedigrees/cases.py` |

Las cuentas en revisión se ven en el panel: **Pendiente → Cuentas en revisión**. Para reactivar: Cuentas → seleccionar → «Reactivar». Cada detección queda en **Registro y seguridad → Eventos de seguridad**.

## 3. Disputas

| Protección | Qué hace | Regla | Código |
|---|---|---|---|
| Las resuelven los palomeros | Solo las partes del caso pueden verlo y actuar; nadie cambia el árbol de otro sin su acuerdo | — | `pedigrees/cases.py` |
| Intervención de LoftProof | Solo tras 3 meses sin acuerdo, o si las dos partes indican que no hay acuerdo | `DISPUTE_STAFF_AFTER_DAYS` = 90 | `pedigrees/cases.py`, `pedigrees/models.py` |
| Chat | Límite de mensajes por hora; emails ocultos entre las partes | `CASE_MESSAGES_PER_HOUR` = 30 | `web/views.py` (case_detail) |

## 4. Datos y registro

| Protección | Qué hace | Código |
|---|---|---|
| Registro encadenado | Cada acción importante se sella con SHA-256; la base de datos impide editar o borrar entradas | `ledger/`, migración `0002_append_only_guard` |
| Panel en ruta secreta | La dirección del panel es aleatoria y está solo en el servidor | `DJANGO_ADMIN_URL` |
| Cambios del administrador | Todo cambio hecho en el panel queda en el registro | `core/admin_mixins.py` |
| Buscador con sesión | Solo busca quien tiene cuenta: evita copiar la base de datos desde fuera | `web/views.py` (search_view) |
| Secretos fuera del código | Claves y contraseñas solo en `/etc/loftproof/loftproof.env` | `deploy/` |

## 5. Navegador y servidor

HTTPS obligatorio con certificado renovado solo, cookies seguras, protección CSRF, cabeceras contra incrustación y rastreo (`config/security.py`); firewall con solo SSH/HTTP/HTTPS, Fail2ban y actualizaciones automáticas (`deploy/setup-server.sh`); la app corre con un usuario sin privilegios (`deploy/deploy.sh`).

## 6. Correo

Sin configurar el correo saliente **no sale ningún email**: quedan en cola (panel → Marketing y avisos → Cola de correos) y la activación por email queda desactivada. Para activarlo, crea el buzón y añade en `/etc/loftproof/loftproof.env`:

```
EMAIL_HOST=smtp.hostinger.com
EMAIL_PORT=465
EMAIL_HOST_USER=contact@loftproof.cloud
EMAIL_HOST_PASSWORD=la-contraseña-del-buzón
```

Después: `systemctl restart loftproof`. Las novedades (marketing) solo se envían a quien marcó la casilla y cada email lleva enlace de baja; los avisos de servicio se envían siempre.

## Pendiente (no implementado todavía)

- Doble factor para el administrador.
- Copias de seguridad diarias fuera del servidor.
- Antivirus sobre las fotos subidas (hoy se reprocesan, lo que elimina contenido incrustado).
