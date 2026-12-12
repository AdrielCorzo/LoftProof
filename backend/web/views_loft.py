"""Palomar por años: años, parejas numeradas con sus pichones, palomas, otras, fotos de registros y notas."""
from collections import Counter

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.files.base import ContentFile
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from core import security
from loft import deadlines, quality, services
from loft.models import LoftBird, Pair, RecordUpload, RingSeries, Season, SeasonBird
from loft.services import LoftError
from pedigrees import images
from pigeons.models import Pigeon

from .forms_loft import (BirdForm, BirdRowFormSet, NoteForm, PairForm, PairRowFormSet, RecordConfirmForm,
                         RecordPhotoForm, RingSeriesForm, YearForm, YoungForm)
from .views import _blocked_reason, _safe_next, policies_accepted

TABS = ("parejas", "pichones", "todas", "otras")
PROBLEM_TIPS = {
    "small": gettext_lazy("La foto es muy pequeña. Hazla con la cámara del teléfono, no una captura reducida."),
    "dark": gettext_lazy("La foto está oscura. Busca buena luz, sin sombras sobre la hoja."),
    "blurry": gettext_lazy("La foto está borrosa o movida. Apoya los codos, enfoca tocando la pantalla y repite."),
    "glare": gettext_lazy("Hay reflejos que tapan las anillas. Inclina un poco el teléfono o apaga el flash."),
    "cut": gettext_lazy("Falta parte de la hoja. Encuadra la hoja entera, recta y de cerca."),
    "not_records": gettext_lazy("Esa foto no parece un registro de palomas. Sube una foto de tus parejas, pichones o lista de anillas."),
}


def seasons_summary(user):
    young = Count("birds", filter=Q(birds__category=SeasonBird.Category.YOUNG), distinct=True)
    other = Count("birds", filter=Q(birds__category=SeasonBird.Category.OTHER), distinct=True)
    return (Season.objects.filter(user=user)
            .annotate(n_pairs=Count("pairs", distinct=True), n_birds=Count("birds", distinct=True),
                      n_young=young, n_other=other)
            .order_by("-year"))


def _season(request, year):
    return get_object_or_404(Season, user=request.user, year=year)


def _can_write(request):
    if not request.user.can_upload:
        messages.error(request, _blocked_reason(request.user))
        return False
    return True


def _report(request, ring, outcome):
    text = services.outcome_message(ring, outcome)
    if text:
        messages.info(request, text)


# ---------------------------------------------------------------- años
@login_required
def seasons(request):
    form = YearForm(request.POST or None, initial={"year": timezone.localdate().year})
    if request.method == "POST" and form.is_valid():
        try:
            season = services.season_for(request.user, form.cleaned_data["year"])
        except LoftError as exc:
            form.add_error("year", str(exc))
        else:
            return redirect("web:season", year=season.year)
    counts = dict(LoftBird.objects.filter(user=request.user).values_list("status").annotate(n=Count("id")))
    return render(request, "web/loft_seasons.html", {
        "seasons": seasons_summary(request.user), "year_form": form, "total": sum(counts.values()),
        "statuses": [(value, label, counts.get(value, 0)) for value, label in LoftBird.Status.choices],
    })


