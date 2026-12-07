"""Preguntas frecuentes. Las cifras de la puntuación salen de los parámetros del panel,
así que la explicación siempre coincide con el cálculo real."""
import json

from django.utils.html import format_html, format_html_join, strip_tags
from django.utils.translation import gettext as _

from pigeons.models import Pigeon


def _num(value):
    from django.utils.formats import number_format

    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return number_format(float(text), decimal_pos=len(text.split(".")[1]) if "." in text else 0)


def items(params):
    w, t = params.weights, params.tiers
    pending = params.verify.get(Pigeon.LinkStatus.PENDING, 0.5)
    decay_pct = round((1 - params.decay) * 100, 1)
    weights_rows = format_html_join("", "<tr><td>{}</td><td class='mono'>{}</td></tr>", [
        (_("La propia paloma"), _num(w["self"])),
        (_("Padre, madre, hijos y hermanos"), " / ".join(_num(w[k]) for k in ("parent", "child", "sibling"))),
        (_("Medios hermanos, abuelos, nietos y tíos"),
         " / ".join(_num(w[k]) for k in ("half_sibling", "grandparent", "grandchild", "uncle"))),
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
        (_("¿Por qué sube o baja la puntuación de una paloma?"), format_html("<p>{}</p>", _(
            "Cambia sola cuando hay resultados nuevos de la paloma o de un pariente, cuando un vínculo se verifica "
            "o entra en disputa, cuando se añaden hijos o hermanos y, poco a poco, con el paso del tiempo, porque "
            "los resultados antiguos pesan menos. La flecha ▲/▼ indica el último cambio."))),
        (_("¿Por qué una paloma no sale en el ranking?"), format_html("<p>{}</p>", _(
            "Para entrar hace falta un mínimo de datos (confianza de al menos un %(pct)s %%): una paloma sin "
            "resultados en su familia se queda en 50 y fuera del ranking. También puede estar fuera mientras el "
            "equipo revisa un posible error o fraude.") % {"pct": round(params.ranking_min_confidence * 100)})),
        (_("¿Qué significa que un vínculo esté verificado?"), format_html("<p>{}</p>", _(
            "Que la relación entre padres e hijo está respaldada: la declaró el dueño de la pareja, coincide con "
            "un pedigrí ya verificado o lo confirmaron los criadores en una disputa. Los vínculos sin prueba "
            "cuentan menos y los que están en disputa no cuentan."))),
        (_("¿De dónde salen los resultados?"), format_html("<p>{}</p>", _(
            "Los importa LoftProof de carreras y derbies cuyas webs lo permiten. Los criadores no suben "
            "resultados. Si una paloma de los resultados no estaba en LoftProof, se crea sin dueño hasta que su "
            "criador la reclame."))),
        (_("¿Cómo reclamo una paloma que aparece sin dueño?"), format_html("<p>{}</p>", _(
            "Añádela a tu palomar o sube su pedigrí. Si el palomar que figura en los resultados coincide con el "
            "de tu cuenta, pasa a tu nombre al momento; si no, un administrador lo revisa."))),
        (_("¿Quién ve mi palomar y mis notas?"), format_html("<p>{}</p>", _(
            "Solo tú. Tus años, parejas privadas, la situación de cada paloma y tus notas no son públicos. Son "
            "públicos la ficha de cada paloma, su árbol verificado, sus resultados y su puntuación."))),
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
