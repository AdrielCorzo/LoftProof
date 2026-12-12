#!/usr/bin/env bash
# LoftProof — despliegue del backend en el VPS (Ubuntu 24.04). Ejecutar como root.
#
# Requisito: haber ejecutado antes deploy/setup-server.sh.
#
# Uso:
#   bash deploy.sh                                          # con la IP y un certificado autofirmado
#   bash deploy.sh --domain app.ejemplo.com --email tu@ejemplo.com   # con dominio y Let's Encrypt
#   bash deploy.sh --domain nuevo.com --email tu@ejemplo.com --redirect-from viejo.cloud
#                                    # además, viejo.cloud (y www.viejo.cloud) redirigen con 301 a nuevo.com
#   bash deploy.sh --redirect-from none                      # quita las redirecciones guardadas
#
# El dominio, el correo y las redirecciones se guardan en /etc/loftproof/deploy.conf: las siguientes veces
# basta con «bash deploy.sh».
#
# Se puede ejecutar todas las veces que haga falta: cada vez trae el último código de GitHub,
# instala dependencias, aplica migraciones y reinicia el servicio.

set -euo pipefail

# Se ejecuta desde una copia temporal: así, cuando git actualiza este mismo archivo,
# bash no lee a medias la versión nueva.
if [ "${LOFTPROOF_DEPLOY_COPY:-}" != "1" ]; then
  COPY="$(mktemp /tmp/loftproof-deploy.XXXXXX)"
  cp "$(readlink -f "$0")" "$COPY"
  LOFTPROOF_DEPLOY_COPY=1 exec bash "$COPY" "$@"
fi

REPO_HTTPS="https://github.com/AdrielCorzo/LoftProof.git"
REPO_SSH="git@github.com:AdrielCorzo/LoftProof.git"
BRANCH="main"
APP_USER="loftproof"
HOME_DIR="/srv/loftproof"
APP_DIR="$HOME_DIR/app"
BACKEND="$APP_DIR/backend"
VENV="$HOME_DIR/venv"
ENV_FILE="/etc/loftproof/loftproof.env"
CONF="/etc/loftproof/deploy.conf"
STATIC_DIR="/var/www/loftproof/static"
ACME_DIR="/var/www/letsencrypt"
SSL_DIR="/etc/ssl/loftproof"
LOG="/var/log/loftproof-deploy.log"
# Huella publicada por GitHub de su clave ed25519 de SSH.
GITHUB_ED25519_FP="SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU"

ORIG_ARGS=("$@")
ARG_DOMAIN=""
ARG_EMAIL=""
ARG_REDIRECT=""
ARG_REDIRECT_SET=0
while [ $# -gt 0 ]; do
  case "$1" in
    --domain) ARG_DOMAIN="${2:-}"; shift 2 ;;
    --email) ARG_EMAIL="${2:-}"; shift 2 ;;
    --redirect-from)
      ARG_REDIRECT_SET=1
      if [ "${2:-}" != "none" ]; then ARG_REDIRECT="${ARG_REDIRECT:+$ARG_REDIRECT }${2:-}"; fi
      shift 2 ;;
    *) echo "Opción desconocida: $1" >&2; exit 1 ;;
  esac
done

if [ "$(id -u)" -ne 0 ]; then echo "Ejecuta este script como root." >&2; exit 1; fi
if [ ! -f "$ENV_FILE" ]; then echo "Falta $ENV_FILE: ejecuta primero setup-server.sh." >&2; exit 1; fi
# (Si este script se relanzó a sí mismo con la versión nueva, la salida ya se está guardando.)
[ "${LOFTPROOF_DEPLOY_FRESH:-}" = "1" ] || exec > >(tee -a "$LOG") 2>&1
step() { printf '\n==> %s\n' "$*"; }
fail() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }
as_app() { sudo -u "$APP_USER" -H "$@"; }

DOMAIN=""
EMAIL=""
REDIRECT_FROM=""
# shellcheck disable=SC1090
[ -f "$CONF" ] && . "$CONF"
DOMAIN="${ARG_DOMAIN:-$DOMAIN}"
EMAIL="${ARG_EMAIL:-$EMAIL}"
[ "$ARG_REDIRECT_SET" = "1" ] && REDIRECT_FROM="$ARG_REDIRECT"
if [ -n "$DOMAIN" ] && [ -z "$EMAIL" ]; then fail "Con --domain hace falta --email (para avisos de Let's Encrypt)."; fi
if [ -n "$REDIRECT_FROM" ] && [ -z "$DOMAIN" ]; then fail "--redirect-from necesita un dominio principal (--domain)."; fi
for d in $REDIRECT_FROM; do
  [[ "$d" =~ ^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$ ]] || fail "Dominio no válido en --redirect-from: $d"
  [ "$d" = "$DOMAIN" ] && fail "--redirect-from no puede ser el dominio principal ($DOMAIN)."
