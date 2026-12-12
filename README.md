# LoftProof

**Prove your pedigree.** Plataforma para verificar pedigríes de palomas mensajeras con lo que hace cada familia en carreras y derbies one loft.

Estado: **backend v0.2** (registro de criadores, subida de pedigríes con IA, verificación, ficha de paloma, ES/EN) + **prototipo v0.11** (diseño de referencia).

## Qué hay en este repositorio

| Carpeta | Contenido |
|---|---|
| `backend/` | Aplicación Django 5.2 (LTS): cuentas, palomas y anillas, carreras y resultados, puntuación familiar, registro encadenado, políticas versionadas y panel de administración. |
| `prototype/` | Prototipo navegable en un solo `index.html` (ES/EN), con sus imágenes en `img/`. Es la referencia de diseño y de comportamiento. |
| `docs/legal/` | Términos de uso, Política de privacidad y Fuentes de datos y verificación, en español e inglés. Borradores pendientes de revisión legal. |
| `deploy/` | `setup-server.sh` prepara el VPS una vez; `deploy.sh` publica o actualiza la aplicación. |

Guías rápidas: [`docs/ESTRUCTURA.md`](docs/ESTRUCTURA.md) (dónde está cada cosa) y [`docs/SEGURIDAD.md`](docs/SEGURIDAD.md) (todas las protecciones y cómo ajustarlas).

## Backend

| App | Qué hace |
|---|---|
| `accounts` | Cuentas con email, palomar, país, uso principal, estado (activa, en revisión, suspendida, cerrada) y conflictos. |
| `pigeons` | Palomas con anilla normalizada (`PAÍS-AA-NÚMERO`), padres, estado del vínculo, puntuación familiar y declaración de veracidad. Declaraciones de pichones de cada criador. |
| `races` | Carreras con tipo, tamaño del lote y permiso de la fuente; resultados por paloma. Solo cuentan las fuentes permitidas. Importación de resultados (fuentes, robots.txt, tablas HTML o CSV): las palomas que no existen se crean sin reclamar. |
| `ledger` | Registro encadenado con SHA-256. La base de datos impide borrar o editar entradas; solo se pueden anonimizar sin romper la cadena. |
| `legal` | Versiones de las políticas (inmutables al publicarse) y aceptaciones con fecha, IP y huella del texto. |
| `pedigrees` | Subida de pedigrí: foto reducida y sin metadatos → lectura con IA → revisión y declaración de veracidad → verificación contra el registro → guardar. Disputas y regla de los 3 conflictos. |
| `loft` | Palomar por años: parejas numeradas con sus pichones, palomas del palomar y otras; subida por foto con control de nitidez y lectura con IA; todas las palomas que fueron del criador con notas privadas (vendida, regalada, perdida, muerta, otro); pedidos de dueño de palomas importadas. |
| `notify` | Avisos en la web (campana), cola de correos y campañas de marketing con baja en un clic. |
| `directory` | Directorio de one loft y clubes por país, estado y ciudad: fichas con costos, fechas y calendario, auditoría antes de publicar, cuenta del organizador y correos a organizadores (desactivados hasta que se activen en el panel). |
| `web` | Web pública en español e inglés: inicio, registro (abierto, con código de invitación opcional), acceso con límite de intentos, mi cuenta, subida, ficha de paloma y políticas. |
| `core` | `/healthz` y el acceso a la IA de Claude: Haiku por defecto, Sonnet solo como respaldo. |

El panel de administración se organiza por categorías en `backend/core/admin_categories.py`: para añadir un modelo nuevo al panel basta una línea ahí (si se olvida, aparece en «Otros»). La portada (pendientes y cifras) sale de `core/admin_dashboard.py` y el tema de `static/admin_loftproof/`.

Comandos útiles (dentro de `backend/`). En el servidor, como root, se escriben con `loftproof` delante en vez de `python manage.py` (por ejemplo `loftproof rastrear_fuente --fuente 1`); esa orden la instala `deploy.sh`:

