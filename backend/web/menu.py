"""Menú general (botón «Menú» de la barra superior): las páginas de LoftProof que sirven a todos, no a una cuenta.

Para añadir una página nueva basta con una línea en SECTIONS. Con login=True solo la ven las cuentas que entraron
(la página pide cuenta y a un visitante solo le llevaría al formulario de entrar).
"""
from dataclasses import dataclass, field

from django.urls import reverse
from django.utils.translation import gettext_lazy as _


@dataclass(frozen=True)
class Item:
    label: str
    hint: str
    route: str
    args: tuple = field(default_factory=tuple)
    login: bool = False


SECTIONS = (
    (_("Directorio"), (
        Item(_("One loft"), _("Derbies por país, estado y ciudad"), "web:directory", ("one_loft",)),
        Item(_("Clubes"), _("Clubes de palomas mensajeras cerca de ti"), "web:directory", ("club",)),
    )),
    (_("Rankings"), (
        Item(_("Ranking de parejas"), _("Las mejores parejas reproductoras por país"), "web:ranking"),
        Item(_("Fechas por región"), _("Hasta cuándo se declaran parejas y pichones"), "web:regions"),
    )),
    (_("Herramientas"), (
        Item(_("Buscar palomas"), _("Por anilla, criador o país"), "web:search", login=True),
        Item(_("Emparejar"), _("Consanguinidad de una pareja antes de unirla"), "web:pairing", login=True),
        Item(_("Comprobar un pedigrí"), _("Si un PDF de LoftProof es auténtico"), "web:verify_form"),
    )),
    (_("Ayuda"), (
        Item(_("Preguntas frecuentes"), _("Puntuación, créditos y verificación"), "web:faq"),
        Item(_("Normas para one loft y clubes"), _("Para organizadores con ficha en el directorio"), "web:policy",
             ("organizers",)),
    )),
)


def sections(request):
    """Las secciones con sus enlaces ya resueltos, sin las que piden cuenta si no la hay, y la actual marcada."""
    user = getattr(request, "user", None)
    logged_in = bool(user is not None and user.is_authenticated)
    path = request.path
    out = []
    for title, items in SECTIONS:
        links = []
        for item in items:
            if item.login and not logged_in:
                continue
            href = reverse(item.route, args=item.args)
            # /one-loft/ también queda marcado en /one-loft/us/… y en la ficha de cada derby.
            current = path == href or (item.route == "web:directory" and path.startswith(href))
            links.append({"label": item.label, "hint": item.hint, "href": href, "current": current})
        if links:
            out.append({"title": title, "links": links})
    return out