done
PUBLIC_IP="$(hostname -I | awk '{print $1}')"

# Antes de tocar nada: si el dominio principal todavía no apunta a este servidor, parar aquí.
# (Si no, la configuración cambiaría a un dominio que aún no responde y el sitio quedaría sin servicio.)
points_here() { getent ahostsv4 "$1" 2>/dev/null | awk '{print $1}' | grep -qx "$PUBLIC_IP"; }
if [ -n "$DOMAIN" ] && ! points_here "$DOMAIN"; then
  NOW="$(getent ahostsv4 "$DOMAIN" 2>/dev/null | awk '{print $1}' | sort -u | tr '\n' ' ')"
  fail "$DOMAIN todavía no apunta a $PUBLIC_IP (ahora: ${NOW:-sin respuesta}). Cambia el DNS, espera unos minutos y vuelve a ejecutar. No se cambió nada."
fi
printf 'DOMAIN=%q\nEMAIL=%q\nREDIRECT_FROM=%q\n' "$DOMAIN" "$EMAIL" "$REDIRECT_FROM" > "$CONF"
chmod 600 "$CONF"

# ---------------------------------------------------------------------------
step "Código desde GitHub"
install -d -m 700 -o "$APP_USER" -g "$APP_USER" "$HOME_DIR/.ssh"
if [ ! -f "$HOME_DIR/.ssh/id_ed25519" ]; then
  as_app ssh-keygen -q -t ed25519 -N "" -C "loftproof-deploy@$(hostname)" -f "$HOME_DIR/.ssh/id_ed25519"
fi
GIT_SSH="ssh -i $HOME_DIR/.ssh/id_ed25519 -o IdentitiesOnly=yes -o UserKnownHostsFile=$HOME_DIR/.ssh/known_hosts -o StrictHostKeyChecking=yes"

trust_github() {
  if [ -f "$HOME_DIR/.ssh/known_hosts" ] && grep -q '^github.com ' "$HOME_DIR/.ssh/known_hosts"; then return 0; fi
  local tmp fp
  tmp="$(mktemp)"
  ssh-keyscan -t ed25519 github.com > "$tmp" 2>/dev/null
  fp="$(ssh-keygen -lf "$tmp" | awk '{print $2}')"
  if [ "$fp" != "$GITHUB_ED25519_FP" ]; then rm -f "$tmp"; fail "La huella SSH de github.com no coincide ($fp). No continúo."; fi
  cat "$tmp" >> "$HOME_DIR/.ssh/known_hosts"
  rm -f "$tmp"
  chown "$APP_USER:$APP_USER" "$HOME_DIR/.ssh/known_hosts"
  chmod 600 "$HOME_DIR/.ssh/known_hosts"
}

if as_app env GIT_TERMINAL_PROMPT=0 git ls-remote --heads "$REPO_HTTPS" "$BRANCH" >/dev/null 2>&1; then
  REMOTE="$REPO_HTTPS"
else
  trust_github
  if as_app env GIT_SSH_COMMAND="$GIT_SSH" git ls-remote --heads "$REPO_SSH" "$BRANCH" >/dev/null 2>&1; then
    REMOTE="$REPO_SSH"
  else
    echo
    echo "El repositorio es privado y este servidor todavía no tiene permiso para leerlo."
    echo "El dueño del repositorio debe añadir esta clave en GitHub:"
    echo "  Settings → Deploy keys → Add deploy key (solo lectura, sin marcar «Allow write access»)"
    echo
    cat "$HOME_DIR/.ssh/id_ed25519.pub"
    echo
    fail "Añade la clave y vuelve a ejecutar este script."
  fi
fi

if [ -d "$APP_DIR/.git" ]; then
  as_app git -C "$APP_DIR" remote set-url origin "$REMOTE"
  as_app env GIT_SSH_COMMAND="$GIT_SSH" git -C "$APP_DIR" fetch --depth 1 origin "$BRANCH"
  as_app git -C "$APP_DIR" reset --hard FETCH_HEAD
