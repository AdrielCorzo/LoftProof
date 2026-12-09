"""Preguntas frecuentes. Las cifras de la puntuación salen de los parámetros del panel,
así que la explicación siempre coincide con el cálculo real."""
import json
import math
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from django.utils.html import format_html, format_html_join, strip_tags
from django.utils.translation import gettext as _
from django.utils.translation import gettext_noop

from pigeons.models import Pigeon


def _num(value):
    from django.utils.formats import number_format

    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return number_format(float(text), decimal_pos=len(text.split(".")[1]) if "." in text else 0)


def _int(value):
    """Entero con separador de miles: 10.000 en español, 10,000 en inglés."""
    from django.utils.formats import number_format

    return number_format(int(value), force_grouping=True)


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


def distance_labels(params):
    """Velocidad, medio fondo y fondo con sus millas y km (cortes de la AU, editables en el panel)."""
    mid, long_ = params.middle_from_miles, params.long_from_miles
    min_miles = round(settings.RACE_MIN_DISTANCE_KM / 1.609344)
    km = lambda miles: _num(round(miles * 1.609344, 1))  # noqa: E731
    return [
        (_("Velocidad"), _("de %(a)s a %(b)s millas (%(ka)s a %(kb)s km)") % {
            "a": _num(min_miles), "b": _num(mid - 1), "ka": _num(round(settings.RACE_MIN_DISTANCE_KM)),
            "kb": km(mid)}),
        (_("Medio fondo"), _("de %(a)s a %(b)s millas (%(ka)s a %(kb)s km)") % {
            "a": _num(mid), "b": _num(long_ - 1), "ka": km(mid), "kb": km(long_)}),
        (_("Fondo"), _("%(a)s millas o más (desde %(ka)s km)") % {"a": _num(long_), "ka": km(long_)}),
    ]


def region_rows():
    """Una fila por región disponible: cría, temporada de pichones y último día para declarar."""
    from django.utils.formats import date_format

    from pigeons.models import Region

    def md(day):
        return date_format(day, "MONTH_DAY_FORMAT")

    rows = []
    for region in Region.available():
        year = region.open_season(timezone.localdate())
        breeding, young = region.breeding(year), region.young_season(year)
        rows.append((region.name, f"{md(breeding[0])} – {md(breeding[1])}", f"{md(young[0])} – {md(young[1])}",
                     md(region.deadline(year) - timedelta(days=1))))
    return rows


