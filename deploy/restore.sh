#!/usr/bin/env bash
# LoftProof — restaurar una copia de seguridad. Ejecutar como root, desde la consola.
#
#   bash /srv/loftproof/app/deploy/restore.sh                     # lista las copias disponibles
#   bash /srv/loftproof/app/deploy/restore.sh 20261206-033000       # restaura esa copia
#
# Antes de restaurar hace una copia de lo que hay ahora (por si te equivocas de fecha).
# Para la web durante la restauración (1–2 minutos) y la vuelve a arrancar al final.
# No cambia las credenciales del servidor: si las perdiste, están en env-FECHA dentro de la copia.

set -euo pipefail
DEST="/var/backups/loftproof"
DB_NAME="loftproof"
DB_USER="loftproof"
MEDIA_PARENT="/srv/loftproof"

if [ "$(id -u)" -ne 0 ]; then echo "Ejecuta este script como root." >&2; exit 1; fi

if [ $# -eq 0 ]; then
  echo "Copias disponibles (usa la fecha como argumento):"
  ls -1 "$DEST"/db-*.dump "$DEST"/weekly/db-*.dump 2>/dev/null | sed -E 's|.*/db-(.*)\.dump|  \1|' | sort -ru
  exit 0
fi

STAMP="$1"
DB_FILE="$DEST/db-$STAMP.dump"; [ -f "$DB_FILE" ] || DB_FILE="$DEST/weekly/db-$STAMP.dump"
MEDIA_FILE="$(dirname "$DB_FILE")/media-$STAMP.tar.gz"
[ -f "$DB_FILE" ] || { echo "No existe la copia $STAMP." >&2; exit 1; }
pg_restore --list "$DB_FILE" > /dev/null || { echo "La copia $STAMP está dañada." >&2; exit 1; }

echo "Vas a sustituir TODOS los datos actuales de LoftProof por la copia del $STAMP."
read -r -p "Escribe RESTAURAR para continuar: " answer
[ "$answer" = "RESTAURAR" ] || { echo "Cancelado."; exit 1; }

# Se trabaja con una copia temporal: la copia de seguridad previa no puede pisarla.
WORK="$(mktemp -d /var/backups/loftproof/restore.XXXXXX)"
trap 'rm -rf "$WORK" "${LIST:-}"; rm -f /var/www/loftproof/mantenimiento.on' EXIT
cp "$DB_FILE" "$WORK/db.dump"
[ -f "$MEDIA_FILE" ] && cp "$MEDIA_FILE" "$WORK/media.tar.gz"
DB_FILE="$WORK/db.dump"
MEDIA_FILE="$WORK/media.tar.gz"

echo "==> Copia de seguridad de lo que hay ahora"
bash "$(dirname "$(readlink -f "$0")")/backup.sh"

echo "==> Aviso de fuera de servicio activado"
touch /var/www/loftproof/mantenimiento.on

echo "==> Parando la web y los temporizadores"
systemctl stop loftproof loftproof-reader loftproof-mail.timer loftproof-import.timer loftproof-scores.timer loftproof-pairs.timer 2>/dev/null || true

echo "==> Restaurando la base de datos"
sudo -u postgres psql -v ON_ERROR_STOP=1 -q -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$DB_NAME' AND pid <> pg_backend_pid();" > /dev/null
sudo -u postgres dropdb "$DB_NAME"
sudo -u postgres createdb -O "$DB_USER" "$DB_NAME"
sudo -u postgres psql -q -d "$DB_NAME" -c "CREATE EXTENSION IF NOT EXISTS pg_trgm;"
# La extensión pg_trgm ya la creó el administrador de la base de datos: se omite su comentario.
LIST="$(mktemp /tmp/loftproof-restore-list.XXXXXX)"
pg_restore --list "$DB_FILE" | grep -v "COMMENT - EXTENSION" > "$LIST"
chmod 644 "$LIST"
if ! sudo -u postgres pg_restore --no-owner --role="$DB_USER" -L "$LIST" -d "$DB_NAME" < "$DB_FILE"; then
  echo "Aviso: pg_restore informó de avisos (arriba). Comprueba la web al terminar."
fi

if [ -f "$MEDIA_FILE" ]; then
  echo "==> Restaurando las fotos"
  rm -rf "$MEDIA_PARENT/media.old"
  [ -d "$MEDIA_PARENT/media" ] && mv "$MEDIA_PARENT/media" "$MEDIA_PARENT/media.old"
  tar -xzf "$MEDIA_FILE" -C "$MEDIA_PARENT"
  chown -R loftproof:loftproof "$MEDIA_PARENT/media"
  rm -rf "$MEDIA_PARENT/media.old"
fi

echo "==> Arrancando de nuevo"
systemctl start loftproof loftproof-reader loftproof-mail.timer loftproof-import.timer loftproof-scores.timer loftproof-pairs.timer 2>/dev/null || systemctl start loftproof
echo "Listo. Comprueba la web y el registro encadenado (botón «Verificar la cadena» en el panel)."
