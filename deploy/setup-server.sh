#!/usr/bin/env bash
# LoftProof — preparación inicial del servidor (Ubuntu 24.04 LTS, Hostinger VPS)
#
# Qué hace (se puede volver a ejecutar sin romper nada):
#   1. Actualiza el sistema y activa las actualizaciones de seguridad automáticas.
#   2. Crea 2 GB de swap si no existe.
#   3. Instala Python 3, PostgreSQL, Redis, Nginx, Certbot, UFW y Fail2ban.
#   4. Crea el usuario de la app "loftproof" (sin sudo) y la carpeta /srv/loftproof.
#   5. Crea la base de datos y guarda las credenciales en /etc/loftproof/loftproof.env
#      (no se muestran en pantalla ni se suben a GitHub).
#   6. Firewall: solo SSH (22), HTTP (80) y HTTPS (443).
#   7. Fail2ban contra intentos de contraseña por SSH.
#   8. Si root ya tiene una clave SSH, desactiva el acceso por contraseña.
#   9. Nginx muestra una página "en construcción" hasta que llegue la app.
#
# Uso (como root, en la consola web de Hostinger o por SSH):
#   curl -fsSLo setup-server.sh https://raw.githubusercontent.com/AdrielCorzo/LoftProof/main/deploy/setup-server.sh
#   bash setup-server.sh

set -euo pipefail

APP_USER=loftproof
APP_HOME=/srv/loftproof
DB_NAME=loftproof
DB_USER=loftproof
ENV_DIR=/etc/loftproof
ENV_FILE=$ENV_DIR/loftproof.env
LOG=/var/log/loftproof-setup.log

if [ "$(id -u)" -ne 0 ]; then echo "Ejecuta este script como root." >&2; exit 1; fi
exec > >(tee -a "$LOG") 2>&1
step() { printf '\n==> %s\n' "$*"; }

. /etc/os-release
if [ "${VERSION_ID:-}" != "24.04" ]; then
  echo "Aviso: este script está probado en Ubuntu 24.04 y este servidor es ${PRETTY_NAME:-desconocido}."
fi

export DEBIAN_FRONTEND=noninteractive
APT_OPTS=(-y -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold)

step "Zona horaria: America/New_York"
timedatectl set-timezone America/New_York || true

step "Actualizando el sistema"
apt-get update -y
apt-get "${APT_OPTS[@]}" upgrade

step "Instalando paquetes"
apt-get "${APT_OPTS[@]}" install \
  python3 python3-venv python3-dev python3-pip build-essential libpq-dev \
  git curl ca-certificates openssl \
  postgresql postgresql-contrib redis-server \
  nginx certbot python3-certbot-nginx \
  ufw fail2ban unattended-upgrades

step "Actualizaciones de seguridad automáticas"
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF

step "Swap"
if ! swapon --show --noheadings | grep -q .; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
  echo 'vm.swappiness=10' > /etc/sysctl.d/60-loftproof-swap.conf
  sysctl -p /etc/sysctl.d/60-loftproof-swap.conf
  echo "Swap de 2 GB creada."
else
  echo "Ya hay swap; no se toca."
fi

step "Usuario de la aplicación: $APP_USER"
if ! id "$APP_USER" >/dev/null 2>&1; then
  useradd --system --create-home --home-dir "$APP_HOME" --shell /bin/bash "$APP_USER"
fi
install -d -m 750 -o "$APP_USER" -g "$APP_USER" "$APP_HOME" "$APP_HOME/app" "$APP_HOME/media" "$APP_HOME/static" "$APP_HOME/logs"

step "Servicios: PostgreSQL y Redis"
systemctl enable --now postgresql redis-server

step "Base de datos y credenciales"
install -d -m 750 -o root -g "$APP_USER" "$ENV_DIR"
if [ ! -f "$ENV_FILE" ]; then
  DB_PASS=$(openssl rand -base64 48 | tr -dc 'A-Za-z0-9' | head -c 40)
  SECRET_KEY=$(openssl rand -base64 64 | tr -dc 'A-Za-z0-9' | head -c 64)
  sudo -u postgres psql -v ON_ERROR_STOP=1 -q <<SQL
\set pw '${DB_PASS}'
SELECT 'CREATE ROLE ${DB_USER} LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '${DB_USER}')\gexec
ALTER ROLE ${DB_USER} WITH LOGIN PASSWORD :'pw';
SELECT 'CREATE DATABASE ${DB_NAME} OWNER ${DB_USER}' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '${DB_NAME}')\gexec
SQL
  PUBLIC_IP=$(hostname -I | awk '{print $1}')
  OLD_UMASK=$(umask)
  umask 077
  cat > "$ENV_FILE" <<EOF