def pairing_answer():
    """La página «Emparejar»: qué es el coeficiente, cómo se calcula y cómo leerlo (pigeons/kinship.py)."""
    generations = settings.PAIRING_GENERATIONS + 1
    bands = format_html_join("", "<tr><td>{}</td><td>{}</td><td class='mono'>{}</td></tr>", [
        (_("Baja"), _("Cruce abierto"), _("menos de %(a)s %%") % {"a": _num(6.25)}),
        (_("Moderada"), _("Cría en línea; primos hermanos dan %(a)s %%") % {"a": _num(6.25)},
         _("de %(a)s a %(b)s %%") % {"a": _num(6.25), "b": _num(12.5)}),
        (_("Alta"), _("Medios hermanos, abuelo con nieta o tío con sobrina dan %(a)s %%") % {"a": _num(12.5)},
         _("de %(a)s a %(b)s %%") % {"a": _num(12.5), "b": _num(25)}),
        (_("Muy alta"), _("Padre con hija o hermanos completos dan %(a)s %%") % {"a": _num(25)},
         _("%(a)s %% o más") % {"a": _num(25)}),
    ])
    return format_html(
        "<p>{intro}</p><ol><li><b>{s1}</b> {s1b}</li><li><b>{s2}</b> {s2b}</li><li><b>{s3}</b> {s3b}</li></ol>"
        "<p class='formula'>{formula}</p><p>{legend}</p>"
        "<h3>{bt}</h3><table class='ftable'><tbody>{bands}</tbody></table><p>{reading}</p>"
        "<h3>{mt}</h3><ul><li>{m1}</li><li>{m2}</li><li>{m3}</li><li>{m4}</li><li>{m5}</li></ul>"
        "<p>{limits}</p><p>{who}</p>",
        intro=_("En «Emparejar» escribes un macho y una hembra y LoftProof calcula la consanguinidad (COI) del "
                "pichón que saldría de los dos: la probabilidad de que reciba de sus dos padres la misma copia de un "
                "gen porque los dos la heredaron del mismo antepasado. Es el coeficiente de Wright, el que usan los "
                "libros genealógicos de otras especies."),
        s1=_("Se cargan los dos pedigríes."),
        s1b=_("Hasta %(g)s generaciones del pichón, con los padres que figuran en LoftProof. Los vínculos "
              "rechazados no cuentan.") % {"g": generations},
        s2=_("Se buscan los antepasados que comparten."),
        s2b=_("Y, para cada uno, todos los caminos que llegan a él desde el macho y desde la hembra sin pasar dos "
              "veces por la misma paloma."),
        s3=_("Cada par de caminos suma."),
        s3b=_("Cuanto más cerca está el antepasado, más suma. Si ese antepasado ya era consanguíneo, suma más."),
        formula=_("COI = Σ (½)^(n1 + n2 + 1) × (1 + F del antepasado)"),
        legend=_("n1 y n2 son las generaciones que hay del macho y de la hembra al antepasado común, y F es la "
                 "consanguinidad de ese antepasado."),
        bt=_("Cómo leer el resultado"), bands=bands,
        reading=_("Cuanto más alta, más se parecen los hijos a los antepasados que comparten: se fijan sus virtudes "
                  "y también pueden salir sus defectos. No hay un número bueno o malo para todos: depende de lo "
                  "que busques con esa pareja."),
        mt=_("Qué más enseña la página"),
        m1=_("De qué antepasado viene cada parte de la consanguinidad y en qué generación está por cada lado."),
        m2=_("Cuánto pedigrí conocemos en cada generación. Un antepasado que falta cuenta como si no fuera "
             "pariente de nadie, así que con el pedigrí incompleto el número real puede ser mayor."),
        m3=_("El mismo cálculo solo con vínculos verificados, cuando da un resultado distinto."),
        m4=_("La puntuación familiar del macho y de la hembra por distancia y lo que cada uno crió ya, juntos o "
             "con otras parejas."),
        m5=_("Con una sola paloma, las de tu palomar con las que podrías emparejarla, cada una con su "
             "consanguinidad."),
        limits=_("Es una estimación con los datos que hay en LoftProof. No garantiza la ascendencia, la salud ni "
                 "el rendimiento de ningún pichón."),
        who=_("Es gratis y funciona con tus palomas, las de tu palomar y las que tengas desbloqueadas."),
    )


