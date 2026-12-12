"""La bienvenida pasa a dar el usuario y el enlace para crear la contraseña, y se añade la invitación a subir
resultados (desactivada). La bienvenida solo se reescribe si nadie cambió su texto en el panel."""
from django.db import migrations

OLD_SUBJECT = "{nombre} ya tiene su ficha en el directorio de LoftProof"

LISTED = {
    "key": "listed",
    "active": False,
    "subject_es": "{nombre} ya tiene su ficha y su usuario en LoftProof",
    "body_es": (
        "LoftProof es un palomar digital donde los palomeros guardan sus palomas por años y comprueban pedigríes. "
        "Tiene un directorio de one loft y clubes por país, estado y ciudad, y {nombre} ya aparece en él.\n\n"
        "Armamos la ficha con la información pública de {nombre} y la revisamos el {fecha}: dónde están, costos, "
        "fechas y carreras de la temporada {temporada}. Aparecer es gratis.\n\n"
        "Creamos una cuenta para que la ficha sea tuya. Tu usuario es {usuario}. Con el botón creas tu contraseña "
        "(el enlace vale 30 días) y entras a corregir o completar todo lo que ven los palomeros.\n\n"
        "Desde tu ficha también puedes subir los resultados de tus carreras, por años, en Excel o CSV.\n\n"
        "Te pedimos actualizarla una vez al año, antes de que empiece la temporada.\n\n"
        "Al crear tu contraseña aceptas las Normas para one loft y clubes. Si no estás de acuerdo o prefieres no "
        "aparecer, al pie de este correo puedes eliminar la ficha y el usuario."
    ),
    "button_es": "Crear mi contraseña y ver mi ficha",
    "subject_en": "{nombre} now has a listing and a user on LoftProof",
    "body_en": (
        "LoftProof is a digital loft where fanciers keep their birds by year and check pedigrees. It has a directory "
        "of one loft races and clubs by country, state and city, and {nombre} is now in it.\n\n"
        "We built the listing from public information about {nombre} and reviewed it on {fecha}: location, fees, "
        "dates and races for the {temporada} season. Being listed is free.\n\n"
        "We created an account so the listing is yours. Your username is {usuario}. Use the button to create your "
        "password (the link is valid for 30 days) and correct or complete everything fanciers see.\n\n"
        "From your listing you can also upload your race results, year by year, as Excel or CSV files.\n\n"
        "We ask you to update it once a year, before the season starts.\n\n"
        "By creating your password you accept the Rules for one loft races and clubs. If you do not agree or would "
        "rather not be listed, you can delete the listing and the user at the bottom of this email."
    ),
    "button_en": "Create my password and view my listing",
}

RESULTS = {
    "key": "results",
    "active": False,
    "subject_es": "{nombre}: sube tus resultados y aparece como Partner en LoftProof",
    "body_es": (
        "Desde la ficha de {nombre} puedes subir los resultados de tus carreras, de este año y de años anteriores. "
        "Es un archivo de Excel o CSV por carrera, con el puesto y la anilla de cada paloma.\n\n"
        "Lo revisamos y lo sumamos a LoftProof: cada paloma queda con su resultado y cuenta para la puntuación de su "
        "familia. Tu ficha pasa a mostrar la marca «Partner» y los palomeros ven que los resultados son los "
        "oficiales.\n\n"
        "Solo cuentan carreras de 100 millas o más; los entrenamientos no se suben."
    ),
    "button_es": "Subir resultados",
    "subject_en": "{nombre}: upload your results and become a LoftProof Partner",
    "body_en": (
        "From the {nombre} listing you can upload your race results, for this year and earlier years. It is one "
        "Excel or CSV file per race, with each bird's position and band number.\n\n"
        "We review it and add it to LoftProof: every bird gets its result and it counts toward its family's score. "
        "Your listing shows the “Partner” badge and fanciers see that the results are the official ones.\n\n"
        "Only races of 100 miles or more count; training tosses are not uploaded."
    ),
    "button_en": "Upload results",
}


def update(apps, schema_editor):
    OutreachEmail = apps.get_model("directory", "OutreachEmail")
    texts = {name: value for name, value in LISTED.items() if name not in ("key", "active")}
    OutreachEmail.objects.filter(key="listed", subject_es=OLD_SUBJECT).update(**texts)
    OutreachEmail.objects.get_or_create(key="listed", defaults=LISTED)
    OutreachEmail.objects.get_or_create(key="results", defaults=RESULTS)


class Migration(migrations.Migration):
    dependencies = [("directory", "0003_resultados_de_organizadores")]
    operations = [migrations.RunPython(update, migrations.RunPython.noop)]
