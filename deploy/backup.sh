#!/usr/bin/env bash
# LoftProof — copia de seguridad de la base de datos y de las fotos. Ejecutar como root.
#
# La ejecuta sola un temporizador cada noche (loftproof-backup.timer, lo instala deploy.sh).
# A mano:   bash /srv/loftproof/app/deploy/backup.sh
#
# Qué guarda, en /var/backups/loftproof (solo root):
#   db-FECHA.dump         base de datos completa (pg_dump, comprimida)
#   media-FECHA.tar.gz    fotos de pedigríes y de registros
#   env-FECHA             credenciales del servidor (hacen falta para restaurar)
# Conserva las copias de los últimos 14 días y una por semana durante 8 semanas.
#
# Copia fuera del servidor (muy recomendable): en /etc/loftproof/backup.conf
#   BACKUP_REMOTE=usuario@otro-servidor:/ruta/loftproof
# y la clave SSH de root autorizada en ese servidor. Se envía con rsync al terminar.
#
# Restaurar: deploy/restore.sh (ver sus instrucciones).

set -euo pipefail
umask 077

DB_NAME="loftproof"
MEDIA_DIR="/srv/loftproof/media"
ENV_FILE="/etc/loftproof/loftproof.env"
DEST="/var/backups/loftproof"
STATUS_DIR="/var/lib/loftproof"
STATUS_FILE="$STATUS_DIR/backup-status.json"
KEEP_DAILY=14
KEEP_WEEKLY=8
BACKUP_REMOTE=""
# shellcheck disable=SC1091
[ -f /etc/loftproof/backup.conf ] && . /etc/loftproof/backup.conf

if [ "$(id -u)" -ne 0 ]; then echo "Ejecuta este script como root." >&2; exit 1; fi
install -d -m 700 "$DEST" "$DEST/weekly"
install -d -m 750 -o root -g loftproof "$STATUS_DIR" 2>/dev/null || install -d -m 755 "$STATUS_DIR"

STAMP="$(date +%Y%m%d-%H%M%S)"
started="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

write_status() {  # ok|error, mensaje
  local tmp
  tmp="$(mktemp "$STATUS_DIR/.status.XXXXXX")"
  printf '{"status": "%s", "finished_at": "%s", "started_at": "%s", "message": "%s", "db_bytes": %s, "media_bytes": %s, "remote": %s}\n' \
    "$1" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$started" "$2" "${DB_BYTES:-0}" "${MEDIA_BYTES:-0}" \
    "$([ -n "$BACKUP_REMOTE" ] && echo true || echo false)" > "$tmp"
  chmod 644 "$tmp"
  mv "$tmp" "$STATUS_FILE"
}
trap 'write_status error "La copia falló en la línea $LINENO. Ver journalctl -u loftproof-backup."' ERR

# Espacio libre: al menos el doble de la última copia de la base de datos (o 1 GB).
last_db="$(ls -1t "$DEST"/db-*.dump 2>/dev/null | head -1 || true)"
need=$(( $( [ -n "$last_db" ] && stat -c %s "$last_db" || echo 0 ) * 2 ))
[ "$need" -lt 1073741824 ] && need=1073741824
free=$(( $(df --output=avail -B1 "$DEST" | tail -1) ))
if [ "$free" -lt "$need" ]; then
  write_status error "Poco espacio en disco para la copia ($((free / 1048576)) MB libres)."
  echo "Poco espacio en disco." >&2
  exit 1
fi

DB_FILE="$DEST/db-$STAMP.dump"
sudo -u postgres pg_dump --format=custom --compress=6 --no-owner "$DB_NAME" > "$DB_FILE.part"
# Comprueba que la copia se puede leer antes de darla por buena.
pg_restore --list "$DB_FILE.part" > /dev/null
mv "$DB_FILE.part" "$DB_FILE"
DB_BYTES="$(stat -c %s "$DB_FILE")"

MEDIA_FILE="$DEST/media-$STAMP.tar.gz"
if [ -d "$MEDIA_DIR" ]; then
  tar -czf "$MEDIA_FILE.part" -C "$(dirname "$MEDIA_DIR")" "$(basename "$MEDIA_DIR")"
  mv "$MEDIA_FILE.part" "$MEDIA_FILE"
  MEDIA_BYTES="$(stat -c %s "$MEDIA_FILE")"
fi
cp "$ENV_FILE" "$DEST/env-$STAMP"

# Una copia por semana (domingo) se guarda aparte durante más tiempo.
if [ "$(date +%u)" = "7" ]; then
  cp "$DB_FILE" "$DEST/weekly/"
  [ -f "$MEDIA_FILE" ] && cp "$MEDIA_FILE" "$DEST/weekly/"
  cp "$DEST/env-$STAMP" "$DEST/weekly/"
fi
find "$DEST" -maxdepth 1 -type f \( -name 'db-*' -o -name 'media-*' -o -name 'env-*' \) -mtime +"$KEEP_DAILY" -delete
find "$DEST/weekly" -maxdepth 1 -type f -mtime +$(( KEEP_WEEKLY * 7 )) -delete

MSG="Copia correcta: base de datos $((DB_BYTES / 1024)) KB, fotos $((${MEDIA_BYTES:-0} / 1024)) KB."
if [ -n "$BACKUP_REMOTE" ]; then
  if rsync -a --delete -e "ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new" "$DEST/" "$BACKUP_REMOTE/"; then
    MSG="$MSG Enviada fuera del servidor."
  else
    trap - ERR
    write_status error "La copia local está bien, pero no se pudo enviar a $BACKUP_REMOTE."
    exit 1
  fi
fi
trap - ERR
write_status ok "$MSG"
echo "$MSG"