@login_required
def season_detail(request, year, bird_form=None, pair_form=None, young_forms=None, series_form=None):
    season = _season(request, year)
    tab = request.GET.get("ver") if request.GET.get("ver") in TABS else "parejas"
    years = list(Season.objects.filter(user=request.user).values_list("year", flat=True).order_by("year"))
    idx = years.index(season.year)
    context = {
        "season": season, "tab": tab,
        "prev_year": years[idx - 1] if idx > 0 else None,
        "next_year": years[idx + 1] if idx + 1 < len(years) else None,
        "bird_form": bird_form or BirdForm(initial={"category": SeasonBird.Category.LOFT}),
        # «Emparejar» manda aquí con la pareja ya escrita (?macho=…&hembra=…).
        "pair_form": pair_form or PairForm(initial={
            "number": services.next_pair_number(season), "sire": request.GET.get("macho", "")[:40],
            "dam": request.GET.get("hembra", "")[:40], "region": _home_code(request.user)}),
        "young_forms": young_forms or {},
        "counts": {
            "parejas": season.pairs.count(),
            "pichones": season.birds.filter(category=SeasonBird.Category.YOUNG).count(),
            "todas": season.birds.count(),
            "otras": season.birds.filter(category=SeasonBird.Category.OTHER).count(),
        },
        "can_write": request.user.can_upload,
        "pending_uploads": season.uploads.filter(status=RecordUpload.Status.READ).order_by("-created_at")[:5],
        "deadlines": deadlines.for_season(season),
        "series": list(season.ring_series.all()),
        "series_form": series_form or RingSeriesForm(),
        "coverage_pct": round(season.ring_coverage * 100) if season.ring_coverage is not None else None,
        "complete_pct": round(services.complete_threshold() * 100),
        "complete": season.is_complete(services.complete_threshold()),
    }
    if tab == "parejas":
        pairs = (season.pairs.select_related("sire", "dam", "region")
                 .prefetch_related(Prefetch("youngsters", queryset=SeasonBird.objects.select_related("pigeon", "season")
                                            .order_by("pigeon__ring"))))
        context["page"] = Paginator(pairs, 40).get_page(request.GET.get("p"))
        for pair in context["page"].object_list:
            pair.young_form = context["young_forms"].get(pair.pk) or YoungForm(prefix=f"y{pair.pk}")
            pair.deadline = pair.region.deadline(season.year) if pair.region_id else None
            for young in pair.youngsters.all():
                young.late = pair.region is None or deadlines.declared_late(young, pair.region)
    else:
        birds = season.birds.select_related("pigeon", "pair")
        if tab == "pichones":
            birds = birds.filter(category=SeasonBird.Category.YOUNG).order_by("pair__number", "pigeon__ring")
        elif tab == "otras":
            birds = birds.filter(category=SeasonBird.Category.OTHER).order_by("pigeon__ring")
        else:
            birds = birds.order_by("category", "pigeon__ring")
        context["page"] = Paginator(birds, 60).get_page(request.GET.get("p"))
        status = dict(LoftBird.objects.filter(user=request.user, pigeon__in=[b.pigeon_id for b in context["page"].object_list])
                      .values_list("pigeon_id", "status"))
        for bird in context["page"].object_list:
            bird.loft_status = status.get(bird.pigeon_id, "active")
            bird.loft_status_label = LoftBird.Status(bird.loft_status).label
    status = 400 if any(f is not None and f.errors for f in (bird_form, pair_form, series_form)) or young_forms else 200
    return render(request, "web/loft_season.html", context, status=status)


@login_required
@policies_accepted
@require_POST
def season_add_bird(request, year):
    season = _season(request, year)
    form = BirdForm(request.POST)
    if not _can_write(request) or not form.is_valid():
        return season_detail(request, year, bird_form=form)
    data = form.cleaned_data
    try:
        entry, outcome = services.add_bird(season, data["ring"], category=data["category"], name=data["name"],
                                           sex=data["sex"])
    except LoftError as exc:
        form.add_error("ring", str(exc))
        return season_detail(request, year, bird_form=form)
    messages.success(request, _("%(r)s añadida a %(y)s.") % {"r": entry.pigeon.ring, "y": season.year})
    _report(request, entry.pigeon.ring, outcome)
    tab = "otras" if entry.category == SeasonBird.Category.OTHER else "todas"
    return redirect(f"{reverse('web:season', args=[season.year])}?ver={tab}")


@login_required
@policies_accepted
@require_POST
def season_add_pair(request, year):
    season = _season(request, year)
    form = PairForm(request.POST)
    if not _can_write(request) or not form.is_valid():
        return season_detail(request, year, pair_form=form)
    data = form.cleaned_data
    try:
        pair, outcomes = services.add_pair(season, data["number"], data["sire"], data["dam"],
                                           region=data.get("region") or None)
    except LoftError as exc:
        form.add_error(None, str(exc))
        return season_detail(request, year, pair_form=form)
    messages.success(request, _("Pareja %(n)s guardada.") % {"n": pair.number})
    _report(request, pair.sire.ring, outcomes["sire"])
    _report(request, pair.dam.ring, outcomes["dam"])
    if not pair.declaration_id:
        messages.info(request, _("Esta pareja queda en tu palomar privado. Cuenta como declaración de pichones "
                                 "cuando las dos palomas figuran a tu nombre."))
    return redirect(f"{reverse('web:season', args=[season.year])}#pareja-{pair.number}")


