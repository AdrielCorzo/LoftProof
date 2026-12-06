from django.contrib.postgres.operations import TrigramExtension
from django.db import migrations


class Migration(migrations.Migration):
    """Activa pg_trgm: índices para buscar «contiene» en millones de anillas y nombres."""

    initial = True
    dependencies = []
    operations = [TrigramExtension()]
