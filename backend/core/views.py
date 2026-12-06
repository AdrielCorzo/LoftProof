from django.db import connection
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache


def home(request):
    return render(request, "core/home.html")


@never_cache
def healthz(request):
    """Comprobación de salud para el despliegue: responde 200 si la base de datos contesta."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:  # noqa: BLE001 — cualquier fallo de la base es "no sano"
        return JsonResponse({"ok": False, "db": False}, status=503)
    return JsonResponse({"ok": True, "db": True})
