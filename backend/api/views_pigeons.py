"""Palomas con sesión: buscador, información completa (1 crédito), pedigrí en pantalla y en PDF (3 créditos),
foto, notas privadas y corrección de datos propios. Las reglas de cobro son las de credits/services.py."""
from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse
from django.urls import reverse
from django.utils.translation import get_language
from django.utils.translation import gettext as _

from credits import pedigree as pedigree_pdf
from credits import services as credits
from credits.models import PedigreeDownload
from loft import profile
from loft import services as loft_services
from loft.models import LoftBird, PigeonNote
from loft.services import LoftError
from pedigrees.images import ImageError
from pedigrees.models import Dispute
from pedigrees.images import prepare as prepare_image
from web.forms_loft import EditPigeonForm, NoteForm
from web.search import filter_options, search

from . import serializers as s
from .http import (
    ApiError,
    as_bool,
    endpoint,
    invalid,
    ok,
    page_number,
    paginate,
    payload,
    require_can_write,
    require_ready,
    throttled,
)
from .views_public import pigeon_by_ring

SEARCH_PARAMS = {  # nombre en la API → nombre en el buscador de la web (web/search.py)
    "q": "q", "in": "en", "loft": "palomar", "country": "pais", "year": "anio", "sex": "sexo",
    "link_status": "estado", "min_score": "min", "with_results": "res", "order": "orden",
    "mine": "mias", "situation": "sit",
}


def _search_params(get):
    params = {web: get.get(api, "") for api, web in SEARCH_PARAMS.items() if get.get(api)}
    for flag in ("res", "mias"):
        if flag in params:
            params[flag] = "1" if as_bool(params[flag]) else ""
    return params


@endpoint(("GET",), login=True)
def search_view(request):
    """Buscador: q (anilla, nombre o palomar), in (all|ring|name|loft), loft, country, year, sex (M|H),
    link_status, min_score (50|60|70|80), with_results, order (score|ring|new|name), mine y situation."""
    params = _search_params(request.GET)
    if params:
        throttled(request, "search", settings.SEARCHES_PER_USER_PER_HOUR)
    qs, active, sort = search(params, user=request.user)
    if not params:
        qs = qs.none()  # sin filtros no se lista la base de datos entera
    elif page_number(request) == 1:  # las páginas siguientes son la misma búsqueda
        from accounts.activity import log_search
        from accounts.models import SearchLog

        log_search(request.user, query=params.get("q", ""), filters=" · ".join(str(label) for _key, label in active),
                   source=SearchLog.Source.API)
    options = filter_options()
    return ok(paginate(request, qs, s.pigeon_mini, size=20, extra={
        "order": sort,
        "options": {"countries": [{"code": c, "name": str(n)} for c, n in options["countries"]],
                    "years": options["years"]},
    }))


def _full_pigeon(request, ring):
    pigeon = pigeon_by_ring(ring)
    if not credits.can_see_full(request.user, pigeon):
        raise ApiError(402, "locked", _("Desbloquea esta paloma para ver toda su información."),
                       extra={"price": settings.CREDITS_LOOKUP, "has_more_info": credits.has_more_info(pigeon)})
    throttled(request, "search", settings.SEARCHES_PER_USER_PER_HOUR)
    return pigeon


@endpoint(("POST",), login=True)
def unlock(request, ring):
    require_ready(request.user, _("Activa tu cuenta con el enlace que te enviamos por email antes de usar créditos."))
    pigeon = pigeon_by_ring(ring)
    before = credits.balance(request.user)
    try:
        access = credits.unlock(request.user, pigeon)
    except credits.NoMoreInfo as exc:
        raise ApiError(404, "no_more_info", str(exc))
    except credits.NotEnoughCredits as exc:
        raise ApiError(402, "not_enough_credits", str(exc), extra={"needed": exc.needed, "balance": exc.balance})
    after = credits.balance(request.user)
    return ok({
        "unlocked": True,
        "charged": before - after,  # 0 si es suya, ya estaba desbloqueada o es el administrador
        "access_until": s.iso(access.expires_at) if access else None,
        "balance": after,
    })


