"""Emparejar: probar una pareja antes de juntarla (consanguinidad, antepasados comunes, perfil, historial)
o, con una sola paloma, ver con cuáles del palomar se podría emparejar."""
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils.translation import gettext as _

from pigeons import kinship

from . import pairing
from .forms_loft import PairingForm
from .views import _throttled

FIELDS = ("macho", "hembra")


@login_required
def pairing_view(request):
    asked = any(request.GET.get(field, "").strip() for field in FIELDS)
    form = PairingForm(request.GET if asked else None)
    context = {
        "form": form, "options": pairing.loft_options(request.user), "references": pairing.reference_rows(),
        "generations": settings.PAIRING_GENERATIONS + 1, "lookup_price": settings.CREDITS_LOOKUP,
        "ticks": pairing.scale_ticks(),
    }

    def page(status=200):
        return render(request, "web/pairing.html", context, status=status)

    if not asked or not form.is_valid():
        return page()
    if _throttled(request, "pairing", settings.PAIRINGS_PER_USER_PER_HOUR):
        context["limited"] = True
        return page(429)
    birds, locked = {}, []
    for field in FIELDS:
        ring = form.cleaned_data[field]
        if not ring:
            continue
        pigeon, state = pairing.find(request.user, ring)
        if state == "missing":
            form.add_error(field, _("No tenemos esa paloma. Añádela a tu palomar o sube su pedigrí."))
        elif state == "locked":
            form.add_error(field, _("No es tuya ni la tienes desbloqueada."))
            locked.append(pigeon)
        else:
            birds[field] = pigeon
    context["locked"] = locked
    if form.errors:
        return page()
    if len(birds) == 2:
        sire, dam, swapped, problem = pairing.arrange(birds["macho"], birds["hembra"])
        if problem:
            form.add_error(None, problem)
            return page()
        if swapped:
            context["form"] = PairingForm({"macho": sire.ring_display, "hembra": dam.ring_display})
            context["swapped"] = True
        try:
            context["report"] = pairing.report(request.user, sire, dam)
        except kinship.TooComplex:
            context["too_complex"] = True
    else:
        field, focus = next(iter(birds.items()))
        as_sire = focus.sex == pairing.MALE if focus.sex else field == "macho"
        context["suggest"] = pairing.candidates(request.user, focus, as_sire, request.GET.get("orden", ""))
    return page()