@login_required
@policies_accepted
@require_POST
def season_add_series(request, year):
    season = _season(request, year)
    form = RingSeriesForm(request.POST)
    if not _can_write(request) or not form.is_valid():
        return season_detail(request, year, series_form=form)
    data = form.cleaned_data
    try:
        series = services.add_ring_series(season, data["prefix"], data["first"], data["last"])
    except LoftError as exc:
        form.add_error(None, str(exc))
        return season_detail(request, year, series_form=form)
    messages.success(request, _("Serie %(s)s guardada.") % {"s": str(series)})
    return redirect(f"{reverse('web:season', args=[season.year])}#anillas")


@login_required
@require_POST
def season_remove_series(request, year, pk):
    season = _season(request, year)
    series = get_object_or_404(RingSeries, season=season, pk=pk)
    if _can_write(request):
        services.remove_ring_series(series)
        messages.success(request, _("Serie borrada."))
    return redirect(f"{reverse('web:season', args=[season.year])}#anillas")


@login_required
@policies_accepted
@require_POST
def pair_add_young(request, year, pk):
    season = _season(request, year)
    pair = get_object_or_404(Pair.objects.select_related("sire", "dam", "declaration"), season=season, pk=pk)
    form = YoungForm(request.POST, prefix=f"y{pair.pk}")
    if not _can_write(request) or not form.is_valid():
        return season_detail(request, year, young_forms={pair.pk: form})
    added, errors = [], []
    for ring in form.cleaned_data["rings"]:
        try:
            entry, outcome = services.add_youngster(pair, ring)
        except LoftError as exc:
            errors.append(str(exc))
        else:
            added.append(entry.pigeon.ring)
            _report(request, entry.pigeon.ring, outcome)
    if added:
        messages.success(request, _("Pichones añadidos a la pareja %(n)s: %(r)s") % {"n": pair.number, "r": ", ".join(added)})
    for error in errors:
        messages.error(request, error)
    return redirect(f"{reverse('web:season', args=[season.year])}#pareja-{pair.number}")


@login_required
@require_POST
def pair_remove(request, year, pk):
    season = _season(request, year)
    pair = get_object_or_404(Pair, season=season, pk=pk)
    number = pair.number
    services.remove_pair(pair)
    messages.success(request, _("Pareja %(n)s borrada. Sus pichones siguen en %(y)s.") % {"n": number, "y": season.year})
    return redirect("web:season", year=season.year)


@login_required
@require_POST
def season_remove_bird(request, year, pk):
    season = _season(request, year)
    entry = get_object_or_404(SeasonBird.objects.select_related("pigeon", "pair__declaration"), season=season, pk=pk)
    try:
        services.remove_entry(entry)
    except LoftError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, _("%(r)s quitada de %(y)s. Sigue en tu lista de palomas.") % {
            "r": entry.pigeon.ring, "y": season.year})
    return redirect(_safe_next(request, reverse("web:season", args=[season.year])))


# ---------------------------------------------------------------- fotos de registros
def _record_upload_for(request, public_id):
    upload = get_object_or_404(RecordUpload.objects.select_related("season"), public_id=public_id)
    if upload.user_id != request.user.pk and not request.user.is_staff:
        raise Http404
    return upload


@login_required
@policies_accepted
def record_upload(request, year):
    season = _season(request, year)
    blocked = _blocked_reason(request.user)
    reads_left = services.ai_reads_left(request.user)
    form = RecordPhotoForm(request.POST or None, request.FILES or None)
    problem = ""
    if request.method == "POST" and not blocked:
        if reads_left <= 0:
            messages.error(request, _("Llegaste al límite de lecturas con IA de hoy. Puedes añadir las palomas a mano."))
        elif form.is_valid():
            try:
                jpeg = images.prepare(form.cleaned_data["photo"])
            except images.ImageError as exc:
                form.add_error("photo", str(exc))
            else:
                upload = RecordUpload(user=request.user, season=season)
                problem = quality.check(jpeg)  # rápido y sin IA: la respuesta es inmediata
                if problem:
                    upload.status, upload.problem, upload.checked_by = RecordUpload.Status.REJECTED, problem, "local"
                    upload.save()
                else:
                    upload.photo.save("registro.jpg", ContentFile(jpeg), save=False)
                    upload.ai_used, upload.status = True, RecordUpload.Status.QUEUED
                    upload.save()
                    if settings.AI_BACKGROUND:
                        return redirect("web:record_wait", public_id=upload.public_id)
                    from loft.processing import process

                    process(upload)
                    response = _after_record_read(request, upload)
                    if response is not None:
                        return response
                    problem = upload.problem
                reads_left = services.ai_reads_left(request.user)
    return render(request, "web/loft_upload.html", {
        "season": season, "form": form, "blocked": blocked, "reads_left": reads_left,
        "problem": problem, "problem_tip": PROBLEM_TIPS.get(problem, ""),
    }, status=422 if problem else 200)


