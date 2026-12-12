"""Invitación a pedir a los participantes que declaren parejas y pichones antes de la inscripción (desactivada),
y un párrafo sobre eso en la bienvenida. El párrafo va antes de la frase de actualizar la ficha una vez al año; si
alguien quitó esa frase en el panel, la bienvenida no se toca."""
from django.db import migrations, models

WELCOME_ES_BEFORE = "Te pedimos actualizarla una vez al año, antes de que empiece la temporada."
WELCOME_ES_ADD = (
    "Pide a tus participantes que suban a LoftProof sus parejas reproductoras y sus pichones antes de la "
    "inscripción. Así cada paloma que vuela con ustedes tiene su pedigrí real y, si gana o sale a subasta, ya están "
    "los resultados de su familia. En tu ficha tienes un mensaje listo para enviarles."
)
WELCOME_EN_BEFORE = "We ask you to update it once a year, before the season starts."
WELCOME_EN_ADD = (
    "Ask your fanciers to enter their breeding pairs and youngsters on LoftProof before entries close. That way "
    "every bird that flies with you has its real pedigree and, if it wins or goes to auction, its family's results "
    "are already there. Your listing has a message ready to send them."
)

PEDIGREES = {
    "key": "pedigrees",
    "active": False,
    "subject_es": "{nombre}: el pedigrí de cada pichón, antes del {cierre}",
    "body_es": (
        "Cada temporada pasa lo mismo: gana una paloma o sale a subasta y nadie tiene a mano su pedigrí ni sabe cómo "
        "volaron sus hermanos.\n\n"
        "Si tus participantes suben a LoftProof sus parejas reproductoras y los pichones de cada pareja antes del "
        "{cierre}, cada paloma que vuela en {nombre} queda registrada con sus padres reales. LoftProof comprueba cada "
        "padre y cada madre con lo que declararon otros criadores y marca lo que no coincide.\n\n"
        "Lo que ganas tú:\n"
        "- El ganador y los primeros puestos tienen su pedigrí desde el primer día, con los resultados de sus padres, "
        "hermanos, medios hermanos y primos en las carreras que tenemos registradas.\n"
        "- Si subastas palomas, el dueño descarga gratis el pedigrí en PDF, con una segunda página de resultados de "
        "la familia y un código que cualquier comprador comprueba en loftproof.com.\n"
        "- Cuantos más participantes lo hagan, más completa es la información de las palomas de tu {tipo}.\n\n"
        "En tu ficha tienes un mensaje listo para mandar a tus participantes por email o WhatsApp, con el enlace para "
        "que creen su palomar gratis. Por cada palomero que se registra con tu enlace recibes créditos para ver la "
        "información de otras palomas.\n\n"
        "Para el palomero, subir sus palomas es gratis. Si tiene los apuntes en una libreta, le basta con una foto."
    ),
    "button_es": "Ver el mensaje para mis participantes",
    "subject_en": "{nombre}: every youngster's pedigree, before {cierre}",
    "body_en": (
        "It happens every season: a bird wins or goes to auction and nobody has its pedigree at hand or knows how "
        "its siblings flew.\n\n"
        "If your fanciers enter their breeding pairs and each pair's youngsters on LoftProof before {cierre}, every "
        "bird that flies in {nombre} is on record with its real parents. LoftProof checks each sire and dam against "
        "what other breeders declared and flags anything that does not match.\n\n"
        "What you get:\n"
        "- The winner and the top birds have their pedigree from day one, with the results of their parents, full "
        "and half siblings and cousins in the races we have on record.\n"
        "- If you auction birds, the owner downloads the pedigree as a PDF for free, with a second page of family "
        "results and a code any buyer can check on loftproof.com.\n"
        "- The more fanciers do it, the more complete the information on the birds in your {tipo}.\n\n"
        "Your listing has a message ready to send your fanciers by email or WhatsApp, with the link to create their "
        "loft for free. For every fancier who signs up with your link you get credits to look up other birds.\n\n"
        "Entering their birds is free for fanciers. If their records are in a notebook, a photo is enough."
    ),
    "button_en": "Get the message for my fanciers",
}


def add(apps, schema_editor):
    OutreachEmail = apps.get_model("directory", "OutreachEmail")
    OutreachEmail.objects.get_or_create(key="pedigrees", defaults=PEDIGREES)
    welcome = OutreachEmail.objects.filter(key="listed").first()
    if welcome is None:
        return
    changed = []
    if WELCOME_ES_ADD not in welcome.body_es and WELCOME_ES_BEFORE in welcome.body_es:
        welcome.body_es = welcome.body_es.replace(WELCOME_ES_BEFORE, WELCOME_ES_ADD + "\n\n" + WELCOME_ES_BEFORE, 1)
        changed.append("body_es")
    if WELCOME_EN_ADD not in welcome.body_en and WELCOME_EN_BEFORE in welcome.body_en:
        welcome.body_en = welcome.body_en.replace(WELCOME_EN_BEFORE, WELCOME_EN_ADD + "\n\n" + WELCOME_EN_BEFORE, 1)
        changed.append("body_en")
    if changed:
        welcome.save(update_fields=changed)


class Migration(migrations.Migration):

    dependencies = [
        ("directory", "0005_punto_de_suelta_y_condiciones"),
    ]

    operations = [
        migrations.AddField(
            model_name="listing",
            name="pedigree_invited_at",
            field=models.DateTimeField(
                blank=True, null=True, verbose_name="invitación a pedir los pedigríes"
            ),
        ),
        migrations.AlterField(
            model_name="outreachemail",
            name="body_es",
            field=models.TextField(
                help_text="Una línea en blanco entre párrafos. Se sustituyen {nombre}, {tipo}, {lugar}, {fecha}, {temporada}, {usuario} y {cierre} (fecha límite para declarar parejas y pichones).",
                verbose_name="texto (ES)",
            ),
        ),
        migrations.AlterField(
            model_name="outreachemail",
            name="key",
            field=models.CharField(
                choices=[
                    ("listed", "Ficha publicada (primer aviso)"),
                    ("yearly", "Recordatorio anual para actualizar la ficha"),
                    ("results", "Invitación a subir los resultados"),
                    (
                        "pedigrees",
                        "Pedigríes de los participantes antes de la inscripción",
                    ),
                ],
                max_length=10,
                unique=True,
                verbose_name="situación",
            ),
        ),
        migrations.RunPython(add, migrations.RunPython.noop),
    ]