- `python manage.py recalcular_puntuaciones [ANILLAS…]`: recalcula la puntuación familiar. Con `--pendientes` solo las que tocan (lo hace solo un temporizador cada hora).
- `python manage.py verificar_registro`: comprueba que nadie alteró el registro encadenado. También hay un botón «Verificar la cadena» en el panel.
- `python manage.py recalcular_parejas [--todas]`: recalcula el ranking de parejas reproductoras por región (lo hace solo un temporizador cada 10 minutos). Solo entran las parejas declaradas en el palomar de un criador para una región, con los pichones declarados antes de que empiece allí la temporada de pichones.
- `python manage.py procesar_lecturas`: lector de fotos con IA en segundo plano (servicio `loftproof-reader`, siempre en marcha).
- `python manage.py procesar_importaciones`: importa las páginas de resultados en cola (lo hace solo un temporizador cada 5 minutos).
- `python manage.py importar_resultados --fuente ID --url … --carrera … --fecha AAAA-MM-DD --pais XX`: importa una página ahora mismo.
- `python manage.py inspeccionar_fuente --fuente ID --url … [--elegir seasonId=15] [--abrir N] [--breve]`: enseña las tablas y enlaces de una página antes de importarla; no guarda nada.
- `python manage.py revisar_web URL`: primera revisión de una web de resultados nueva: qué dice su robots.txt, dónde están sus términos y si sus tablas traen anillas. No guarda nada.
- `python manage.py rastrear_fuente --fuente ID [--temporada VALOR | --todas] [--encolar]`: encuentra las carreras de más de 100 millas (final, hot spots y demás carreras; nunca entrenamientos) de una fuente por temporadas. La distancia mínima se cambia con `RACE_MIN_DISTANCE_KM` en `/etc/loftproof/loftproof.env`. Con `--reimportar` vuelve a importar las carreras ya cargadas de esas temporadas (por ejemplo, tras mejorar la lectura de anillas). Sin `--encolar` solo enseña lo que haría.
- `python manage.py rastrear_activas [--encolar] [--ultimas N]`: busca carreras nuevas en las temporadas más recientes (2 por defecto) de todas las fuentes activas con permiso y rastreo configurado, y las encola. Lo hace solo un temporizador cada día (`loftproof-crawl`, hacia las 6:15); sin `--encolar` es una simulación. Una fuente desactivada no se toca. Lo dudoso se avisa en el registro (`journalctl -u loftproof-crawl`). El histórico completo sigue siendo a mano con `rastrear_fuente --todas --encolar`.
- `python manage.py cargar_directorio [--simular]`: carga las fichas auditadas de `directory/listings.py` y publica las completas (lo hace `deploy.sh`). No toca las que el organizador ya actualizó ni las que pidió eliminar, y no envía correos.
- `python manage.py correos_directorio [--max N]`: encola los correos a organizadores (aviso de ficha publicada, invitaciones y recordatorio anual). Lo hace solo un temporizador cada día; con los correos desactivados en el panel no envía nada.
- `python manage.py unir_carreras`: une a cada ficha del directorio las carreras de su organizador (mismo nombre o misma página de resultados). Lo hace el mismo temporizador.
- `python manage.py recordatorios_cierre [--max N]`: encola el recordatorio del cierre de declaraciones a los palomeros. Lo hace el mismo temporizador; apagado en el panel, no envía nada.
- `python manage.py cargar_politicas`: crea la versión 1 de las políticas desde `docs/legal` (solo si no existen).

### Dependencias

`backend/requirements.txt` dice qué librerías usamos y en qué rango de versiones. `backend/requirements.lock` fija las versiones exactas con su huella: es lo que instalan el servidor y las pruebas. Para actualizar librerías (y volver a pasar las pruebas):

```
cd backend
pip install uv
uv pip compile requirements.txt --python-version 3.12 --python-platform x86_64-manylinux_2_28 --generate-hashes --no-header -o requirements.lock
```

### Desarrollo local

Necesitas PostgreSQL 16 con un usuario que pueda crear bases de datos.

```
cd backend
python3 -m venv .venv && .venv/bin/pip install --require-hashes -r requirements.lock
export DJANGO_DEBUG=1 DATABASE_URL=postgres://loftproof:CLAVE@127.0.0.1:5432/loftproof
.venv/bin/python manage.py migrate
.venv/bin/python manage.py test
```

Las pruebas comparan la puntuación y la normalización de anillas con el prototipo (`pigeons/tests/fixtures/prototype_parity.json`).

## Despliegue en el VPS

En la consola del servidor, como root:

```
curl -fsSLo setup-server.sh https://raw.githubusercontent.com/AdrielCorzo/LoftProof/main/deploy/setup-server.sh
bash setup-server.sh        # solo la primera vez
curl -fsSLo deploy.sh https://raw.githubusercontent.com/AdrielCorzo/LoftProof/main/deploy/deploy.sh
bash deploy.sh              # cada vez que haya código nuevo
```