def _after_record_read(request, upload):
    """Siguiente pantalla tras leer una foto de registros. None = volver a pedir otra foto."""
    from loft.processing import outcome_of

    outcome = outcome_of(upload)
    if outcome == "read":
        messages.success(request, _("Foto leída. Compara cada dato con la foto, rellena lo que quedó en blanco y confirma."))
        return redirect("web:record_review", public_id=upload.public_id)
    if outcome == "manual":
        messages.warning(request, _("No se pudo leer la foto ahora. Añade las palomas a mano o prueba más tarde."))
        return redirect("web:season", year=upload.season.year)
    if outcome == "blocked":
        request.user.refresh_from_db()
        messages.error(request, _blocked_reason(request.user))
        return redirect("web:season", year=upload.season.year)
    return None


@login_required
def record_wait(request, public_id):
    upload = _record_upload_for(request, public_id)
    if upload.status != RecordUpload.Status.QUEUED:
        response = _after_record_read(request, upload)
        if response is not None:
            return response
        messages.warning(request, PROBLEM_TIPS.get(upload.problem, PROBLEM_TIPS["blurry"]))
        return redirect("web:record_upload", year=upload.season.year)
    if request.method == "POST":
        RecordUpload.objects.filter(pk=upload.pk, status=RecordUpload.Status.QUEUED).update(
            status=RecordUpload.Status.DISCARDED)
        return redirect("web:season", year=upload.season.year)
    slow = (timezone.now() - upload.created_at).total_seconds() > settings.AI_QUEUE_SLOW_SECONDS
    return render(request, "web/reading.html", {"slow": slow, "kind": "record", "upload": upload})


def _rows_initial(upload):
    data = upload.data or {}
    pairs = [{"number": int(p["no"]) if str(p.get("no") or "").isdigit() else None, "sire": p.get("sire", ""),
              "dam": p.get("dam", ""), "young": ", ".join(p.get("young", []))} for p in data.get("pairs", [])]
    birds = [{"ring": b.get("ring", ""), "name": b.get("name", ""), "sex": b.get("sex", ""),
              "category": SeasonBird.Category.LOFT} for b in data.get("birds", [])]
    return pairs, birds


class _Rollback(Exception):
    pass


def _home_code(user):
    region = deadlines.home_region(user)
    return region.code if region else ""


def apply_rows(season, pair_rows, bird_rows, region=None):
    """Guarda todo o nada. Devuelve (errores, resumen, avisos). region: la de las parejas (código); sin ella,
    la habitual del criador."""
    errors, summary, notices = [], Counter(), []
    try:
        with transaction.atomic():
            for index, row in enumerate(pair_rows, start=1):
                label = _("Pareja %(n)s") % {"n": row.get("number") or f"#{index}"}
                try:
                    with transaction.atomic():
                        pair, outcomes = services.add_pair(season, row.get("number"), row["sire"], row["dam"],
                                                           region=region or None)
                        summary["pairs"] += 1
                        notices += [services.outcome_message(r, o) for r, o in
                                    ((pair.sire.ring, outcomes["sire"]), (pair.dam.ring, outcomes["dam"]))]
                        for ring in row.get("young_list", []):
                            _entry, outcome = services.add_youngster(pair, ring)
                            summary["young"] += 1
                            notices.append(services.outcome_message(ring, outcome))
                except LoftError as exc:
                    errors.append(f"{label}: {exc}")
            for row in bird_rows:
                try:
                    with transaction.atomic():
                        _entry, outcome = services.add_bird(season, row["ring"], category=row["category"],
                                                            name=row.get("name", ""), sex=row.get("sex", ""))
                        summary["birds"] += 1
                        notices.append(services.outcome_message(row["ring"], outcome))
                except LoftError as exc:
                    errors.append(f"{row['ring']}: {exc}")
            if errors:
                raise _Rollback
    except _Rollback:
        summary.clear()
    return errors, summary, [n for n in dict.fromkeys(notices) if n]


