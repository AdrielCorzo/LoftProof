"""Mi palomar por años: temporadas, parejas numeradas con sus pichones, palomas, series de anillas y fotos de
registros leídas con IA. Cada consulta filtra por la cuenta de la sesión: nadie ve ni toca el palomar de otro."""
from django.conf import settings
from django.core.files.base import ContentFile
from django.db.models import Count, Prefetch
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.translation import gettext as _

from loft import deadlines, quality, services
from loft.models import LoftBird, Pair, RecordUpload, RingSeries, Season, SeasonBird
from loft.services import LoftError
from pedigrees import images
from pigeons.models import Region
from web.forms_loft import BirdForm, BirdRowFormSet, PairForm, PairRowFormSet, RingSeriesForm, YearForm, YoungForm
from web.search import search
from web.views_loft import PROBLEM_TIPS, apply_rows, seasons_summary

from . import serializers as s
from .http import ApiError, as_bool, endpoint, invalid, ok, paginate, payload, require_can_write, require_ready

TABS = {"pairs": None, "young": SeasonBird.Category.YOUNG, "all": None, "other": SeasonBird.Category.OTHER}


def _season(request, year):
    return get_object_or_404(Season, user=request.user, year=year)


def _writable(request):
    require_ready(request.user)
    require_can_write(request.user)


def _outcome(ring, outcome):
    text = services.outcome_message(ring, outcome)
    return {"ring": ring, "outcome": outcome, "message": str(text) if text else ""}


def _rings(value):
    """Lista JSON de anillas o texto separado por comas o líneas (como el formulario web)."""
    if isinstance(value, (list, tuple)):
        return "\n".join(str(v) for v in value[:40])
    return str(value or "")


# ---------------------------------------------------------------- temporadas
@endpoint(("GET", "POST"), login=True)
def seasons(request):
    if request.method == "POST":
        _writable(request)
        form = YearForm({"year": payload(request).get("year")})
        if not form.is_valid():
            raise invalid(form)
        try:
            season = services.season_for(request.user, form.cleaned_data["year"])
        except LoftError as exc:
            raise ApiError(400, "invalid", str(exc), {"year": [str(exc)]})
        return ok({"year": season.year}, status=201)
    counts = dict(LoftBird.objects.filter(user=request.user).values_list("status").annotate(n=Count("id")))
    return ok({
        "results": [s.season_summary(row) for row in seasons_summary(request.user)],
        "birds_by_status": {value: counts.get(value, 0) for value in LoftBird.Status.values},
        "deadlines": [s.region_dates(d) for d in deadlines.for_dashboard(request.user)],
    })


def _pair(pair, season):
    young = []
    for entry in pair.youngsters.all():
        late = pair.region is None or deadlines.declared_late(entry, pair.region)
        young.append({**s.season_bird(entry), "declared_late": late})
    return {
        "id": pair.pk, "number": pair.number,
        "sire": s.pigeon_mini(pair.sire, status=True), "dam": s.pigeon_mini(pair.dam, status=True),
        "region": pair.region.code if pair.region_id else None,
        "deadline": s.iso(pair.region.deadline(season.year)) if pair.region_id else None,
        "declared": bool(pair.declaration_id),  # cuenta para el ranking (las dos palomas son de la cuenta)
        "young": young,
    }


@endpoint(("GET",), login=True)
def season_detail(request, year):
    """tab: pairs (parejas con sus pichones) | young | all | other."""
    season = _season(request, year)
    tab = request.GET.get("tab") if request.GET.get("tab") in TABS else "pairs"
    years = list(Season.objects.filter(user=request.user).values_list("year", flat=True).order_by("year"))
    idx = years.index(season.year)
    threshold = services.complete_threshold()
    info = {
        "year": season.year, "tab": tab,
        "previous_year": years[idx - 1] if idx > 0 else None,
        "next_year": years[idx + 1] if idx + 1 < len(years) else None,
        "counts": {
            "pairs": season.pairs.count(),
            "young": season.birds.filter(category=SeasonBird.Category.YOUNG).count(),
            "all": season.birds.count(),
            "other": season.birds.filter(category=SeasonBird.Category.OTHER).count(),
        },
        "can_write": request.user.can_upload,
        "next_pair_number": services.next_pair_number(season),
        "deadlines": [s.region_dates(d) for d in deadlines.for_season(season)],
        "ring_series": [s.ring_series(r) for r in season.ring_series.all()],
        "ring_coverage": season.ring_coverage,
        "complete_threshold": threshold,
        "complete": season.is_complete(threshold),
        "pending_records": [str(u.public_id) for u in
                            season.uploads.filter(status=RecordUpload.Status.READ).order_by("-created_at")[:5]],
    }
    if tab == "pairs":
        pairs = (season.pairs.select_related("sire", "dam", "region")
                 .prefetch_related(Prefetch("youngsters", queryset=SeasonBird.objects.select_related("pigeon", "season")
                                            .order_by("pigeon__ring"))).order_by("number"))
        return ok(paginate(request, pairs, lambda p: _pair(p, season), size=40, extra=info))
    birds = season.birds.select_related("pigeon", "pair")
    if tab == "young":
        birds = birds.filter(category=SeasonBird.Category.YOUNG).order_by("pair__number", "pigeon__ring")
    elif tab == "other":
        birds = birds.filter(category=SeasonBird.Category.OTHER).order_by("pigeon__ring")
    else:
        birds = birds.order_by("category", "pigeon__ring")
    body = paginate(request, birds, lambda e: e, size=60, extra=info)
    entries = body["results"]
    status = dict(LoftBird.objects.filter(user=request.user, pigeon__in=[e.pigeon_id for e in entries])
                  .values_list("pigeon_id", "status"))
    body["results"] = [s.season_bird(e, status.get(e.pigeon_id, LoftBird.Status.ACTIVE)) for e in entries]
    return ok(body)


