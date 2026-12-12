"""Carreras de cada ficha (las que ya subieron los organizadores se unen aquí) y listas de inscritos."""
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def link_uploads(apps, schema_editor):
    ResultsUpload = apps.get_model("directory", "ResultsUpload")
    ListingRace = apps.get_model("directory", "ListingRace")
    for upload in ResultsUpload.objects.filter(race__isnull=False):
        ListingRace.objects.get_or_create(race_id=upload.race_id,
                                          defaults={"listing_id": upload.listing_id, "source": "upload"})


class Migration(migrations.Migration):

    dependencies = [
        ("directory", "0006_pedigris_de_los_participantes"),
        ("pigeons", "0015_regiones_del_mundo"),
        ("races", "0004_duplicadas_perdidas_y_cierre"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="EntryList",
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
                ("season", models.PositiveSmallIntegerField(verbose_name="temporada")),
                (
                    "original_name",
                    models.CharField(max_length=200, verbose_name="nombre del archivo"),
                ),
                (
                    "rows",
                    models.PositiveIntegerField(default=0, verbose_name="palomas"),
                ),
                (
                    "owners_notified",
                    models.PositiveIntegerField(
                        default=0, verbose_name="dueños avisados"
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(auto_now_add=True, verbose_name="subida"),
                ),
                (
                    "listing",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="entry_lists",
                        to="directory.listing",
                        verbose_name="ficha",
                    ),
                ),
                (
                    "uploaded_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="la subió",
                    ),
                ),
            ],
            options={
                "verbose_name": "lista de inscritos",
                "verbose_name_plural": "listas de inscritos",
                "ordering": ["-created_at", "-id"],
            },
        ),
        migrations.CreateModel(
            name="Entry",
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
                    "ring",
                    models.CharField(
                        max_length=60, verbose_name="anilla tal como aparece"
                    ),
                ),
                (
                    "ring_key",
                    models.CharField(
                        blank=True,
                        db_index=True,
                        max_length=60,
                        verbose_name="clave de la anilla",
                    ),
                ),
                (
                    "loft",
                    models.CharField(
                        blank=True, max_length=120, verbose_name="palomar"
                    ),
                ),
                (
                    "notified_at",
                    models.DateTimeField(
                        blank=True, null=True, verbose_name="se avisó al dueño"
                    ),
                ),
                (
                    "pigeon",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="pigeons.pigeon",
                        verbose_name="paloma",
                    ),
                ),
                (
                    "entry_list",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="entries",
                        to="directory.entrylist",
                        verbose_name="lista",
                    ),
                ),
            ],
            options={
                "verbose_name": "paloma inscrita",
                "verbose_name_plural": "palomas inscritas",
                "ordering": ["loft", "ring"],
            },
        ),
        migrations.CreateModel(
            name="ListingRace",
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
                    "source",
                    models.CharField(
                        choices=[
                            ("upload", "Resultados que subió el organizador"),
                            ("auto", "Mismo organizador o misma página de resultados"),
                            ("manual", "Unida a mano en el panel"),
                        ],
                        default="manual",
                        max_length=8,
                        verbose_name="cómo se unió",
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(auto_now_add=True, verbose_name="unida"),
                ),
                (
                    "listing",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="race_links",
                        to="directory.listing",
                        verbose_name="ficha",
                    ),
                ),
                (
                    "race",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="listing_link",
                        to="races.race",
                        verbose_name="carrera",
                    ),
                ),
            ],
            options={
                "verbose_name": "carrera de una ficha",
                "verbose_name_plural": "carreras de las fichas",
                "ordering": ["-race__date"],
            },
        ),
        migrations.RunPython(link_uploads, migrations.RunPython.noop),
    ]