@login_required
@policies_accepted
def record_review(request, public_id):
    upload = _record_upload_for(request, public_id)
    season = upload.season
    if upload.status == RecordUpload.Status.QUEUED:
        return redirect("web:record_wait", public_id=upload.public_id)
    if upload.status != RecordUpload.Status.READ:
        return redirect("web:season", year=season.year)
    pairs_initial, birds_initial = _rows_initial(upload)
    post = request.POST if request.method == "POST" else None
    pair_fs = PairRowFormSet(post, prefix="pairs", initial=pairs_initial)
    bird_fs = BirdRowFormSet(post, prefix="birds", initial=birds_initial)
    confirm = RecordConfirmForm(post, initial={"region": _home_code(request.user)})
    apply_errors = []
    if post is not None and _can_write(request) and pair_fs.is_valid() and bird_fs.is_valid() and confirm.is_valid():
        pair_rows = [f.cleaned_data for f in pair_fs if f.cleaned_data and not f.cleaned_data.get("skip") and not f.is_blank()]
        bird_rows = [f.cleaned_data for f in bird_fs if f.cleaned_data and not f.cleaned_data.get("skip") and not f.is_blank()]
        if not pair_rows and not bird_rows:
            apply_errors = [_("No hay nada que guardar: rellena al menos una fila o descarta la foto.")]
        else:
            apply_errors, summary, notices = apply_rows(season, pair_rows, bird_rows,
                                                        region=confirm.cleaned_data.get("region"))
            if not apply_errors:
                upload.status, upload.attested_at = RecordUpload.Status.SAVED, timezone.now()
                upload.save(update_fields=["status", "attested_at"])
                messages.success(request, _("Guardado en %(y)s: %(p)s parejas, %(j)s pichones y %(b)s palomas.") % {
                    "y": season.year, "p": summary["pairs"], "j": summary["young"], "b": summary["birds"]})
                for notice in notices[:10]:
                    messages.info(request, notice)
                return redirect("web:season", year=season.year)
    return render(request, "web/loft_review.html", {
        "upload": upload, "season": season, "pair_fs": pair_fs, "bird_fs": bird_fs, "confirm": confirm,
        "apply_errors": apply_errors, "blocked": not request.user.can_upload,
    }, status=400 if post is not None else 200)


@login_required
def record_photo(request, public_id):
    upload = _record_upload_for(request, public_id)
    if not upload.photo:
        raise Http404
    response = FileResponse(upload.photo.open("rb"), content_type="image/jpeg")
    response["Cache-Control"] = "private, max-age=600"
    response["X-Robots-Tag"] = "noindex"
    return response


@login_required
@require_POST
def record_discard(request, public_id):
    upload = _record_upload_for(request, public_id)
    if upload.status == RecordUpload.Status.READ:
        upload.status = RecordUpload.Status.DISCARDED
        upload.save(update_fields=["status"])
    return redirect("web:season", year=upload.season.year)


# ---------------------------------------------------------------- notas privadas
@login_required
@require_POST
def pigeon_note(request, ring):
    pigeon = get_object_or_404(Pigeon, ring=ring.upper())
    form = NoteForm(request.POST)
    fallback = f"{reverse('web:search')}?{urlencode({'mias': '1', 'sel': pigeon.ring})}#ficha"
    if form.is_valid():
        data = form.cleaned_data
        try:
            services.add_note(request.user, pigeon, data["category"], data["body"], data["happened_on"])
        except LoftError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, _("Nota guardada. Solo la ves tú."))
    else:
        messages.error(request, _("Revisa la nota: falta la categoría o la fecha no es válida."))
    return redirect(_safe_next(request, fallback))


@login_required
@require_POST
def pigeon_back_in_loft(request, ring):
    pigeon = get_object_or_404(Pigeon, ring=ring.upper())
    services.set_active(request.user, pigeon)
    return redirect(_safe_next(request, f"{reverse('web:search')}?{urlencode({'mias': '1', 'sel': pigeon.ring})}#ficha"))



