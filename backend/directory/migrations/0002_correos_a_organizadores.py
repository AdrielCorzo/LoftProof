"""Los dos correos a organizadores, desactivados. Los textos se cambian después en el panel."""
from django.db import migrations

LISTED = {
    "key": "listed",
    "active": False,
    "subject_es": "{nombre} ya tiene su ficha en el directorio de LoftProof",
    "body_es": (
        "LoftProof es un palomar digital donde los palomeros guardan sus palomas por años y comprueban pedigríes. "
        "Tiene un directorio de one loft y clubes por país, estado y ciudad, y {nombre} ya aparece en él.\n\n"
        "Armamos la ficha con lo que publicas en tu web y la revisamos el {fecha}: dónde están, costos, fechas y "
        "carreras de la temporada {temporada}. Aparecer es gratis.\n\n"
        "También creamos un usuario con este email para que la ficha sea tuya. Con el botón eliges tu contraseña y "
        "corriges lo que haga falta.\n\n"
        "Solo te pedimos una cosa: actualizarla una vez al año, antes de que empiece la temporada, para que los "
        "palomeros vean costos y fechas al día.\n\n"
        "Si prefieres no aparecer, al pie de este correo puedes eliminar la ficha y el usuario."
    ),
    "button_es": "Ver y corregir mi ficha",
    "subject_en": "{nombre} is now listed in the LoftProof directory",
    "body_en": (
        "LoftProof is a digital loft where fanciers keep their birds by year and check pedigrees. It has a directory "
        "of one loft races and clubs by country, state and city, and {nombre} is now in it.\n\n"
        "We built the listing from what you publish on your website and reviewed it on {fecha}: location, fees, dates "
        "and races for the {temporada} season. Being listed is free.\n\n"
        "We also created a user with this email so the listing is yours. Use the button to choose your password and "
        "correct anything that is wrong.\n\n"
        "We only ask one thing: update it once a year, before the season starts, so fanciers see current fees and "
        "dates.\n\n"
        "If you would rather not be listed, you can delete the listing and the user at the bottom of this email."
    ),
    "button_en": "View and correct my listing",
}

YEARLY = {
    "key": "yearly",
    "active": False,
    "subject_es": "{nombre}: ¿siguen igual los datos de tu ficha para la nueva temporada?",
    "body_es": (
        "La ficha de {nombre} en el directorio de LoftProof muestra los datos de la temporada {temporada}. La última "
        "revisión fue el {fecha}.\n\n"
        "Si cambiaron las fechas, los costos o las carreras, entra y actualízala. Son unos minutos y los palomeros "
        "ven el cambio al momento.\n\n"
        "Si todo sigue igual, entra y confirma que está al día."
    ),
    "button_es": "Actualizar mi ficha",
    "subject_en": "{nombre}: is your listing still right for the new season?",
    "body_en": (
        "The {nombre} listing in the LoftProof directory shows the {temporada} season. It was last reviewed on "
        "{fecha}.\n\n"
        "If dates, fees or races have changed, sign in and update it. It takes a few minutes and fanciers see the "
        "change right away.\n\n"
        "If nothing has changed, sign in and confirm it is up to date."
    ),
    "button_en": "Update my listing",
}


def create(apps, schema_editor):
    OutreachEmail = apps.get_model("directory", "OutreachEmail")
    for item in (LISTED, YEARLY):
        OutreachEmail.objects.get_or_create(key=item["key"], defaults=item)


class Migration(migrations.Migration):
    dependencies = [("directory", "0001_inicial")]
    operations = [migrations.RunPython(create, migrations.RunPython.noop)]