@endpoint(("GET",), login=True)
def full(request, ring):
    pigeon = _full_pigeon(request, ring)
    data = profile.build(pigeon, request.user)
    body = {
        **s.pigeon_public(pigeon, status=True),
        "open_disputes": pigeon.disputes.filter(status=Dispute.Status.OPEN).count(),
        "sire": s.pigeon_mini(pigeon.sire, status=True), "dam": s.pigeon_mini(pigeon.dam, status=True),
        "is_mine": data["is_owner"], "free": data["free"], "access_until": s.iso(data["access_until"]),
        "score_detail": {"results_used": pigeon.score_results, "relatives_with_results": pigeon.score_relatives},
        "results": [s.race_result(r) for r in data["results"]],
        "relatives": {"verified": s.relative_groups(data["verified"]),
                      "unverified": s.relative_groups(data["unverified"]),
                      "n_verified": data["n_verified"], "n_unverified": data["n_unverified"]},
        "in_my_loft": None,
    }
    record = data["record"]
    if record:
        body["in_my_loft"] = {
            "status": record.status, "since": s.iso(record.status_at), "has_photo": bool(record.photo),
            "notes": [s.note(n) for n in data["notes"]],
            "seasons": [{"year": e.season.year, "category": e.category, "pair": e.pair.number if e.pair_id else None}
                        for e in data.get("seasons", [])],
        }
    return ok(body)


@endpoint(("GET",), login=True)
def pedigree(request, ring):
    """Árbol de 4 generaciones: 15 posiciones como un montón binario (0 la paloma; de i salen 2i+1 padre y 2i+2 madre)."""
    pigeon = _full_pigeon(request, ring)
    return ok({
        "pigeon": s.pigeon_mini(pigeon, status=True),
        "tree": [s.tree_node(n) for n in pedigree_pdf.tree(pigeon)],
        "status_notes": [{"status": code, "label": str(label), "text": str(text)}
                         for code, label, text in pedigree_pdf.status_notes()],
        "price": credits.pedigree_price(request.user, pigeon),
        "free_redownload_until": s.iso(credits.free_redownload_until(request.user, pigeon)),
    })


@endpoint(("POST",), login=True)
def pedigree_pdf_view(request, ring):
    """Genera y cobra el PDF. multipart con «photo» opcional (solo palomas del propio palomar) o
    use_saved_photo=1. Devuelve el PDF; el código de verificación va en la cabecera X-Verification-Code."""
    require_ready(request.user, _("Activa tu cuenta con el enlace que te enviamos por email antes de usar créditos."))
    pigeon = pigeon_by_ring(ring)
    throttled(request, "pedigree_pdf", settings.PEDIGREES_PER_USER_PER_HOUR)
    if not credits.has_more_info(pigeon):
        raise ApiError(404, "no_more_info", str(credits.NoMoreInfo()))
    price = credits.pedigree_price(request.user, pigeon)
    if price and credits.balance(request.user) < price:
        balance = credits.balance(request.user)
        raise ApiError(402, "not_enough_credits", _("Necesitas %(n)s créditos y tienes %(b)s.") % {"n": price, "b": balance},
                       extra={"needed": price, "balance": balance})
    record = LoftBird.objects.filter(user=request.user, pigeon=pigeon).first()
    photo, new_photo = None, False
    if record:
        upload = request.FILES.get("photo")
        if upload:
            try:
                photo, new_photo = prepare_image(upload, settings.PIGEON_PHOTO_MAX_SIDE), True
            except ImageError as exc:
                raise ApiError(400, "bad_image", str(exc), {"photo": [str(exc)]})
        elif as_bool(request.POST.get("use_saved_photo")) and record.photo:
            try:
                with record.photo.open("rb") as handle:
                    photo = handle.read()
            except OSError:
                photo = None
    data = pedigree_pdf.snapshot(pigeon, photo)
    language = (get_language() or "es")[:2]
    download = PedigreeDownload(user=request.user, pigeon=pigeon, language=language, snapshot=data,
                                fingerprint=pedigree_pdf.fingerprint(data))
    verify_url = request.build_absolute_uri(reverse("web:verify_pedigree", args=[download.code]))
    pdf = pedigree_pdf.render(data, download.code, verify_url, language, photo)  # si falla, no se cobra nada
    try:
        charged = credits.charge_pedigree(request.user, pigeon, download)
    except credits.NotEnoughCredits as exc:
        raise ApiError(402, "not_enough_credits", str(exc), extra={"needed": exc.needed, "balance": exc.balance})
    if new_photo:
        loft_services.save_bird_photo(record, photo)
    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="pedigri-{pigeon.ring}-{download.code}.pdf"'
    response["X-Verification-Code"] = download.code
    response["X-Credits-Charged"] = str(charged)
    return response