@login_required
@policies_accepted
@require_POST
def pigeon_edit(request, ring):
    from .forms_loft import EditPigeonForm

    pigeon = get_object_or_404(Pigeon, ring=ring.upper())
    form = EditPigeonForm(request.POST)
    fallback = reverse("web:pigeon", args=[pigeon.ring])
    if not _can_write(request):
        return redirect(_safe_next(request, fallback))
    if form.is_valid():
        try:
            changed = services.edit_pigeon(request.user, pigeon, name=form.cleaned_data["name"],
                                           sex=form.cleaned_data["sex"])
        except LoftError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, _("Datos corregidos.") if changed else _("No había nada que cambiar."))
    return redirect(_safe_next(request, fallback))


# ---------------------------------------------------------------- exportar
class _Echo:
    def write(self, value):
        return value


def _csv_response(filename, header, rows):
    import csv

    from django.http import StreamingHttpResponse

    writer = csv.writer(_Echo())

    def stream():
        yield "﻿"  # para que Excel lea bien las tildes
        yield writer.writerow(header)
        for row in rows:
            yield writer.writerow([services.csv_cell(v) for v in row])

    response = StreamingHttpResponse(stream(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Cache-Control"] = "private, no-store"
    return response


def _sex(value):
    return {"M": _("Macho"), "H": _("Hembra")}.get(value, "")


@login_required
def season_export(request, year):
    season = _season(request, year)
    status = dict(LoftBird.objects.filter(user=request.user).values_list("pigeon_id", "status"))
    labels = dict(LoftBird.Status.choices)
    roles = {}
    for number, sire_id, dam_id in season.pairs.values_list("number", "sire_id", "dam_id"):
        roles.setdefault(sire_id, []).append((number, _("Macho")))
        roles.setdefault(dam_id, []).append((number, _("Hembra")))
    entries = (season.birds.select_related("pigeon__sire", "pigeon__dam", "pair")
               .order_by("category", "pair__number", "pigeon__ring"))

    def rows():
        for e in entries.iterator(chunk_size=1000):
            p = e.pigeon
            if e.pair_id:
                pair_numbers, role = str(e.pair.number), _("Pichón")
            else:
                mine = roles.get(p.pk, [])
                pair_numbers = " ".join(str(n) for n, _r in mine)
                role = mine[0][1] if mine else ""
            yield [season.year, e.get_category_display(), pair_numbers, role, p.ring, p.name, _sex(p.sex),
                   p.year or "", round(p.score, 1) if p.scored else "", p.get_link_status_display(),
                   labels.get(status.get(p.pk, "active"), ""), p.sire.ring if p.sire else "",
                   p.dam.ring if p.dam else ""]

    header = [_("Año del palomar"), _("Apartado"), _("Pareja"), _("Papel en la pareja"), _("Anilla"), _("Nombre"),
              _("Sexo"), _("Año"), _("Puntuación"), _("Estado del vínculo"), _("Situación"), _("Padre"), _("Madre")]
    return _csv_response(f"loftproof-{season.year}.csv", header, rows())


@login_required
def loft_export(request):
    records = (LoftBird.objects.filter(user=request.user).select_related("pigeon__sire", "pigeon__dam")
               .order_by("pigeon__ring"))
    years = {}
    for pid, year in SeasonBird.objects.filter(season__user=request.user).values_list("pigeon_id", "season__year"):
        years.setdefault(pid, []).append(year)

    def rows():
        for r in records.iterator(chunk_size=1000):
            p = r.pigeon
            yield [p.ring, p.name, _sex(p.sex), p.year or "", r.get_status_display(),
                   r.status_at.isoformat() if r.status_at else "", round(p.score, 1) if p.scored else "", p.get_link_status_display(),
                   p.sire.ring if p.sire else "", p.dam.ring if p.dam else "",
                   " ".join(str(y) for y in sorted(set(years.get(p.pk, []))))]

    header = [_("Anilla"), _("Nombre"), _("Sexo"), _("Año"), _("Situación"), _("Desde"), _("Puntuación"),
              _("Estado del vínculo"), _("Padre"), _("Madre"), _("Años en mi palomar")]
    return _csv_response("loftproof-mis-palomas.csv", header, rows())
