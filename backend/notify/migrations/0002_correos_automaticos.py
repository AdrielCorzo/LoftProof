"""Interruptor de los correos automáticos a palomeros. El recordatorio del cierre empieza apagado."""
from django.db import migrations, models


def add(apps, schema_editor):
    apps.get_model("notify", "AutoEmail").objects.get_or_create(key="deadline", defaults={"active": False})


class Migration(migrations.Migration):

    dependencies = [
        ("notify", "0001_avisos"),
    ]

    operations = [
        migrations.CreateModel(
            name="AutoEmail",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "key",
                    models.CharField(
                        choices=[
                            (
                                "deadline",
                                "Recordatorio del cierre de declaraciones de parejas y pichones",
                            )
                        ],
                        max_length=20,
                        unique=True,
                        verbose_name="correo",
                    ),
                ),
                (
                    "active",
                    models.BooleanField(
                        default=False,
                        help_text="Sin marcar, este correo no se envía a nadie.",
                        verbose_name="activo",
                    ),
                ),
                (
                    "updated_at",
                    models.DateTimeField(auto_now=True, verbose_name="modificado"),
                ),
            ],
            options={
                "verbose_name": "correo automático a palomeros",
                "verbose_name_plural": "correos automáticos a palomeros",
                "ordering": ["key"],
            },
        ),
        migrations.RunPython(add, migrations.RunPython.noop),
    ]