def items(params):
    w, t = params.weights, params.tiers
    pending = params.verify.get(Pigeon.LinkStatus.PENDING, 0.5)
    decay_pct = round((1 - params.decay) * 100, 1)
    pair_decay_pct = round((1 - params.pair_decay) * 100, 1)
    full = params.field_full
    lot = lambda n: _num(round(math.log10(n) / math.log10(full), 2))  # noqa: E731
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
    distance_rows = format_html_join("", "<tr><td>{}</td><td>{}</td></tr>", distance_labels(params))
    cap_text = (_("Sin tope: hay derbies de más de 10.000 palomas y cuentan más.") if params.field_cap <= 0
                else _("Como máximo vale %(cap)s.") % {"cap": _num(params.field_cap)})
    cap_text = format_html("{} {}", cap_text, _(
        "Las carreras de menos de %(n)s palomas no cuentan para ninguna puntuación: en lotes tan pequeños el "
        "puesto dice poco.") % {"n": _int(params.min_field)})
    # Ejemplo de un pichón: dos hot spots (80 y 72) y perdido en la final (15), con lotes del mismo tamaño.
    hs, fin = params.tiers["hotspot"], params.tiers["final"]
    example_all = (80 * hs + 72 * hs + params.lost * fin) / (2 * hs + fin)
    seasons = params.pair_max_years + 1
    lot_rows = format_html_join("", "<tr><td>{}</td><td class='mono'>{}</td></tr>", [
        (_("%(n)s palomas") % {"n": _int(n)}, lot(n)) for n in (100, 500, full, 5000, 10000, 50000)])
    score_answer = format_html(
        "<p>{intro}</p><ol>"
        "<li><b>{s1}</b> {s1b}</li>"
        "<li><b>{s2}</b> {s2b}</li>"
        "<li><b>{s3}</b> {s3b}</li>"
        "<li><b>{s4}</b> {s4b}</li></ol>"
        "<p class='formula'>{formula}</p>"
        "<p class='formula'>{pformula}</p>"
        "<p class='formula'>{lformula}</p>"
        "<h3>{lt}</h3><table class='ftable'><tbody>{lots}</tbody></table><p>{cap}</p>"
        "<h3>{wt}</h3><table class='ftable'><tbody>{weights}</tbody></table>"
        "<h3>{tt}</h3><table class='ftable'><tbody>{tiers}</tbody></table>"
        "<h3>{dt}</h3><p>{dintro}</p><table class='ftable'><tbody>{distances}</tbody></table>"
        "<p>{precision}</p>"
        "<h3>{rt}</h3><p>{r1}</p><p>{r2}</p><p>{r3}</p>",
        intro=_("La puntuación va de 0 a 100 y parte de 50, que significa «sin datos» o «en la media». "
                "Sale de los resultados de la propia paloma y de los de su familia en carreras y derbies."),
        s1=_("Cada resultado se convierte en un rendimiento."),
        s1b=_("Ganar vale 100; quedar a mitad de tabla, unos 51; perderse, %(lost)s. La curva premia más los "
              "primeros puestos: 35 + 65 × p², donde p es la posición relativa en la carrera (el primero tiene "
              "p = 1 y el último p = 0).") % {"lost": _num(params.lost)},
        s2=_("Cada resultado tiene un peso."),
        s2b=_("El peso multiplica el parentesco, el tipo de carrera, el tamaño del lote (cuantas más palomas, más "
              "vale; %(full)s palomas valen 1), la antigüedad (cada año pierde un %(decay)s %%) y la verificación "
              "del vínculo (verificado cuenta entero, sin prueba un %(pending)s %%, en disputa o rechazado "
              "nada).") % {"full": _int(full), "decay": _num(decay_pct), "pending": round(pending * 100)},
        s3=_("Se hace la media ponderada con prudencia."),
        s3b=_("Con pocos datos la puntuación se queda cerca de 50: hace falta una familia con muchos buenos "
              "resultados para acercarse a 100 (constante de prudencia K = %(k)s).") % {"k": _num(params.k)},
        s4=_("Ajuste manual, solo por errores de datos."),
        s4b=_("El equipo puede sumar o restar como máximo %(limit)s puntos para corregir un error comprobado. "
              "Siempre se indica en la ficha de la paloma, con el motivo.") % {"limit": _num(params.manual_limit)},
        formula=_("Puntuación = 50 + Σ(peso × (rendimiento − 50)) ÷ (Σ peso + K) + ajuste manual"),
        pformula=_("p = 1 − (puesto − 1) ÷ (palomas − 1)  ·  rendimiento = 35 + 65 × p²"),
        lformula=_("Lote = log10(palomas) ÷ log10(%(full)s)") % {"full": _int(full)},
        lt=_("Cuánto vale cada tamaño de lote"), lots=lot_rows, cap=cap_text,
        wt=_("Cuánto cuenta cada pariente"), weights=weights_rows,
        tt=_("Cuánto cuenta cada tipo de carrera"), tiers=tiers_rows,
        dt=_("Puntuación por distancia"),
        dintro=_("Cada paloma tiene una puntuación general, con todas las carreras, y una para cada distancia "
                 "(velocidad, medio fondo y fondo), con el mismo cálculo pero solo con las carreras de esa "
                 "distancia. Los cortes siguen a la AU (American Racing Pigeon Union): medio fondo por debajo de "
                 "350 millas y fondo desde 350. Si la familia no tiene resultados de una distancia, sale «—». "
                 "Las carreras sin distancia publicada solo cuentan en la general."),
        distances=distance_rows,
        precision=_("La puntuación se guarda con 4 decimales y se muestra con 2 (por ejemplo, 97,50)."),
        rt=_("Qué carreras cuentan y cuándo hay puntuación"),
        r1=_("Solo cuentan carreras: los entrenamientos y los vuelos de 100 millas o menos no cuentan. Si la misma "
             "carrera aparece en dos webs, cuenta una sola vez. Los resultados se actualizan hasta %(days)s días "
             "después de la carrera y luego quedan cerrados. Si la web no dice cuántas palomas se enjaularon, el "
             "lote son las que aparecen en los resultados.") % {"days": settings.RESULTS_UPDATE_DAYS},
        r2=_("Una carrera en la que la paloma se perdió cuenta en la media con rendimiento %(lost)s: con 4 carreras "
             "y una perdida, se promedian las 4. Si la web de un derby solo publica las palomas que llegaron, la "
             "que corrió una carrera y no vuelve a aparecer en las siguientes se da por perdida en la "
             "siguiente.") % {"lost": _num(params.lost)},
        r3=_("Una paloma tiene puntuación si corrió al menos %(own)s carreras que cuentan (perderse también cuenta "
             "como carrera) o si al menos %(kids)s de sus hijos corrieron. Si no, sale «sin puntuación» y no entra "
             "en los rankings.") % {"own": params.min_own_races, "kids": params.min_children_raced},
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
            "<p class='formula'>{f}</p><p class='formula'>{f2}</p>"
            "<h3>{st}</h3><ul><li><b>{s1}</b> {s1b}</li><li><b>{s2}</b> {s2b}</li></ul>"
            "<h3>{xt}</h3><p>{x}</p><p>{g}</p><p>{races}</p>",
            a=_("Una pareja es un macho y una hembra que un criador declaró en su palomar para una región (por "
                "ahora, Estados Unidos). Cada región tiene su ranking. La puntuación sale de los resultados de su "
                "familia en carreras y derbies: hijos, hermanos, padres, nietos, sobrinos, tíos, abuelos y primos, "
                "además de los resultados propios del macho y de la hembra. Solo cuentan las palomas declaradas "
                "como pichón de su pareja antes de que empiece la temporada de pichones de la región, y solo sus "
                "carreras posteriores a esa declaración."),
            b=_("Para cada pariente que compitió se calcula su rendimiento medio: cada resultado vale según el "
                "puesto y las palomas que compitieron en la carrera (misma curva y mismo lote que la puntuación de "
                "cada paloma), el tipo de carrera y su antigüedad."),
            c=_("Cada pariente pesa según su parentesco con la pareja (tabla de abajo), la verificación de su "
                "vínculo y cuántos resultados tiene: fiabilidad = W ÷ (W + %(rk)s), donde W es la suma de los pesos "
                "de sus resultados, así que un pariente con muchas carreras pesa más que uno con una sola. "
                "Quien es pariente por los dos lados cuenta una sola vez, con el peso más alto.") % {
                "rk": _num(params.pair_result_k)},
            d=_("Se suman los rendimientos y se dividen entre los parientes que compitieron, con prudencia "
                "(K = %(k)s): una pareja con un solo pariente afortunado no supera a una pareja probada.") % {
                "k": _num(params.pair_k)},
            e=_("Para entrar en el ranking hacen falta al menos %(n)s pichones de la pareja con resultados.") % {
                "n": params.pair_min_children},
            tt=_("Cuánto cuenta cada pariente de la pareja"),
            table=format_html_join("", "<tr><td>{}</td><td class='mono'>{}</td></tr>", [
                (label, _num(params.pair_weights[key])) for key, label in pair_relation_labels().items()]),
            f=_("Pareja = 50 + Σ(peso × (rendimiento − 50)) ÷ (Σ peso + K) + ajuste manual"),
            f2=_("Peso del pariente = parentesco × verificación × W ÷ (W + %(rk)s)") % {
                "rk": _num(params.pair_result_k)},
            st=_("Dos puntuaciones para cada pareja"),
            s1=_("Todos los hijos (con perdidas)."),
            s1b=_("Cuenta todos los resultados de la familia, también las carreras en que una paloma se perdió "
                  "(rendimiento %(lost)s). Un pichón que se pierde en la final sigue aportando sus carreras "
                  "anteriores: su rendimiento es la media de todas. Mide qué parte de lo que cría la pareja vuelve "
                  "y rinde.") % {"lost": _num(params.lost)},
            s2=_("Sin perdidas."),
            s2b=_("La misma fórmula, pero sin las carreras en que cada pichón o pariente se perdió: un pichón "
                  "perdido en la final cuenta con sus carreras anteriores. Si un pichón solo tiene la carrera en que "
                  "se perdió, no cuenta. Mide cómo rinden los que regresan."),
            xt=_("Ejemplo: un pichón perdido en la final"),
            x=_("Dos hot spots con rendimiento 80 y 72 y la final, donde se perdió (%(lost)s). Su media no es "
                "simple, porque cada carrera pesa según su tipo (hot spot %(hs)s, final %(fin)s) y su lote: con "
                "lotes del mismo tamaño, (80 × %(hs)s + 72 × %(hs)s + %(lost)s × %(fin)s) ÷ (%(hs)s + %(hs)s + "
                "%(fin)s) = %(all)s en «todos los hijos». En «sin perdidas» se quita la final: (80 + 72) ÷ 2 = 76.") % {
                "lost": _num(params.lost), "hs": _num(hs), "fin": _num(fin), "all": _num(round(example_all, 2))},
            g=_("Hay dos rankings. El actual cuenta las carreras de las últimas %(n)s temporadas: cada temporada "
                "atrás un resultado pierde un %(decay)s %% y, pasadas %(n)s temporadas, esos pichones ya no aportan "
                "a los reproductores. El de cada año solo usa los resultados de las carreras de ese año, sin "
                "antigüedad, y queda como historial. La portada muestra las mejores del ranking actual y el "
                "ranking completo, 100 por página.") % {"decay": _num(pair_decay_pct), "n": seasons},
            races=_("También puedes elegir las carreras: todas, solo como pichones (su primera temporada en la "
                    "región) o solo como adultas."),
        )),
        (_("¿Qué tengo que declarar y hasta cuándo?"), format_html(
            "<p>{a}</p><table class='ftable'><thead><tr><th>{h1}</th><th>{h2}</th><th>{h3}</th><th>{h4}</th></tr>"
            "</thead><tbody>{rows}</tbody></table><ul><li>{b}</li><li>{c}</li><li>{d}</li><li>{e}</li></ul>",
            a=_("En «Mi palomar», en el año de las anillas de los pichones, añade cada pareja reproductora con la "
                "región donde van a volar sus pichones y, dentro de la pareja, sus pichones. Tiene que estar todo "
                "antes de que empiece la temporada de pichones de la región: tu panel muestra las fechas y los días "
                "que faltan."),
            h1=_("Región"), h2=_("Cría"), h3=_("Vuelos de pichones"), h4=_("Último día para declarar"),
            rows=format_html_join("", "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>", region_rows()),
            b=_("Lo que declares después queda en tu palomar, pero no suma al ranking de la región. Si cambias un "
                "pichón de pareja, cuenta la fecha del cambio."),
            c=_("Las adultas cuentan si las declaraste a tiempo cuando eran pichones. Una paloma que no se declaró "
                "en su año no entra nunca en el ranking."),
            d=_("Puedes declarar parejas en otra región aunque vivas en otro país: por ejemplo, si sus pichones van "
                "a un derby one loft de Estados Unidos, esa pareja compite en Estados Unidos. Tus demás parejas "
                "compiten en la región donde las declares."),
            e=_("Los resultados los busca e importa LoftProof. Ningún criador sube resultados. Si falta alguno, "
                "escríbenos a %(email)s.") % {"email": settings.CONTACT_EMAIL},
        )),
        (_("¿Qué es el ranking principal y el palomar completo?"), format_html(
            "<p>{}</p><p>{}</p>",
            _("En «Mi palomar», en cada año, escribe las series de anillas que compraste (por ejemplo, AU 2027 "
              "ARPU de la 1001 a la 1100). Si declaras como pichones de tus parejas al menos el %(p)s %% de esas "
              "anillas, ese año tiene «palomar completo» y tus parejas salen en el ranking principal con la "
              "insignia.") % {"p": round(params.complete_coverage * 100)},
            _("El ranking abierto incluye a todas las parejas con datos suficientes, hayan declarado o no sus "
              "anillas. El principal solo a las de palomares completos: así se ve qué parejas rinden contando "
              "todo lo que criaron, no solo lo que salió bien."))),
        (_("¿Qué pasa con los pichones que se pierden?"), format_html("<p>{}</p>", _(
            "Si un pichón se pierde en una carrera, ese resultado cuenta como perdido (rendimiento %(lost)s). Si "
            "se pierde o se muere antes de correr, márcalo así en tu palomar: cuenta como perdido en la puntuación "
            "«todos los hijos» de su pareja, y no cuenta en «sin perdidas». Esconder pérdidas no ayuda: la "
            "pareja solo entra en el ranking principal si declaraste casi todas las anillas que compraste.") % {
            "lost": _num(params.lost)})),
        (_("¿Por qué sube o baja la puntuación de una paloma?"), format_html("<p>{}</p>", _(
            "Cambia sola cuando hay resultados nuevos de la paloma o de un pariente, cuando un vínculo se verifica "
            "o entra en disputa, cuando se añaden hijos o hermanos y, poco a poco, con el paso del tiempo, porque "
            "los resultados antiguos pesan menos. La flecha ▲/▼ indica el último cambio."))),
        (_("¿Por qué una pareja no sale en el ranking?"), format_html("<p>{}</p>", _(
            "Porque nadie la declaró en una región, porque sus pichones se declararon después de que empezara la "
            "temporada de pichones, porque todavía no tiene suficientes pichones declarados a tiempo con "
            "resultados (al menos %(n)s), porque sus vínculos están en disputa, o porque el equipo la sacó "
            "temporalmente mientras revisa un posible error o fraude. En el ranking principal, además, el criador "
            "tiene que tener «palomar completo». En «sin perdidas» hacen falta al menos %(n)s pichones que no se "
            "hayan perdido.") % {"n": params.pair_min_children})),
        (_("¿Cómo se calcula la consanguinidad de una pareja?"), pairing_answer()),
        (_("Falta un resultado de mi paloma, ¿qué hago?"), format_html("<p>{}</p>", _(
            "Los resultados solo los importa LoftProof. Si falta un resultado de una paloma o de un pichón (por "
            "ejemplo, porque la web de la carrera no permite importarlo o todavía no la hemos dado de alta), "
            "escríbenos a %(email)s con la anilla, la carrera, la fecha y un enlace a los resultados publicados. "
            "El equipo lo revisa y lo añade a mano; la puntuación se recalcula sola.") % {
            "email": settings.CONTACT_EMAIL})),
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


