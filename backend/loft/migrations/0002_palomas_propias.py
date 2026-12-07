"""Las palomas que ya tenían dueño pasan a «todas las palomas que han sido mías» de su cuenta."""
from django.db import migrations


def forwards(apps, schema_editor):
    Pigeon = apps.get_model("pigeons", "Pigeon")
    LoftBird = apps.get_model("loft", "LoftBird")
    batch = []
    for pigeon_id, owner_id in Pigeon.objects.filter(owner__isnull=False).values_list("id", "owner_id").iterator(chunk_size=5000):
        batch.append(LoftBird(user_id=owner_id, pigeon_id=pigeon_id))
        if len(batch) >= 5000:
            LoftBird.objects.bulk_create(batch, ignore_conflicts=True)
            batch = []
    if batch:
        LoftBird.objects.bulk_create(batch, ignore_conflicts=True)


class Migration(migrations.Migration):
    dependencies = [("loft", "0001_initial"), ("pigeons", "0001_initial")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