@endpoint(("GET",), login=True)
def photo(request, ring):
    """La foto guardada de una paloma: solo la ve la cuenta que la subió."""
    pigeon = pigeon_by_ring(ring)
    record = LoftBird.objects.filter(user=request.user, pigeon=pigeon).first()
    if not record or not record.photo:
        raise Http404
    try:
        handle = record.photo.open("rb")
    except OSError:
        raise Http404
    response = FileResponse(handle, content_type="image/jpeg")
    response["X-Robots-Tag"] = "noindex"
    return response


@endpoint(("GET", "POST"), login=True)
def notes(request, ring):
    pigeon = pigeon_by_ring(ring)
    if request.method == "GET":
        if not LoftBird.objects.filter(user=request.user, pigeon=pigeon).exists():
            raise Http404
        return ok({"results": [s.note(n) for n in PigeonNote.objects.filter(user=request.user, pigeon=pigeon)[:100]]})
    data = payload(request)
    form = NoteForm({"category": data.get("category", ""), "body": data.get("body", ""),
                     "happened_on": data.get("happened_on") or ""})
    if not form.is_valid():
        raise invalid(form)
    try:
        created = loft_services.add_note(request.user, pigeon, form.cleaned_data["category"],
                                         form.cleaned_data["body"], form.cleaned_data["happened_on"])
    except LoftError as exc:
        raise ApiError(403, "not_yours", str(exc))
    return ok(s.note(created), status=201)


@endpoint(("POST",), login=True)
def back_in_loft(request, ring):
    pigeon = pigeon_by_ring(ring)
    if not LoftBird.objects.filter(user=request.user, pigeon=pigeon).exists():
        raise Http404
    loft_services.set_active(request.user, pigeon)
    return ok({"status": LoftBird.Status.ACTIVE})


@endpoint(("PATCH",), login=True)
def edit(request, ring):
    """El dueño corrige nombre y sexo."""
    require_ready(request.user)
    require_can_write(request.user)
    pigeon = pigeon_by_ring(ring)
    if pigeon.owner_id != request.user.pk:
        raise ApiError(403, "not_owner", _("Solo el dueño puede corregir los datos de esta paloma."))
    data = payload(request)
    form = EditPigeonForm({"name": data.get("name", pigeon.name), "sex": data.get("sex", pigeon.sex)})
    if not form.is_valid():
        raise invalid(form)
    try:
        changed = loft_services.edit_pigeon(request.user, pigeon, name=form.cleaned_data["name"],
                                            sex=form.cleaned_data["sex"])
    except LoftError as exc:
        raise ApiError(409, "cannot_edit", str(exc))
    pigeon.refresh_from_db()
    return ok({"changed": changed, "pigeon": s.pigeon_mini(pigeon, status=True)})
