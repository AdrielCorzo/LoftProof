#!/bin/bash
# Auditoría de seguridad del servidor de LoftProof. SOLO LEE: no cambia nada.
#   bash /srv/loftproof/app/deploy/auditoria.sh
# Cada línea sale con OK, AVISO o FALLO. Al final, el resumen.
set -u

DOMAIN="${1:-loftproof.cloud}"
ENV_FILE="/etc/loftproof/loftproof.env"
VENV="/srv/loftproof/venv"
PASS=0; WARN=0; FAIL=0

ok()   { echo "  OK     $*"; PASS=$((PASS + 1)); }
warn() { echo "  AVISO  $*"; WARN=$((WARN + 1)); }
bad()  { echo "  FALLO  $*"; FAIL=$((FAIL + 1)); }
step() { echo; echo "== $*"; }

if [ "$(id -u)" -ne 0 ]; then echo "Ejecútalo como root." >&2; exit 1; fi

# ---------------------------------------------------------------------------
step "Web en vivo (https://$DOMAIN)"
HEADERS="$(curl -sSI -m 15 "https://$DOMAIN/" 2>&1)"
if echo "$HEADERS" | head -1 | grep -qE " 200"; then ok "La portada responde 200"; else bad "La portada no responde 200: $(echo "$HEADERS" | head -1)"; fi
for h in "strict-transport-security" "content-security-policy" "x-content-type-options" "x-frame-options" \
         "referrer-policy" "permissions-policy"; do
  if echo "$HEADERS" | grep -qi "^$h:"; then ok "Cabecera $h"; else
    if [ "$h" = "strict-transport-security" ]; then warn "Falta HSTS: vuelve a ejecutar deploy.sh (lo activa con dominio)"; else bad "Falta la cabecera $h"; fi
  fi
done
if echo "$HEADERS" | grep -qi "^server: nginx/"; then warn "Nginx enseña su versión"; else ok "Nginx no enseña su versión"; fi
CODE=$(curl -s -o /dev/null -w "%{http_code}" -m 10 "http://$DOMAIN/")
[ "$CODE" = "301" ] && ok "HTTP redirige a HTTPS (301)" || bad "HTTP devuelve $CODE en vez de 301"
for path in /.env /.git/config /admin/ /static/../../etc/passwd; do
  CODE=$(curl -s -o /dev/null -w "%{http_code}" -m 10 --path-as-is "https://$DOMAIN$path")
  case "$CODE" in 404|400|403) ok "$path no se puede leer ($CODE)";; *) bad "$path devuelve $CODE";; esac
done
BODY="$(curl -s -m 10 "https://$DOMAIN/esto-no-existe-$$/")"
if echo "$BODY" | grep -qiE "Traceback|DEBUG = True|Request Method"; then bad "La página 404 muestra detalles técnicos (¿DEBUG activo?)"; else ok "La 404 no muestra detalles técnicos"; fi
if curl -s -m 10 "https://$DOMAIN/healthz" | grep -q '"ok": true'; then ok "La base de datos contesta (/healthz)"; else bad "/healthz no está sano"; fi
END=$(echo | openssl s_client -servername "$DOMAIN" -connect "$DOMAIN:443" 2>/dev/null | openssl x509 -noout -enddate 2>/dev/null | cut -d= -f2)
if [ -n "$END" ]; then
  DAYS=$(( ( $(date -d "$END" +%s) - $(date +%s) ) / 86400 ))
  [ "$DAYS" -gt 14 ] && ok "Certificado válido $DAYS días más" || bad "El certificado caduca en $DAYS días"
else bad "No se pudo leer el certificado"; fi
if echo | openssl s_client -connect "$DOMAIN:443" -tls1_1 >/dev/null 2>&1; then bad "Acepta TLS 1.1"; else ok "Solo TLS 1.2/1.3"; fi

# ---------------------------------------------------------------------------
step "Configuración de la aplicación"
if [ -f "$ENV_FILE" ]; then
  PERM=$(stat -c "%a %U:%G" "$ENV_FILE")
  case "$PERM" in 640\ root:*|600\ root:*) ok "Credenciales protegidas ($PERM)";; *) bad "Permisos del .env: $PERM (deben ser 640 root:loftproof)";; esac
  grep -q "^DJANGO_DEBUG=0" "$ENV_FILE" && ok "DEBUG apagado" || bad "DJANGO_DEBUG no es 0"
  grep -q "^DJANGO_HTTPS=1" "$ENV_FILE" && ok "Cookies solo por HTTPS" || bad "DJANGO_HTTPS no es 1"
  KEYLEN=$(grep "^DJANGO_SECRET_KEY=" "$ENV_FILE" | cut -d= -f2- | tr -d '\n' | wc -c)
  [ "$KEYLEN" -ge 50 ] && ok "SECRET_KEY larga ($KEYLEN caracteres)" || bad "SECRET_KEY corta ($KEYLEN)"
  grep -q "^DJANGO_ADMIN_URL=panel-" "$ENV_FILE" && ok "Panel en ruta secreta" || warn "El panel no está en una ruta aleatoria"
