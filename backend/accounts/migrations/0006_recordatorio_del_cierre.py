"""Recordatorio del cierre de declaraciones: la cuenta puede darse de baja y se guarda el último enviado."""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0005_cuentas_telefono_busquedas"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="deadline_reminded_on",
            field=models.DateField(
                blank=True,
                editable=False,
                null=True,
                verbose_name="último recordatorio del cierre (fecha prevista)",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="deadline_reminders",
            field=models.BooleanField(
                default=True,
                help_text="Correo semanal hasta el cierre de declaraciones de su país (loft/reminders.py).",
                verbose_name="recordatorios del cierre de declaraciones",
            ),
        ),
    ]
