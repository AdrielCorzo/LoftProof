"""Preguntas frecuentes. Las cifras de la puntuación salen de los parámetros del panel,
así que la explicación siempre coincide con el cálculo real."""
import json

from django.conf import settings
from django.utils.html import format_html, format_html_join, strip_tags
from django.utils.translation import gettext as _

from pigeons.models import Pigeon


def _num(value):
    from django.utils.formats import number_format

    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return number_format(float(text), decimal_pos=len(text.split(".")[1]) if "." in text else 0)


def pair_relation_labels():
    """Parentescos con la pareja, del más cercano al más lejano (misma tabla que el panel)."""
    return {
        "child": _("Hijos de la pareja"),
        "half_child": _("Hijos de uno solo, con otra pareja"),
        "sibling": _("Hermanos del macho o de la hembra"),
        "parent": _("Padres del macho o de la hembra"),
        "self": _("El macho y la hembra (sus propios resultados)"),
        "grandchild": _("Nietos"),
        "nephew": _("Sobrinos"),
        "half_sibling": _("Medios hermanos"),
        "grandparent": _("Abuelos"),
        "uncle": _("Tíos"),
        "cousin": _("Primos"),
    }


def items(params):
    w, t = params.weights, params.tiers
    pending = params.verify.get(Pigeon.LinkStatus.PENDING, 0.5)
    decay_pct = round((1 - params.decay) * 100, 1)
    min_km = _num(settings.RACE_MIN_DISTANCE_KM)
    min_miles = _num(round(settings.RACE_MIN_DISTANCE_KM / 1.609344))
    weights_rows = format_html_join("", "<tr><td>{}</td><td class='mono'>{}</td></tr>", [
        (_("La propia paloma"), _num(w["self"])),
        (_("Padre, madre, hijos y hermanos"), " / ".join(_num(w[k]) for k in ("parent", "child", "sibling"))),
        (_("Medios hermanos, abuelos, nietos, tíos y sobrinos"),
         " / ".join(_num(w[k]) for k in ("half_sibling", "grandparent", "grandchild", "uncle", "nephew"))),
        (_("Primos"), _num(w["cousin"])),
    ])
    tiers_rows = format_html_join("", "<tr><td>{}</td><td class='mono'>{}</td></tr>", [
        (_("Final de derby"), _num(t["final"])), (_("Nacional"), _num(t["national"])),
        (_("Hot spot"), _num(t["hotspot"])), (_("Club"), _num(t["club"])),
    ])
    score_answer = format_html(
        "<p>{intro}</p><ol>"
        "<li><b>{s1}</b> {s1b}</li>"
        "<li><b>{s2}</b> {s2b}</li>"
        "<li><b>{s3}</b> {s3b}</li>"
        "<li><b>{s4}</b> {s4b}</li></ol>"
        "<p class='formula'>{formula}</p>"
        "<h3>{wt}</h3><table class='ftable'><tbody>{weights}</tbody></table>"
        "<h3>{tt}</h3><table class='ftable'><tbody>{tiers}</tbody></table>"
        "<p>{precision}</p>",
        intro=_("La puntuación va de 0 a 100 y parte de 50, que significa «sin datos» o «en la media». "
                "Sale de los resultados de la propia paloma y de los de su familia en carreras y derbies."),
        s1=_("Cada resultado se convierte en un rendimiento."),
        s1b=_("Ganar vale 100; quedar a mitad de tabla, unos 51; perderse, %(lost)s. La curva premia más los "
              "primeros puestos: 35 + 65 × p², donde p es la posición relativa en la carrera.") % {
            "lost": _num(params.lost)},
        s2=_("Cada resultado tiene un peso."),
        s2b=_("El peso multiplica el parentesco, el tipo de carrera, el tamaño del lote (un lote cuenta entero desde "
              "%(full)s palomas), la antigüedad (cada año pierde un %(decay)s %%) y la verificación del vínculo "
              "(verificado cuenta entero, sin prueba un %(pending)s %%, en disputa o rechazado nada).") % {
            "full": params.field_full, "decay": _num(decay_pct), "pending": round(pending * 100)},
        s3=_("Se hace la media ponderada con prudencia."),
        s3b=_("Con pocos datos la puntuación se queda cerca de 50: hace falta una familia con muchos buenos "
              "resultados para acercarse a 100 (constante de prudencia K = %(k)s).") % {"k": _num(params.k)},
        s4=_("Ajuste manual, solo por errores de datos."),
        s4b=_("El equipo puede sumar o restar como máximo %(limit)s puntos para corregir un error comprobado. "
              "Siempre se indica en la ficha de la paloma, con el motivo.") % {"limit": _num(params.manual_limit)},
        formula=_("Puntuación = 50 + Σ(peso × (rendimiento − 50)) ÷ (Σ peso + K) + ajuste manual"),
        wt=_("Cuánto cuenta cada pariente"), weights=weights_rows,
        tt=_("Cuánto cuenta cada tipo de carrera"), tiers=tiers_rows,
        precision=_("La puntuación se guarda con 4 decimales y se muestra con 2 (por ejemplo, 97,50). "
                    "Con millones de palomas, en caso de empate decide la confianza (cuántos datos hay detrás) "
                    "y después la anilla."),
    )
    return [
        (_("¿Qué es LoftProof?"), format_html("<p>{}</p>", _(
            "Una plataforma para comprobar el pedigrí de las palomas mensajeras con lo que hace su familia en "
            "carreras y derbies. Los criadores suben sus pedigríes y registros; LoftProof verifica los vínculos "
            "y calcula una puntuación familiar."))),
        (_("¿Cómo se calcula la puntuación?"), score_answer),
        (_("¿Cómo se calcula el ranking de parejas reproductoras?"), format_html(
            "<p>{a}</p><ol><li>{b}</li><li>{c}</li><li>{d}</li><li>{e}</li></ol>"
            "<h3>{tt}</h3><table class='ftable'><tbody>{table}</tbody></table>"
            "<p class='formula'>{f}</p><p>{g}</p>",
            a=_("Una pareja es un macho y una hembra con hijos registrados en LoftProof. Su puntuación sale de los "
                "resultados de toda su familia en carreras y derbies: hijos, hermanos, padres, nietos, sobrinos, "
                "tíos, abuelos y primos, además de los resultados propios del macho y de la hembra."),
            b=_("Para cada pariente que compitió se calcula su rendimiento medio: cada resultado vale según el "
                "puesto y las palomas que compitieron en la carrera, el tipo de carrera y su antigüedad."),
            c=_("Cada pariente pesa según su parentesco con la pareja (tabla de abajo), la verificación de su "
                "vínculo y cuántos resultados tiene: un pariente con muchas carreras pesa más que uno con una sola. "
                "Quien es pariente por los dos lados cuenta una sola vez, con el peso más alto."),
            d=_("Se suman los rendimientos y se dividen entre los parientes que compitieron, con prudencia "
                "(K = %(k)s): una pareja con un solo pariente afortunado no supera a una pareja probada.") % {
                "k": _num(params.pair_k)},
            e=_("Para entrar en el ranking hacen falta al menos %(n)s parientes que hayan competido.") % {
                "n": params.pair_min_competitors},
            tt=_("Cuánto cuenta cada pariente de la pareja"),
            table=format_html_join("", "<tr><td>{}</td><td class='mono'>{}</td></tr>", [
                (label, _num(params.pair_weights[key])) for key, label in pair_relation_labels().items()]),
            f=_("Pareja = 50 + Σ(peso × (rendimiento − 50)) ÷ (Σ peso + K) + ajuste manual"),
            g=_("Se puede ver por años: el ranking de un año solo usa los resultados de las carreras de ese año. "
                "La portada muestra las mejores y el ranking completo, 100 por página."),
        )),
        (_("¿Por qué sube o baja la puntuación de una paloma?"), format_html("<p>{}</p>", _(
            "Cambia sola cuando hay resultados nuevos de la paloma o de un pariente, cuando un vínculo se verifica "
            "o entra en disputa, cuando se añaden hijos o hermanos y, poco a poco, con el paso del tiempo, porque "
            "los resultados antiguos pesan menos. La flecha ▲/▼ indica el último cambio."))),
        (_("¿Por qué una pareja no sale en el ranking?"), format_html("<p>{}</p>", _(
            "Porque todavía no tiene suficientes parientes con resultados (al menos %(n)s), porque sus "
            "vínculos aún no tienen prueba o están en disputa, o porque el equipo la sacó temporalmente mientras "
            "revisa un posible error o fraude.") % {"n": params.pair_min_competitors})),
        (_("¿Qué significa que un vínculo esté verificado?"), format_html("<p>{}</p>", _(
            "Que la relación entre padres e hijo está respaldada: la declaró el dueño de la pareja, coincide con "
            "un pedigrí ya verificado o lo confirmaron los criadores en una disputa. Los vínculos sin prueba "
            "cuentan menos y los que están en disputa no cuentan."))),
        (_("¿De dónde salen los resultados?"), format_html("<p>{}</p>", _(
            "Los importa LoftProof de carreras y derbies cuyas webs lo permiten. Solo cuentan las carreras de "
            "más de %(miles)s millas (%(km)s km): los vuelos de entrenamiento y las carreras más cortas no se "
            "importan. Los criadores no suben resultados. Si una paloma de los resultados no estaba en LoftProof, "
            "se crea sin dueño hasta que su criador la reclame.") % {"miles": min_miles, "km": min_km})),
        (_("¿Cómo reclamo una paloma que aparece sin dueño?"), format_html("<p>{}</p>", _(
            "Añádela a tu palomar o sube su pedigrí. Si el palomar que figura en los resultados coincide con el "
            "de tu cuenta, pasa a tu nombre al momento; si no, un administrador lo revisa."))),
        (_("¿Quién ve mi palomar y mis notas?"), format_html("<p>{}</p>", _(
            "Solo tú. Tus años, parejas privadas, la situación de cada paloma y tus notas no son públicos. La "
            "ficha básica de cada paloma (anilla, nombre, palomar y puntuación) es pública; su árbol, sus parientes "
            "y sus resultados los ven quienes la desbloquean con un crédito, además de ti si es tuya."))),
        (_("¿Qué cuesta usar LoftProof?"), format_html(
            "<p>{}</p><ul><li>{}</li><li>{}</li><li>{}</li></ul>",
            _("Subir tus palomas, buscar, ver la ficha básica y el ranking son gratis. Algunas funciones se pagan "
              "con créditos: 1 crédito = 1 dólar."),
            _("Ver toda la información de una paloma (árbol, parientes con su puntuación y resultados de la "
              "familia): %(n)s crédito. Queda desbloqueada %(d)s días.") % {
                "n": settings.CREDITS_LOOKUP, "d": settings.LOOKUP_ACCESS_DAYS},
            _("Descargar su pedigrí en PDF: %(n)s créditos. Volver a descargarlo en %(d)s días es gratis.") % {
                "n": settings.CREDITS_PEDIGREE, "d": settings.PEDIGREE_REDOWNLOAD_DAYS},
            _("Tus palomas y las de tu palomar se ven completas sin pagar, con su pedigrí de 4 generaciones. "
              "Al crear tu cuenta te regalamos %(n)s créditos para probar. Si de una paloma no tenemos más "
              "información que la ficha básica, te lo decimos y no se cobra.") % {"n": settings.CREDITS_WELCOME})),
        (_("¿Cómo gano créditos invitando a otros palomeros?"), format_html("<p>{}</p>", _(
            "En «Créditos» tienes tu código de invitación y un enlace para compartir. Cuando otro palomero crea su "
            "cuenta con tu código (y la activa, si se lo pedimos), te regalamos %(n)s créditos. El código es "
            "opcional al registrarse: sin código la cuenta se crea igual.") % {"n": settings.CREDITS_REFERRAL})),
        (_("¿Cómo compro créditos?"), format_html("<p>{}</p>", _(
            "En «Créditos» (arriba, junto a «Mi cuenta») eliges un paquete y pagas con tarjeta en la página segura "
            "de Stripe. LoftProof no ve ni guarda tu tarjeta. Los créditos no caducan. Si el pago con tarjeta no "
            "está disponible, escríbenos y te los añadimos."))),
        (_("¿Qué trae el pedigrí en PDF?"), format_html("<p>{}</p>", _(
            "La primera página es el árbol de 4 generaciones: cada paloma con su anilla, su puntuación, si el "
            "vínculo está verificado y sus mejores resultados. En las siguientes, los resultados de la paloma y de "
            "todos sus parientes con resultados (hijos, hermanos, sobrinos, primos…). Recoge los datos del día en "
            "que lo descargas."))),
        (_("¿Por qué una paloma del pedigrí dice «sin prueba todavía»?"), format_html("<p>{}</p>", _(
            "Porque quien subió el pedigrí declaró a sus padres, pero aún no hay prueba que lo confirme: ni un "
            "vínculo ya verificado, ni la declaración de pichones del criador de los padres, ni una prueba de ADN. "
            "Esas palomas salen en el pedigrí con su estado y cuentan a la mitad en la puntuación. «En disputa» "
            "significa que hay datos que lo contradicen; entonces no cuenta."))),
        (_("¿Cómo sé que un pedigrí de LoftProof es auténtico?"), format_html("<p>{}</p>", _(
            "Cada PDF lleva al pie un código de verificación y un código QR. Ábrelo o escribe el código en "
            "loftproof.cloud/verificar: verás la fecha, la paloma y sus ascendientes tal como se imprimieron. Si no "
            "coinciden con el papel, el PDF se modificó."))),
        (_("¿La puntuación garantiza algo?"), format_html("<p>{}</p>", _(
            "No. Es una estimación basada en los datos disponibles: no garantiza la ascendencia, la salud ni el "
            "rendimiento futuro de ninguna paloma."))),
    ]


def json_ld(faq_items):
    data = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": str(q),
                        "acceptedAnswer": {"@type": "Answer", "text": " ".join(strip_tags(str(a)).split())}}
                       for q, a in faq_items],
    }
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