Aviso de mantenimiento: `bash /srv/loftproof/app/deploy/mantenimiento.sh on` muestra «Temporalmente fuera de servicio» a todos y `off` lo quita. El mismo aviso sale solo si la aplicación se cae, y `deploy.sh` lo activa mientras actualiza.

Políticas: los textos están en `docs/legal`. Al cambiarlos, sube el número de «Versión» del encabezado y describe el cambio en `docs/legal/cambio.json`; el despliegue publica esa versión (aunque el servidor se haya saltado alguna) y, si es importante, pide a todos que la acepten.

Créditos y pagos: 1 crédito = 1 dólar. Cada cuenta nueva recibe 5 de regalo (`CREDITS_WELCOME`). Ver toda la información de una paloma cuesta 1 y su pedigrí en PDF, 3 (precios en `backend/config/payments.py`); si no tenemos más que la ficha básica, no se cobra. Para cobrar con tarjeta, crea en Stripe un webhook a `https://loftproof.com/pagos/stripe/webhook/` con los eventos `checkout.session.completed`, `checkout.session.async_payment_succeeded` y `checkout.session.expired`, y añade `STRIPE_SECRET_KEY` y `STRIPE_WEBHOOK_SECRET` en `/etc/loftproof/loftproof.env`; después `systemctl restart loftproof`. Sin esas claves, la página «Mis créditos» pide escribir a contact@loftproof.com y los créditos se añaden desde el panel (Cuentas → la cuenta → «Agregar o quitar»).

Copias de seguridad: `deploy.sh` programa una copia cada noche (base de datos y fotos) y hace la primera al instalarse. Para restaurar: `bash /srv/loftproof/app/deploy/restore.sh`. Las copias quedan en el propio servidor: activa también las copias automáticas del VPS en Hostinger o una copia externa (ver `deploy/backup.sh`).

`deploy.sh` trae el código, instala dependencias, aplica migraciones, reinicia Gunicorn y configura Nginx con HTTPS. Sin dominio usa un certificado autofirmado para la IP. Con dominio: `bash deploy.sh --domain app.ejemplo.com --email tu@ejemplo.com`. El script no cambia nada si el dominio todavía no apunta al servidor.

Dominio principal: `loftproof.com`. El antiguo, `loftproof.cloud`, redirige con un 301 que conserva la ruta, así que los códigos QR de los pedigríes ya impresos siguen funcionando (por eso hay que renovar `loftproof.cloud` siempre). Se configura una vez con `bash deploy.sh --domain loftproof.com --email TU_CORREO --redirect-from loftproof.cloud`; queda guardado y las siguientes veces basta `bash deploy.sh`.

La primera vez te pide crear la cuenta de administrador y al final muestra la dirección del panel. Esa dirección es aleatoria y está guardada en `/etc/loftproof/loftproof.env`, junto con las credenciales, nunca en GitHub.

Si el repositorio pasa a privado, `deploy.sh` muestra una clave de despliegue de solo lectura que el dueño del repositorio debe añadir en GitHub (Settings → Deploy keys).

## Límites actuales

- El registro está abierto y el código de invitación es opcional. Cada cuenta tiene su código: quien invita recibe `CREDITS_REFERRAL` créditos (3) cuando el invitado activa su cuenta, como mucho `REFERRALS_PER_MONTH` (20) cada 30 días. Para cerrarlo otra vez: `SIGNUP_OPEN=0` en `/etc/loftproof/loftproof.env` (entonces hace falta el código general `SIGNUP_INVITE_CODE` o el de un palomero). Las políticas siguen pendientes de revisión por un abogado.
- Importación de resultados: hay un lector genérico de tablas HTML y CSV. Cada web nueva se da de alta en el panel (Carreras → Fuentes de resultados) con su permiso; si su tabla es rara, se ajustan las columnas en «columnas». Las carreras nuevas de las fuentes con rastreo configurado se descubren solas cada día; en las demás las páginas se añaden en Importaciones.
- La puntuación se recalcula sola: al momento para la familia afectada (resultados, pedigríes, pichones, disputas) y cada hora por lotes para el resto. Sus parámetros se editan en el panel y la explicación pública está en /preguntas/.
- Los textos legales tienen datos entre corchetes por completar y necesitan revisión de un abogado.
- Traducciones: `backend/locale/en`. Tras cambiar textos: `python manage.py makemessages -l en`, traducir y `compilemessages` (se suben los `.mo`).
- Sin dominio, el certificado HTTPS es autofirmado y el navegador muestra una advertencia.