else
  if [ -d "$APP_DIR" ] && [ -n "$(ls -A "$APP_DIR")" ]; then fail "$APP_DIR tiene archivos y no es un repositorio git. Revísalo a mano."; fi
  rmdir "$APP_DIR" 2>/dev/null || true
  as_app env GIT_SSH_COMMAND="$GIT_SSH" git clone --depth 1 --branch "$BRANCH" "$REMOTE" "$APP_DIR"
fi
REV="$(as_app git -C "$APP_DIR" rev-parse --short HEAD)"
echo "Versión del código: $REV"

# Si el código nuevo trae un deploy.sh distinto, se sigue con ese: así un solo despliegue instala
# también los servicios y temporizadores nuevos.
if [ "${LOFTPROOF_DEPLOY_FRESH:-}" != "1" ] && ! cmp -s "$APP_DIR/deploy/deploy.sh" "$0"; then
  echo "El script de despliegue cambió: continúo con la versión nueva."
  FRESH="$(mktemp /tmp/loftproof-deploy.XXXXXX)"
  cp "$APP_DIR/deploy/deploy.sh" "$FRESH"
  LOFTPROOF_DEPLOY_COPY=1 LOFTPROOF_DEPLOY_FRESH=1 exec bash "$FRESH" ${ORIG_ARGS[@]+"${ORIG_ARGS[@]}"}
fi

# ---------------------------------------------------------------------------
step "Entorno de Python"
[ -x "$VENV/bin/python" ] || as_app python3 -m venv "$VENV"
as_app "$VENV/bin/pip" install --quiet --upgrade pip
# Versiones exactas y comprobadas con su huella (requirements.lock): cada despliegue instala lo mismo que se probó.
as_app "$VENV/bin/pip" install --quiet --require-hashes -r "$BACKEND/requirements.lock"

# ---------------------------------------------------------------------------
step "Configuración"
set_env() {
  if grep -q "^$1=" "$ENV_FILE"; then sed -i "s|^$1=.*|$1=$2|" "$ENV_FILE"; else echo "$1=$2" >> "$ENV_FILE"; fi
}
set_default() { grep -q "^$1=" "$ENV_FILE" || echo "$1=$2" >> "$ENV_FILE"; }

WWW=""
if [ -n "$DOMAIN" ] && getent hosts "www.$DOMAIN" >/dev/null 2>&1; then WWW="www.$DOMAIN"; fi
HOSTS="$PUBLIC_IP,127.0.0.1,localhost"
ORIGINS="https://$PUBLIC_IP"
if [ -n "$DOMAIN" ]; then HOSTS="$DOMAIN,$HOSTS"; ORIGINS="https://$DOMAIN,$ORIGINS"; fi
if [ -n "$WWW" ]; then HOSTS="$WWW,$HOSTS"; ORIGINS="https://$WWW,$ORIGINS"; fi
# Los dominios que redirigen los atiende Nginx, pero se aceptan también aquí para que no den error 400
# en los segundos entre el reinicio de la aplicación y la recarga de Nginx.
for d in $REDIRECT_FROM; do HOSTS="$HOSTS,$d,www.$d"; done
set_env DJANGO_DEBUG 0
set_env DJANGO_HTTPS 1
set_env DJANGO_ALLOWED_HOSTS "$HOSTS"
set_env DJANGO_CSRF_TRUSTED_ORIGINS "$ORIGINS"
set_env DJANGO_STATIC_ROOT "$STATIC_DIR"
set_env DJANGO_MEDIA_ROOT "$HOME_DIR/media"
set_env LEGAL_DOCS_DIR "$APP_DIR/docs/legal"
if [ -n "$DOMAIN" ]; then set_env SITE_URL "https://$DOMAIN"; else set_env SITE_URL "https://$PUBLIC_IP"; fi
set_default DJANGO_ADMIN_URL "panel-$(openssl rand -hex 8)/"
set_default SIGNUP_INVITE_CODE "lp-$(openssl rand -hex 4)"
# El contacto pasó de loftproof.cloud a loftproof.com. Se cambia solo, salvo que el correo saliente siga
# entrando con el buzón antiguo: el remitente sale de CONTACT_EMAIL y un servidor SMTP puede rechazar
# los envíos si no coincide con el buzón que inicia sesión. En ese caso se avisa al final y no se toca.
OLD_CONTACT="contact@loftproof.cloud"
CONTACT_PENDING=""
if grep -qxF "CONTACT_EMAIL=$OLD_CONTACT" "$ENV_FILE"; then
  if grep -qxF "EMAIL_HOST_USER=$OLD_CONTACT" "$ENV_FILE"; then CONTACT_PENDING=1
  else set_env CONTACT_EMAIL "contact@loftproof.com"; fi
