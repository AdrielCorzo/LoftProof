"""El nombre del dueño que se ve en las fichas (owner_label) solo puede ser el nombre del palomar.

Antes, una cuenta sin nombre de palomar guardaba ahí su nombre personal o su email. Esto lo cambia por el nombre del
palomar (o lo deja vacío si la cuenta no tiene)."""
from django.db import migrations
from django.db.models import F, Q


def limpiar(apps, schema_editor):
    Pigeon = apps.get_model("pigeons", "Pigeon")
    personal = Q(owner_label=F("owner__email")) | (Q(owner_label=F("owner__name")) & ~Q(owner_label=F("owner__loft_name")))
    rows = Pigeon.objects.filter(owner__isnull=False).filter(personal).values_list("pk", "owner__loft_name")
    for pk, loft_name in rows.iterator():
        Pigeon.objects.filter(pk=pk).update(owner_label=(loft_name or "").strip())


class Migration(migrations.Migration):
    dependencies = [("pigeons", "0012_sin_puntuacion_con_menos_de_2")]
    operations = [migrations.RunPython(limpiar, migrations.RunPython.noop)]