# LoftProof — variables de entorno del servidor. No subir a GitHub.
DJANGO_SECRET_KEY=${SECRET_KEY}
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=${PUBLIC_IP}
DATABASE_URL=postgres://${DB_USER}:${DB_PASS}@127.0.0.1:5432/${DB_NAME}
REDIS_URL=redis://127.0.0.1:6379/0
# Rellenar cuando exista el backend:
ANTHROPIC_API_KEY=
# Pagos con tarjeta (Stripe). Vacías = la compra de créditos queda desactivada.
STRIPE_SECRET_KEY=
STRIPE_WEBHOOK_SECRET=
EOF
  umask "$OLD_UMASK"
  chown root:"$APP_USER" "$ENV_FILE"
  chmod 640 "$ENV_FILE"
  unset DB_PASS SECRET_KEY
  echo "Credenciales guardadas en $ENV_FILE (solo root y $APP_USER pueden leerlas)."
else
  echo "$ENV_FILE ya existe; no se cambian las credenciales."
fi

step "Firewall (UFW): SSH, HTTP y HTTPS"
ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw default deny incoming
ufw default allow outgoing
ufw --force enable

step "Fail2ban para SSH"
cat > /etc/fail2ban/jail.d/loftproof-sshd.local <<'EOF'
[sshd]
enabled  = true
backend  = systemd
maxretry = 5
findtime = 10m
bantime  = 1h
EOF
systemctl enable fail2ban
systemctl restart fail2ban

step "SSH"
SSH_NOTE=""
if [ -s /root/.ssh/authorized_keys ] && grep -qE '^(ssh-|ecdsa-|sk-)' /root/.ssh/authorized_keys; then
  cat > /etc/ssh/sshd_config.d/01-loftproof.conf <<'EOF'
# LoftProof: solo claves SSH, sin contraseñas.
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
EOF
  if sshd -t; then
    systemctl reload ssh || systemctl reload sshd || true
    SSH_NOTE="Acceso por contraseña desactivado: solo entra quien tenga la clave SSH."
  else
    rm -f /etc/ssh/sshd_config.d/01-loftproof.conf
    SSH_NOTE="La configuración de SSH no pasó la prueba; se dejó como estaba."
  fi
else
  SSH_NOTE="Root no tiene clave SSH: el acceso por contraseña sigue activo (protegido por Fail2ban). Añade una clave en hPanel y vuelve a ejecutar este script."
fi
echo "$SSH_NOTE"

step "Nginx: página provisional"
install -d -m 755 /var/www/loftproof
cat > /var/www/loftproof/index.html <<'EOF'
<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>LoftProof</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#1c2834;color:#eef3f7;font:18px/1.5 system-ui,sans-serif;text-align:center;padding:24px}h1{margin:0 0 8px;font-size:40px}p{margin:0;color:#cfd9e2}</style></head>
<body><main><h1>LoftProof</h1><p>Prove your pedigree.</p><p>Muy pronto · Coming soon</p></main></body></html>
EOF
chmod 644 /var/www/loftproof/index.html
cat > /etc/nginx/sites-available/loftproof <<'EOF'
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name _;
    server_tokens off;
    root /var/www/loftproof;
    index index.html;
    client_max_body_size 15m;

    add_header X-Content-Type-Options nosniff always;
    add_header X-Frame-Options DENY always;
    add_header Referrer-Policy strict-origin-when-cross-origin always;

    location / { try_files $uri $uri/ =404; }
}
EOF
ln -sf /etc/nginx/sites-available/loftproof /etc/nginx/sites-enabled/loftproof
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl enable nginx
systemctl reload nginx || systemctl restart nginx

step "Resumen"
echo "Sistema:     ${PRETTY_NAME:-}"
echo "Python:      $(python3 --version 2>&1)"
echo "PostgreSQL:  $(sudo -u postgres psql -tAc 'SHOW server_version' 2>/dev/null)"
echo "Redis:       $(redis-server --version | awk '{print $3}')"
echo "Nginx:       $(nginx -v 2>&1 | cut -d/ -f2)"
echo "Swap:        $(free -h | awk '/^Swap:/{print $2}')"
echo "Firewall:    $(ufw status | head -1)"
echo "Fail2ban:    $(systemctl is-active fail2ban)"
echo "SSH:         $SSH_NOTE"
echo
echo "Listo. Registro completo en $LOG"
echo "Comprueba en el navegador: http://$(hostname -I | awk '{print $1}')"
