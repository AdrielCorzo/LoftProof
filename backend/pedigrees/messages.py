"""Textos de la verificación, traducibles. Se guardan códigos y se traducen al mostrarlos."""
from django.utils.translation import gettext as _
from django.utils.translation import pgettext


def describe(code: str, args=None) -> str:
    a = list(args or [])
    texts = {
        "v_fmt": lambda: _("Esto no parece una anilla: tiene que llevar algún número."),
        "v_custom": lambda: _("Anilla personalizada (no sigue el formato país-año-número): se guarda tal como está escrita. Comprueba que coincide con el pedigrí."),
        "v_age": lambda: _("Sería del %(a)s y su hijo del %(b)s: la anilla probablemente está mal leída.") % {"a": a[0], "b": a[1]},
        "v_sex": lambda: _("En el sistema figura con el otro sexo."),
        "v_typo": lambda: _("Esa anilla no existe; el registro dice %(ring)s%(name)s. ¿Error de lectura?") % {
            "ring": a[0], "name": f" ({a[1]})" if len(a) > 1 and a[1] else ""},
        "v_conflict": lambda: _("En el sistema, %(child)s tiene registrado a %(name)s (%(ring)s).") % {
            "child": a[0], "name": a[1] or a[2], "ring": a[2]},
        "v_declx": lambda: _("La declaración de pichones de %(breeder)s indica otro progenitor: %(ring)s.") % {
            "breeder": a[0], "ring": a[1]},
        "v_name": lambda: _("En el sistema se llama «%(name)s».") % {"name": a[0]},
        "v_conf": lambda: _("Confirmado por el criador."),
        "v_decl": lambda: _("%(breeder)s declaró esta anilla entre sus pichones %(season)s de esta pareja.") % {
            "breeder": a[0], "season": a[1]},
        "v_own": lambda: _("Los padres son tuyos: lo declaras como criador."),
        "v_rootp": lambda: _("Ni una declaración del criador ni el registro lo prueban todavía: cuenta a la mitad hasta que aparezca una prueba."),
        "v_chain": lambda: _("Vínculo ya verificado en el sistema: se marca solo."),
        "v_wait": lambda: _("La anilla existe, pero este vínculo aún no tiene prueba en el sistema: cuenta a la mitad."),
        "v_new": lambda: _("Anilla nueva en el sistema: se avisará a quien la registre."),
    }
    maker = texts.get(code)
    return maker() if maker else code


def status_label(status: str) -> str:
    return {
        "auto": pgettext("verificación", "Verificado"),
        "pend": pgettext("verificación", "Sin prueba todavía"),
        "new": pgettext("verificación", "Anilla nueva"),
        "ring": pgettext("verificación", "Anilla dudosa"),
        "disp": pgettext("verificación", "En disputa"),
    }.get(status, status)


def position_label(pos: str) -> str:
    names = {
        "S": _("Padre"), "D": _("Madre"),
        "SS": _("Abuelo paterno"), "SD": _("Abuela paterna"), "DS": _("Abuelo materno"), "DD": _("Abuela materna"),
    }
    if pos in names:
        return names[pos]
    # Bisabuelos: «Bisabuelo (padre → madre → padre)»
    path = " → ".join(_("padre") if c == "S" else _("madre") for c in pos)
    return (_("Bisabuelo") if pos.endswith("S") else _("Bisabuela")) + f" ({path})"
