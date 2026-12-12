"""Región: continente (para agrupar los desplegables) y si la fecha de la temporada está confirmada."""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("pigeons", "0013_owner_label_sin_datos_personales"),
    ]

    operations = [
        migrations.AddField(
            model_name="region",
            name="continent",
            field=models.CharField(
                blank=True,
                choices=[
                    ("na", "América del Norte y el Caribe"),
                    ("sa", "América del Sur"),
                    ("eu", "Europa"),
                    ("as", "Asia y Oriente Medio"),
                    ("af", "África"),
                    ("oc", "Oceanía"),
                ],
                help_text="Agrupa las regiones en los desplegables y en la página de fechas.",
                max_length=2,
                verbose_name="continente",
            ),
        ),
        migrations.AddField(
            model_name="region",
            name="dates_verified",
            field=models.BooleanField(
                default=False,
                help_text="Márcalo cuando el inicio de la temporada de pichones esté comprobado con el calendario de la federación o de los clubes del país. Sin marcar, la web avisa de que la fecha es provisional.",
                verbose_name="fechas confirmadas",
            ),
        ),
        migrations.AlterField(
            model_name="region",
            name="position",
            field=models.PositiveSmallIntegerField(
                default=0,
                help_text="La de orden más bajo es la región por defecto. En las listas, las de orden menor que 10 salen primero en su continente; las demás, por nombre.",
                verbose_name="orden",
            ),
        ),
    ]