# Preguntas que se repiten en las páginas que se indexan (estructura SEO-GEO, punto 9): 5-7 respuestas cortas con su
# schema FAQPage. Son las mismas de /preguntas/, así que siempre dicen lo mismo y ya están traducidas.
HOME_QUESTIONS = (
    gettext_noop("¿Qué es LoftProof?"),
    gettext_noop("¿Qué significa que un vínculo esté verificado?"),
    gettext_noop("¿De dónde salen los resultados?"),
    gettext_noop("¿Qué cuesta usar LoftProof?"),
    gettext_noop("¿Qué trae el pedigrí en PDF?"),
    gettext_noop("¿La puntuación garantiza algo?"),
)
RANKING_QUESTIONS = (
    gettext_noop("¿Qué es el ranking principal y el palomar completo?"),
    gettext_noop("¿Por qué una pareja no sale en el ranking?"),
    gettext_noop("¿Qué pasa con los pichones que se pierden?"),
    gettext_noop("¿Por qué sube o baja la puntuación de una paloma?"),
    gettext_noop("¿La puntuación garantiza algo?"),
)


def subset(faq_items, questions):
    """[(número en /preguntas/, pregunta, respuesta), …] en el orden pedido. El número sirve para enlazar #qN."""
    numbered = {str(q): (n, q, a) for n, (q, a) in enumerate(faq_items, start=1)}
    return [numbered[_(q)] for q in questions if _(q) in numbered]

