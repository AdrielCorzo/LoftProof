#!/usr/bin/env bash
# LoftProof — activar o quitar el aviso «Temporalmente fuera de servicio». Ejecutar como root.
#
#   bash /srv/loftproof/app/deploy/mantenimiento.sh on    # todos ven el aviso (la web no se toca)
#   bash /srv/loftproof/app/deploy/mantenimiento.sh off   # vuelve la web
#   bash /srv/loftproof/app/deploy/mantenimiento.sh       # dice si está activo
#
# El aviso también sale solo si la aplicación se cae (Nginx no recibe respuesta).
# deploy.sh y restore.sh lo activan mientras trabajan y lo quitan al terminar.
set -euo pipefail
FLAG="/var/www/loftproof/mantenimiento.on"
case "${1:-}" in
  on)  install -d -m 755 /var/www/loftproof; touch "$FLAG"; echo "Aviso de fuera de servicio ACTIVADO." ;;
  off) rm -f "$FLAG"; echo "Aviso de fuera de servicio quitado: la web vuelve a estar disponible." ;;
  "")  if [ -f "$FLAG" ]; then echo "Activo (la web muestra el aviso)."; else echo "Inactivo (la web funciona normal)."; fi ;;
  *)   echo "Uso: $0 on|off" >&2; exit 1 ;;
esac