@endpoint(("POST",), login=True)
def add_bird(request, year):
    season = _season(request, year)
    _writable(request)
    data = payload(request)
    form = BirdForm({"ring": data.get("ring", ""), "name": data.get("name", ""), "sex": data.get("sex", ""),
                     "category": data.get("category") or SeasonBird.Category.LOFT, "attest": as_bool(data.get("attest"))})
    if not form.is_valid():
        raise invalid(form)
    clean = form.cleaned_data
    try:
        entry, outcome = services.add_bird(season, clean["ring"], category=clean["category"], name=clean["name"],
                                           sex=clean["sex"])
    except LoftError as exc:
        raise ApiError(400, "invalid", str(exc), {"ring": [str(exc)]})
    return ok({**s.season_bird(entry), "result": _outcome(entry.pigeon.ring, outcome)}, status=201)


@endpoint(("DELETE",), login=True)
def remove_bird(request, year, pk):
    season = _season(request, year)
    entry = get_object_or_404(SeasonBird.objects.select_related("pigeon", "pair__declaration"), season=season, pk=pk)
    try:
        services.remove_entry(entry)
    except LoftError as exc:
        raise ApiError(409, "cannot_remove", str(exc))
    return ok({"removed": True})


@endpoint(("POST",), login=True)
def add_pair(request, year):
    season = _season(request, year)
    _writable(request)
    data = payload(request)
    form = PairForm({"number": data.get("number") or services.next_pair_number(season), "sire": data.get("sire", ""),
                     "dam": data.get("dam", ""), "region": data.get("region") or "", "attest": as_bool(data.get("attest"))})
    if not form.is_valid():
        raise invalid(form)
    clean = form.cleaned_data
    try:
        pair, outcomes = services.add_pair(season, clean["number"], clean["sire"], clean["dam"],
                                           region=clean.get("region") or None)
    except LoftError as exc:
        raise ApiError(400, "invalid", str(exc), {"non_field": [str(exc)]})
    pair = Pair.objects.select_related("sire", "dam", "region").get(pk=pair.pk)
    return ok({**_pair(pair, season), "results": [_outcome(pair.sire.ring, outcomes["sire"]),
                                                 _outcome(pair.dam.ring, outcomes["dam"])]}, status=201)


@endpoint(("DELETE",), login=True)
def remove_pair(request, year, pk):
    season = _season(request, year)
    pair = get_object_or_404(Pair, season=season, pk=pk)
    services.remove_pair(pair)
    return ok({"removed": True})


@endpoint(("POST",), login=True)
def add_young(request, year, pk):
    season = _season(request, year)
    pair = get_object_or_404(Pair.objects.select_related("sire", "dam", "declaration", "region"), season=season, pk=pk)
    _writable(request)
    data = payload(request)
    form = YoungForm({"rings": _rings(data.get("rings")), "attest": as_bool(data.get("attest"))})
    if not form.is_valid():
        raise invalid(form)
    added, errors = [], []
    for ring in form.cleaned_data["rings"]:
        try:
            entry, outcome = services.add_youngster(pair, ring)
        except LoftError as exc:
            errors.append({"ring": ring, "detail": str(exc)})
        else:
            added.append(_outcome(entry.pigeon.ring, outcome))
    return ok({"added": added, "errors": errors}, status=201 if added else 400)