fi
set_default CONTACT_EMAIL "contact@loftproof.com"
set_default AI_MODEL_FAST "claude-haiku-5-5"
set_default AI_MODEL_STRONG "claude-sonnet-5-5"
chown root:"$APP_USER" "$ENV_FILE"
chmod 640 "$ENV_FILE"
install -d -m 755 /var/www/loftproof
install -d -m 755 -o "$APP_USER" -g "$APP_USER" "$STATIC_DIR"
chown -R "$APP_USER:$APP_USER" "$STATIC_DIR"
chmod -R u+rwX,go+rX "$STATIC_DIR"
install -d -m 750 -o "$APP_USER" -g "$APP_USER" "$HOME_DIR/media"

manage() {
  # shellcheck disable=SC2016
  as_app bash -c 'set -a; . "$1"; set +a; cd "$2" || exit 1; shift 2; exec "$@"' _ \
    "$ENV_FILE" "$BACKEND" "$VENV/bin/python" manage.py "$@"
}

# Orden «loftproof» para el administrador: «loftproof rastrear_fuente --fuente 1» ejecuta
# «python manage.py rastrear_fuente --fuente 1» con el usuario y la configuración de la aplicación.
cat > /usr/local/bin/loftproof <<EOF
#!/bin/bash
# Ejecuta una orden de LoftProof (python manage.py …). La instala deploy.sh.
if [ "\$(id -u)" -ne 0 ]; then echo "Ejecútalo como root." >&2; exit 1; fi
[ \$# -eq 0 ] && set -- help
exec sudo -u $APP_USER -H bash -c 'set -a; . "\$1"; set +a; cd "\$2" || exit 1; shift 2; exec "\$@"' _ \\
  "$ENV_FILE" "$BACKEND" "$VENV/bin/python" manage.py "\$@"
EOF
chmod 755 /usr/local/bin/loftproof

# ---------------------------------------------------------------------------
step "Aviso de fuera de servicio mientras se actualiza"
install -d -m 755 /var/www/loftproof/errors
install -m 644 "$APP_DIR/deploy/fuera-de-servicio.html" /var/www/loftproof/errors/fuera-de-servicio.html
touch /var/www/loftproof/mantenimiento.on
# Se quita siempre al terminar, también si algo falla (si la web no arranca, Nginx muestra el aviso igual).
trap 'rm -f /var/www/loftproof/mantenimiento.on' EXIT

# ---------------------------------------------------------------------------
step "Base de datos, archivos estáticos y políticas"
manage check --deploy --fail-level ERROR
manage migrate --noinput
manage collectstatic --noinput --verbosity 0
manage cargar_politicas
manage cargar_directorio   # fichas auditadas de one loft y clubes (no envía correos; se puede repetir)
manage recalcular_parejas --primera-vez
manage revisar_carreras   # entrenamientos, duplicadas y perdidas deducidas (se puede repetir)

# ---------------------------------------------------------------------------
step "Servicio de la aplicación (Gunicorn)"
cat > /etc/systemd/system/loftproof.service <<EOF
[Unit]
Description=LoftProof (Django + Gunicorn)
After=network.target postgresql.service redis-server.service
Requires=postgresql.service

[Service]
Type=simple
User=$APP_USER
Group=www-data
EnvironmentFile=$ENV_FILE
WorkingDirectory=$BACKEND
RuntimeDirectory=loftproof
RuntimeDirectoryMode=0750
ExecStart=$VENV/bin/gunicorn config.wsgi:application --bind unix:/run/loftproof/gunicorn.sock --umask 007 --workers 3 --timeout 60 --max-requests 1000 --max-requests-jitter 100 --access-logfile - --error-logfile -
ExecReload=/bin/kill -s HUP \$MAINPID
Restart=on-failure
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=true

[Install]
WantedBy=multi-user.target
EOF
# Cola de correos: un temporizador la vacía cada minuto.
cat > /etc/systemd/system/loftproof-mail.service <<EOF
[Unit]
Description=LoftProof: enviar correos en cola
After=network.target postgresql.service

[Service]
Type=oneshot
User=$APP_USER
EnvironmentFile=$ENV_FILE
WorkingDirectory=$BACKEND
ExecStart=$VENV/bin/python manage.py enviar_correos
EOF
cat > /etc/systemd/system/loftproof-mail.timer <<EOF
[Unit]
Description=LoftProof: enviar correos cada minuto

[Timer]
OnBootSec=2min
OnUnitActiveSec=60s
AccuracySec=10s

[Install]
WantedBy=timers.target
EOF
# Importación de resultados: un temporizador procesa la cola cada 5 minutos.
cat > /etc/systemd/system/loftproof-import.service <<EOF
[Unit]
Description=LoftProof: importar resultados en cola
After=network.target postgresql.service

[Service]
Type=oneshot
User=$APP_USER
EnvironmentFile=$ENV_FILE
WorkingDirectory=$BACKEND
ExecStart=$VENV/bin/python manage.py procesar_importaciones
TimeoutStartSec=30min
EOF
cat > /etc/systemd/system/loftproof-import.timer <<EOF
[Unit]
Description=LoftProof: importar resultados cada 5 minutos

[Timer]
OnBootSec=5min
OnUnitActiveSec=5min
AccuracySec=30s

[Install]
WantedBy=timers.target
EOF
# Lector de fotos con IA en segundo plano: siempre en marcha.
cat > /etc/systemd/system/loftproof-reader.service <<EOF
[Unit]
Description=LoftProof: leer con IA las fotos en cola
After=network.target postgresql.service

[Service]
Type=simple
User=$APP_USER
EnvironmentFile=$ENV_FILE
WorkingDirectory=$BACKEND
ExecStart=$VENV/bin/python manage.py procesar_lecturas
Restart=always
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=true

[Install]
WantedBy=multi-user.target
EOF
# Puntuaciones: cada hora se recalculan por lotes las que tocan (parámetros nuevos, paso del tiempo).
cat > /etc/systemd/system/loftproof-scores.service <<EOF
[Unit]
Description=LoftProof: recalcular puntuaciones pendientes
After=network.target postgresql.service

[Service]
Type=oneshot
User=$APP_USER
EnvironmentFile=$ENV_FILE
WorkingDirectory=$BACKEND
ExecStart=$VENV/bin/python manage.py recalcular_puntuaciones --pendientes --max 20000
TimeoutStartSec=55min
Nice=10
EOF
cat > /etc/systemd/system/loftproof-scores.timer <<EOF
[Unit]
Description=LoftProof: recalcular puntuaciones cada hora

[Timer]
OnBootSec=10min
OnUnitActiveSec=1h
AccuracySec=1min

[Install]
WantedBy=timers.target
EOF
# Ranking de parejas: cada 10 minutos se recalculan las pendientes.
cat > /etc/systemd/system/loftproof-pairs.service <<EOF
[Unit]
Description=LoftProof: recalcular el ranking de parejas
After=network.target postgresql.service

[Service]
Type=oneshot
User=$APP_USER
EnvironmentFile=$ENV_FILE
WorkingDirectory=$BACKEND
ExecStart=$VENV/bin/python manage.py recalcular_parejas --max 5000
TimeoutStartSec=9min
Nice=10
EOF
cat > /etc/systemd/system/loftproof-pairs.timer <<EOF
[Unit]
Description=LoftProof: ranking de parejas cada 10 minutos

[Timer]
OnBootSec=4min
OnUnitActiveSec=10min
AccuracySec=30s

[Install]
WantedBy=timers.target
EOF
# Descubrir carreras nuevas: cada día se miran las temporadas recientes de las fuentes activas y se encolan
# las carreras nuevas (solo fuentes activas, con permiso y con rastreo configurado; respeta robots.txt).
cat > /etc/systemd/system/loftproof-crawl.service <<EOF
[Unit]
Description=LoftProof: buscar carreras nuevas en las fuentes activas
After=network.target postgresql.service

[Service]
Type=oneshot
User=$APP_USER
EnvironmentFile=$ENV_FILE
WorkingDirectory=$BACKEND
# Antes de nada, borrar las búsquedas guardadas de las cuentas que ya pasaron el plazo (SEARCH_LOG_DAYS).
# El guion inicial hace que, si esto falla, el rastreo siga igualmente.
ExecStart=-$VENV/bin/python manage.py limpiar_busquedas
ExecStart=$VENV/bin/python manage.py rastrear_activas --encolar
# Volver a leer las carreras de los últimos 5 días (las webs corrigen resultados); después quedan cerradas.
ExecStart=$VENV/bin/python manage.py actualizar_recientes
TimeoutStartSec=30min
Nice=10
EOF
cat > /etc/systemd/system/loftproof-crawl.timer <<EOF
[Unit]
Description=LoftProof: buscar carreras nuevas cada día

[Timer]
OnCalendar=*-*-* 06:15:00
RandomizedDelaySec=30min
Persistent=true

[Install]
WantedBy=timers.target
EOF
# Directorio, cada día: une a cada ficha las carreras de su organizador, envía los correos a organizadores y el
# recordatorio del cierre de declaraciones a los palomeros. Los correos apagados en el panel (Marketing y avisos)
# no envían nada. El guion inicial hace que, si un paso falla, los demás sigan.
cat > /etc/systemd/system/loftproof-directory.service <<EOF
[Unit]
Description=LoftProof: correos a organizadores del directorio
After=network.target postgresql.service

[Service]
Type=oneshot
User=$APP_USER
EnvironmentFile=$ENV_FILE
WorkingDirectory=$BACKEND
ExecStart=-$VENV/bin/python manage.py unir_carreras
ExecStart=-$VENV/bin/python manage.py correos_directorio
ExecStart=$VENV/bin/python manage.py recordatorios_cierre
TimeoutStartSec=20min
Nice=10
EOF
cat > /etc/systemd/system/loftproof-directory.timer <<EOF
[Unit]
Description=LoftProof: correos a organizadores del directorio, cada día

[Timer]
OnCalendar=*-*-* 10:40:00
RandomizedDelaySec=20min
Persistent=true

[Install]
WantedBy=timers.target
EOF
# Copia de seguridad: cada noche, base de datos + fotos (deploy/backup.sh).
cat > /etc/systemd/system/loftproof-backup.service <<EOF
[Unit]
Description=LoftProof: copia de seguridad de la base de datos y las fotos
After=postgresql.service

[Service]
Type=oneshot
ExecStart=/bin/bash $APP_DIR/deploy/backup.sh
Nice=10
IOSchedulingClass=idle
EOF
cat > /etc/systemd/system/loftproof-backup.timer <<EOF
[Unit]
Description=LoftProof: copia de seguridad cada noche

[Timer]
OnCalendar=*-*-* 03:30:00
RandomizedDelaySec=15min
Persistent=true

[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable loftproof >/dev/null
systemctl enable --now loftproof-mail.timer >/dev/null
systemctl enable --now loftproof-import.timer >/dev/null
systemctl enable --now loftproof-backup.timer >/dev/null
systemctl enable --now loftproof-scores.timer >/dev/null
systemctl enable --now loftproof-pairs.timer >/dev/null
systemctl enable --now loftproof-crawl.timer >/dev/null
systemctl enable --now loftproof-directory.timer >/dev/null
# La primera copia se hace ahora mismo si todavía no hay ninguna.
if [ ! -f /var/lib/loftproof/backup-status.json ]; then
  bash "$APP_DIR/deploy/backup.sh" || echo "Aviso: la primera copia de seguridad falló; revisa journalctl -u loftproof-backup."
fi
systemctl restart loftproof
systemctl enable loftproof-reader >/dev/null
systemctl restart loftproof-reader

# ---------------------------------------------------------------------------
step "Certificado HTTPS y Nginx"
install -d -m 755 "$ACME_DIR"
install -d -m 750 "$SSL_DIR"

self_signed() {
  local name="$1" san="$2"
  if [ -f "$SSL_DIR/selfsigned.crt" ] && openssl x509 -in "$SSL_DIR/selfsigned.crt" -noout -subject | grep -q "CN *= *$name\$"; then
    return 0
  fi
  openssl req -x509 -nodes -newkey rsa:2048 -days 825 -subj "/CN=$name" -addext "subjectAltName=$san" \
    -keyout "$SSL_DIR/selfsigned.key" -out "$SSL_DIR/selfsigned.crt" 2>/dev/null
  chmod 600 "$SSL_DIR/selfsigned.key"
}

write_nginx() {
  local cert="$1" key="$2" www_block=""
  if [ -n "$WWW" ]; then
    www_block="
server {
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name $WWW;
    server_tokens off;
    ssl_certificate $cert;
    ssl_certificate_key $key;
    return 301 https://$DOMAIN\$request_uri;
}
"
  fi
  local redirect_block="${REDIRECT_BLOCKS:-}"
  cat > /etc/nginx/sites-available/loftproof <<EOF
upstream loftproof_app {
    server unix:/run/loftproof/gunicorn.sock fail_timeout=0;
}

server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name _;
    server_tokens off;

    location /.well-known/acme-challenge/ { root $ACME_DIR; }
    location / { return 301 https://\$host\$request_uri; }
}

server {
    listen 443 ssl http2 default_server;
    listen [::]:443 ssl http2 default_server;
    server_name _;
    server_tokens off;

    ssl_certificate $cert;
    ssl_certificate_key $key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:loftproof:10m;

    client_max_body_size 15m;

    add_header X-Content-Type-Options nosniff always;
    add_header X-Frame-Options DENY always;
    add_header Referrer-Policy strict-origin-when-cross-origin always;

    location /static/ {
        alias $STATIC_DIR/;
        expires 30d;
        access_log off;
    }

    # «Temporalmente fuera de servicio»: si la aplicación no responde o durante un mantenimiento.
    error_page 502 503 504 /fuera-de-servicio.html;
    location = /fuera-de-servicio.html {
        root /var/www/loftproof/errors;
        internal;
        add_header Cache-Control "no-store" always;
        add_header Retry-After 120 always;
    }

    # La comprobación de salud nunca pasa por el aviso de mantenimiento.
    location = /healthz {
        proxy_pass http://loftproof_app;
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    location / {
        if (-f /var/www/loftproof/mantenimiento.on) { return 503; }
        proxy_pass http://loftproof_app;
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_redirect off;
        proxy_read_timeout 60s;
    }
}
$www_block
$redirect_block
EOF
  ln -sf /etc/nginx/sites-available/loftproof /etc/nginx/sites-enabled/loftproof
  rm -f /etc/nginx/sites-enabled/default
  nginx -t
  systemctl reload nginx
}

if [ -n "$DOMAIN" ]; then
  RESOLVED="$(getent ahostsv4 "$DOMAIN" 2>/dev/null | awk '{print $1}' | sort -u | tr '\n' ' ')"
  case " $RESOLVED " in
    *" $PUBLIC_IP "*) echo "$DOMAIN apunta a este servidor ($PUBLIC_IP)." ;;
    *) fail "$DOMAIN todavía no apunta a $PUBLIC_IP (ahora: ${RESOLVED:-sin respuesta}). Si el dominio es nuevo, espera unos minutos y vuelve a ejecutar." ;;
  esac
  if [ ! -f "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" ]; then
    self_signed "$DOMAIN" "DNS:$DOMAIN"
    write_nginx "$SSL_DIR/selfsigned.crt" "$SSL_DIR/selfsigned.key"
  fi
  CERT_NAMES=(-d "$DOMAIN")
  [ -n "$WWW" ] && CERT_NAMES+=(-d "$WWW")
  certbot certonly --webroot -w "$ACME_DIR" --cert-name "$DOMAIN" "${CERT_NAMES[@]}" -m "$EMAIL" --agree-tos -n \
    --keep-until-expiring --expand --deploy-hook "systemctl reload nginx" \
    || fail "Let's Encrypt no pudo emitir el certificado. Comprueba que $DOMAIN${WWW:+ y $WWW} apuntan a $PUBLIC_IP."
  # Dominios antiguos: cada uno con su certificado (se reutiliza el que ya tenga) y un 301 a $DOMAIN
  # que conserva la ruta (/verificar/…, /en/…), en HTTP y en HTTPS.
  REDIRECT_BLOCKS=""
  for d in $REDIRECT_FROM; do
    names=()
    points_here "$d" && names+=("$d")
    points_here "www.$d" && names+=("www.$d")
    if [ ${#names[@]} -eq 0 ]; then
      echo "Aviso: $d no apunta a $PUBLIC_IP; no se configura su redirección."
      continue
    fi
    cert_args=()
    for n in "${names[@]}"; do cert_args+=(-d "$n"); done
    certbot certonly --webroot -w "$ACME_DIR" --cert-name "$d" "${cert_args[@]}" -m "$EMAIL" --agree-tos -n \
      --keep-until-expiring --expand --deploy-hook "systemctl reload nginx" \
      || echo "Aviso: Let's Encrypt no pudo renovar o ampliar el certificado de $d; se usa el que haya."
    if [ ! -f "/etc/letsencrypt/live/$d/fullchain.pem" ]; then
      echo "Aviso: no hay certificado para $d; no se configura su redirección."
      continue
    fi
    REDIRECT_BLOCKS+="
# $d redirige a $DOMAIN (deploy.sh --redirect-from)
server {
    listen 80;
    listen [::]:80;
    server_name ${names[*]};
    server_tokens off;
    location /.well-known/acme-challenge/ { root $ACME_DIR; }
    location / { return 301 https://$DOMAIN\$request_uri; }
}

server {
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name ${names[*]};
    server_tokens off;
    ssl_certificate /etc/letsencrypt/live/$d/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$d/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    return 301 https://$DOMAIN\$request_uri;
}
"
    echo "$d → https://$DOMAIN (301): ${names[*]}"
  done
  write_nginx "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" "/etc/letsencrypt/live/$DOMAIN/privkey.pem"
  BASE_URL="https://$DOMAIN"
else
  self_signed "$PUBLIC_IP" "IP:$PUBLIC_IP"
  write_nginx "$SSL_DIR/selfsigned.crt" "$SSL_DIR/selfsigned.key"
  BASE_URL="https://$PUBLIC_IP"
fi

# ---------------------------------------------------------------------------
step "Comprobación"
OK=0
for _ in $(seq 1 15); do
  if curl -sk https://127.0.0.1/healthz | grep -q '"ok": true'; then OK=1; break; fi
  sleep 2
done
if [ "$OK" -ne 1 ]; then
  journalctl -u loftproof -n 40 --no-pager || true
  fail "La aplicación no responde. Arriba están las últimas líneas de su registro."
fi
echo "La aplicación responde y la base de datos contesta."

# ---------------------------------------------------------------------------
step "Cuenta de administrador"
if manage shell -c "import sys; from accounts.models import User; sys.exit(0 if User.objects.filter(is_superuser=True).exists() else 1)"; then
  echo "Ya existe una cuenta de administrador."
elif [ -t 0 ]; then
  echo "Crea tu cuenta de administrador (la contraseña no se ve al escribirla):"
  manage createsuperuser
else
  echo "Todavía no hay administrador. Créalo con:"
  echo "  bash $APP_DIR/deploy/deploy.sh   (desde la consola, de forma interactiva)"
fi

ADMIN_PATH="$(grep '^DJANGO_ADMIN_URL=' "$ENV_FILE" | cut -d= -f2-)"
INVITE="$(grep '^SIGNUP_INVITE_CODE=' "$ENV_FILE" | cut -d= -f2-)"
SIGNUP_STATE="abierto al público (código de invitación opcional)"
grep -q '^SIGNUP_OPEN=0' "$ENV_FILE" && SIGNUP_STATE="solo con invitación (código general: $INVITE)"
step "Listo"
echo "Versión desplegada:  $REV"
echo "Sitio:               $BASE_URL/"
echo "Panel de admin:      $BASE_URL/$ADMIN_PATH"
echo "Registro:            $SIGNUP_STATE"
echo "Órdenes:             loftproof ORDEN (por ejemplo: loftproof rastrear_fuente --fuente 1)"
rm -f /var/www/loftproof/mantenimiento.on
echo "Aviso de mantenimiento: bash $APP_DIR/deploy/mantenimiento.sh on|off"
echo "Copias de seguridad: cada noche en /var/backups/loftproof (restaurar: bash $APP_DIR/deploy/restore.sh)"
if ! grep -q '^BACKUP_REMOTE=.\+' /etc/loftproof/backup.conf 2>/dev/null; then
  echo "                     Solo están en este servidor: activa las copias automáticas del VPS en Hostinger"
  echo "                     o configura BACKUP_REMOTE en /etc/loftproof/backup.conf (ver deploy/backup.sh)."
fi
if grep -q '^EMAIL_HOST=.\+' "$ENV_FILE"; then echo "Correo saliente:     configurado"; else
  echo "Correo saliente:     SIN CONFIGURAR (no salen emails; ver docs/SEGURIDAD.md, apartado Correo)"; fi
if [ -n "$CONTACT_PENDING" ]; then
  echo "Correo de contacto:  sigue siendo $OLD_CONTACT porque el correo saliente usa ese buzón."
  echo "                     Pon EMAIL_HOST_USER=contact@loftproof.com y su contraseña en $ENV_FILE"
  echo "                     y vuelve a ejecutar este script."
fi
if [ -z "$DOMAIN" ]; then
  echo
  echo "Aviso: el certificado es autofirmado porque todavía no hay dominio."
  echo "El navegador mostrará una advertencia: la conexión va cifrada igualmente."
  echo "Cuando tengas dominio: bash $APP_DIR/deploy/deploy.sh --domain TU_DOMINIO --email TU_EMAIL"
fi
echo "Registro completo en $LOG"