else bad "No existe $ENV_FILE"; fi
if [ -x /usr/local/bin/loftproof ]; then
  if /usr/local/bin/loftproof check --deploy --fail-level WARNING >/tmp/lp-check.txt 2>&1; then ok "manage.py check --deploy sin avisos"
  else warn "check --deploy: $(grep -c '^?:' /tmp/lp-check.txt) avisos (ver /tmp/lp-check.txt)"; fi
  if /usr/local/bin/loftproof migrate --check >/dev/null 2>&1; then ok "Migraciones al día"; else bad "Hay migraciones sin aplicar"; fi
fi
PILLOW=$("$VENV/bin/python" -c "import PIL; print(PIL.__version__)" 2>/dev/null)
case "$PILLOW" in 1[3-9].*|[2-9][0-9].*) ok "Pillow $PILLOW";; *) bad "Pillow $PILLOW tiene fallos de seguridad conocidos: despliega la última versión";; esac

# ---------------------------------------------------------------------------
step "Servicios y red"
for s in loftproof loftproof-reader nginx postgresql redis-server fail2ban; do
  systemctl is-active --quiet "$s" && ok "$s activo" || bad "$s no está activo"
done
for t in loftproof-backup loftproof-mail loftproof-import loftproof-scores loftproof-pairs loftproof-crawl; do
  systemctl is-active --quiet "$t.timer" && ok "Temporizador $t" || warn "Temporizador $t parado"
done
FAILED=$(systemctl --failed --no-legend --plain | grep -c loftproof)
[ "$FAILED" -eq 0 ] && ok "Ningún servicio de LoftProof en fallo" || bad "$FAILED servicios de LoftProof en fallo (systemctl --failed)"
PUBLIC=$(ss -Hltn | awk '{print $4}' | grep -vE '^(127\.|\[::1\]|::1)' | sed 's/.*://' | sort -un | tr '\n' ' ')
echo "         Puertos abiertos hacia fuera: $PUBLIC"
for port in 5432 6379; do
  if ss -Hltn | awk '{print $4}' | grep -vE '^(127\.|\[::1\])' | grep -q ":$port$"; then bad "El puerto $port escucha hacia fuera"; else ok "El puerto $port solo escucha en local"; fi
done
ufw status | grep -q "Status: active" && ok "Firewall (UFW) activo" || bad "UFW no está activo"
if [ -f /etc/ssh/sshd_config.d/01-loftproof.conf ]; then ok "SSH solo con clave"; else warn "SSH acepta contraseñas (protegido por Fail2ban)"; fi
if [ -f /etc/apt/apt.conf.d/20auto-upgrades ]; then ok "Actualizaciones de seguridad automáticas"; else warn "Sin actualizaciones automáticas"; fi
[ -f /var/run/reboot-required ] && warn "El sistema pide reiniciar para aplicar actualizaciones" || ok "No hay reinicio pendiente"
MEDIA_PERM=$(stat -c "%a" /srv/loftproof/media 2>/dev/null)
[ "$MEDIA_PERM" = "750" ] && ok "Fotos privadas: carpeta 750" || warn "Permisos de /srv/loftproof/media: ${MEDIA_PERM:-no existe}"

# ---------------------------------------------------------------------------
step "Copias de seguridad"
STATUS=/var/lib/loftproof/backup-status.json
if [ -f "$STATUS" ]; then
  AGE=$(( ( $(date +%s) - $(stat -c %Y "$STATUS") ) / 3600 ))
  if grep -q '"status": *"ok"' "$STATUS" && [ "$AGE" -le 36 ]; then ok "Última copia correcta hace $AGE h"; else bad "La última copia falló o tiene $AGE h"; fi
  grep -q '"remote": *true' "$STATUS" && ok "Copia también fuera del servidor" || warn "Las copias solo están en este servidor (configura BACKUP_REMOTE o las copias del VPS)"
else bad "No hay ninguna copia de seguridad todavía"; fi

# ---------------------------------------------------------------------------
echo
echo "Resumen: $PASS OK · $WARN avisos · $FAIL fallos"
[ "$FAIL" -eq 0 ]