@endpoint(("POST",), login=True)
def add_series(request, year):
    season = _season(request, year)
    _writable(request)
    data = payload(request)
    form = RingSeriesForm({"prefix": data.get("prefix", ""), "first": data.get("first"), "last": data.get("last"),
                           "attest": as_bool(data.get("attest"))})
    if not form.is_valid():
        raise invalid(form)
    clean = form.cleaned_data
    try:
        series = services.add_ring_series(season, clean["prefix"], clean["first"], clean["last"])
    except LoftError as exc:
        raise ApiError(400, "invalid", str(exc), {"non_field": [str(exc)]})
    return ok(s.ring_series(series), status=201)


@endpoint(("DELETE",), login=True)
def remove_series(request, year, pk):
    season = _season(request, year)
    series = get_object_or_404(RingSeries, season=season, pk=pk)
    require_can_write(request.user)
    services.remove_ring_series(series)
    return ok({"removed": True})


@endpoint(("GET",), login=True)
def history(request):
    """Todas las palomas que son o fueron de la cuenta (mismo buscador que la web) con su situación.
    q busca por anilla (escrita de cualquier forma), nombre o palomar; situation filtra por situación."""
    params = {"mias": "1", "q": (request.GET.get("q") or "")[:80], "sit": request.GET.get("situation") or "",
              "orden": "ring"}
    qs, _active, _sort = search(params, user=request.user)
    body = paginate(request, qs, lambda p: p, size=50)
    pigeons = body["results"]
    records = {r.pigeon_id: r for r in LoftBird.objects.filter(user=request.user, pigeon__in=[p.pk for p in pigeons])}
    body["results"] = [{**s.pigeon_mini(p, status=True), "loft_status": records[p.pk].status if p.pk in records else None,
                        "since": s.iso(records[p.pk].status_at) if p.pk in records else None,
                        "has_photo": bool(records[p.pk].photo) if p.pk in records else False} for p in pigeons]
    return ok(body)


# ---------------------------------------------------------------- fotos de registros
def _record(request, public_id):
    upload = get_object_or_404(RecordUpload.objects.select_related("season"), public_id=public_id)
    if upload.user_id != request.user.pk:
        raise Http404
    return upload


def _record_data(upload):
    from loft.processing import outcome_of

    outcome = outcome_of(upload)
    body = {
        "id": str(upload.public_id), "year": upload.season.year, "status": upload.status,
        "outcome": outcome, "problem": upload.problem or None,
        "problem_tip": str(PROBLEM_TIPS.get(upload.problem, "")) if upload.problem else "",
        "created_at": s.iso(upload.created_at),
        "slow": (upload.status == RecordUpload.Status.QUEUED
                 and (timezone.now() - upload.created_at).total_seconds() > settings.AI_QUEUE_SLOW_SECONDS),
        "has_photo": bool(upload.photo),
        "data": None,
    }
    if upload.status == RecordUpload.Status.READ:
        data = upload.data or {}
        # Lo que la IA no vio claro llega vacío: nada se inventa. El criador lo completa o lo deja en blanco.
        body["data"] = {
            "pairs": [{"number": int(p["no"]) if str(p.get("no") or "").isdigit() else None,
                       "sire": p.get("sire", ""), "dam": p.get("dam", ""), "young": list(p.get("young", []))}
                      for p in data.get("pairs", [])],
            "birds": [{"ring": b.get("ring", ""), "name": b.get("name", ""), "sex": b.get("sex", ""),
                       "category": SeasonBird.Category.LOFT} for b in data.get("birds", [])],
        }
    return body


@endpoint(("POST",), login=True)
def record_upload(request, year):
    """multipart con «photo». Responde 202 si queda en cola (consultar GET /loft/records/<id>/ cada pocos segundos)."""
    season = _season(request, year)
    _writable(request)
    if services.ai_reads_left(request.user) <= 0:
        raise ApiError(429, "ai_limit", _("Llegaste al límite de lecturas con IA de hoy. Puedes añadir las palomas a mano."))
    photo = request.FILES.get("photo")
    if not photo:
        raise ApiError(400, "invalid", _("Sube una foto."), {"photo": [_("Sube una foto.")]})
    try:
        jpeg = images.prepare(photo)
    except images.ImageError as exc:
        raise ApiError(400, "bad_image", str(exc), {"photo": [str(exc)]})
    upload = RecordUpload(user=request.user, season=season)
    problem = quality.check(jpeg)  # rápido y sin IA
    if problem:
        upload.status, upload.problem, upload.checked_by = RecordUpload.Status.REJECTED, problem, "local"
        upload.save()
        return ok(_record_data(upload), status=422)
    upload.photo.save("registro.jpg", ContentFile(jpeg), save=False)
    upload.ai_used, upload.status = True, RecordUpload.Status.QUEUED
    upload.save()
    if settings.AI_BACKGROUND:
        return ok(_record_data(upload), status=202)
    from loft.processing import process

    process(upload)
    upload.refresh_from_db()
    body = _record_data(upload)
    if body["outcome"] == "blocked":
        request.user.refresh_from_db()
        require_can_write(request.user)
    return ok(body, status=201 if upload.status == RecordUpload.Status.READ else 422)


