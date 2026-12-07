"""Crea la ficha única de parámetros con los valores de siempre (los del prototipo)."""
from django.db import migrations


def forwards(apps, schema_editor):
    apps.get_model("pigeons", "ScoringConfig").objects.get_or_create(pk=1)


class Migration(migrations.Migration):
    dependencies = [("pigeons", "0002_puntuacion_configurable")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