@endpoint(("GET",), login=True)
def record_detail(request, public_id):
    return ok(_record_data(_record(request, public_id)))


@endpoint(("GET",), login=True)
def record_photo(request, public_id):
    upload = _record(request, public_id)
    if not upload.photo:
        raise Http404
    response = FileResponse(upload.photo.open("rb"), content_type="image/jpeg")
    response["X-Robots-Tag"] = "noindex"
    return response


def _formset_data(prefix, rows, fields):
    data = {f"{prefix}-TOTAL_FORMS": str(len(rows)), f"{prefix}-INITIAL_FORMS": "0",
            f"{prefix}-MIN_NUM_FORMS": "0", f"{prefix}-MAX_NUM_FORMS": "1000"}
    for i, row in enumerate(rows):
        for field in fields:
            value = row.get(field)
            if field == "young":
                value = _rings(value)
            if field == "skip":
                value = "on" if as_bool(value) else ""
            data[f"{prefix}-{i}-{field}"] = "" if value is None else str(value)
    return data


@endpoint(("POST",), login=True)
def record_confirm(request, public_id):
    """Guarda todo o nada: {pairs: [{number, sire, dam, young: []}], birds: [{ring, name, sex, category}], attest: true}."""
    upload = _record(request, public_id)
    if upload.status != RecordUpload.Status.READ:
        raise ApiError(409, "not_ready", _("Esta foto no está lista para confirmar."), extra={"status": upload.status})
    _writable(request)
    data = payload(request)
    pairs = data.get("pairs") or []
    birds = data.get("birds") or []
    if not isinstance(pairs, list) or not isinstance(birds, list):
        raise ApiError(400, "invalid", _("Revisa los datos."))
    if not as_bool(data.get("attest")):
        message = _("Marca la casilla: comprueba cada dato con la foto antes de guardar.")
        raise ApiError(400, "invalid", message, {"attest": [message]})
    pair_fs = PairRowFormSet(_formset_data("pairs", pairs[:80], ("number", "sire", "dam", "young", "skip")),
                             prefix="pairs")
    bird_fs = BirdRowFormSet(_formset_data("birds", birds[:220], ("ring", "name", "sex", "category", "skip")),
                             prefix="birds")
    if not pair_fs.is_valid() or not bird_fs.is_valid():
        fields = {}
        for name, formset in (("pairs", pair_fs), ("birds", bird_fs)):
            for i, form in enumerate(formset.forms):
                for field, errors in form.errors.items():
                    fields[f"{name}.{i}.{field}"] = [str(e) for e in errors]
        first = next(iter(fields.values()), [_("Revisa los datos.")])[0]
        raise ApiError(400, "invalid", first, fields)
    pair_rows = [f.cleaned_data for f in pair_fs if f.cleaned_data and not f.cleaned_data.get("skip") and not f.is_blank()]
    bird_rows = [f.cleaned_data for f in bird_fs if f.cleaned_data and not f.cleaned_data.get("skip") and not f.is_blank()]
    if not pair_rows and not bird_rows:
        raise ApiError(400, "empty", _("No hay nada que guardar: rellena al menos una fila o descarta la foto."))
    region = str(data.get("region") or "").strip().lower()[:20]
    if region and not Region.available().filter(code=region).exists():
        message = _("Elige una región disponible para esta pareja.")
        raise ApiError(400, "invalid", message, {"region": [message]})
    errors, summary, notices = apply_rows(upload.season, pair_rows, bird_rows, region=region)
    if errors:
        raise ApiError(400, "not_saved", errors[0], extra={"errors": errors})
    upload.status, upload.attested_at = RecordUpload.Status.SAVED, timezone.now()
    upload.save(update_fields=["status", "attested_at"])
    return ok({"saved": {"pairs": summary["pairs"], "young": summary["young"], "birds": summary["birds"]},
               "notices": [str(n) for n in notices[:10]]})


@endpoint(("POST",), login=True)
def record_discard(request, public_id):
    upload = _record(request, public_id)
    if upload.status in (RecordUpload.Status.READ, RecordUpload.Status.QUEUED):
        RecordUpload.objects.filter(pk=upload.pk, status=upload.status).update(status=RecordUpload.Status.DISCARDED)
    return ok({"discarded": True})
