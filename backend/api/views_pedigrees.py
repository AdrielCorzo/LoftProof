"""Subir un pedigrí: foto (o a mano) → lectura con IA → revisión del criador → verificación → elegir qué palomas
tiene en su palomar → guardar. Mismas reglas que la web: límite diario de IA, fotos que no son pedigríes,
cuentas en revisión y anillas registradas por otros palomares."""
from django.conf import settings
from django.core.files.base import ContentFile
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.translation import gettext as _

from loft.services import ai_reads_left
from pedigrees import images
from pedigrees.messages import position_label
from pedigrees.models import POSITIONS, PedigreeUpload
from pedigrees.services import SaveError, save_upload
from web.forms import ReviewForm
from web.views import _loft_choices, review_upload, verification_rows

from . import serializers as s
from .http import ApiError, as_bool, endpoint, invalid, ok, paginate, payload, require_can_write, require_ready

LOW_CONFIDENCE = 0.8


def _upload(request, public_id):
    upload = get_object_or_404(PedigreeUpload.objects.select_related("user", "saved_pigeon"), public_id=public_id)
    if upload.user_id != request.user.pk:
        raise Http404
    return upload


def _node(pos, node):
    conf = float(node.get("conf", 1))
    return {"position": pos, "label": str(position_label(pos)), "ring": node.get("text") or node.get("ring", ""),
            "name": node.get("name", ""), "confidence": conf, "doubtful": bool(node.get("ring")) and conf < LOW_CONFIDENCE}


def _upload_data(request, upload):
    from pedigrees.processing import outcome_of

    root = upload.root or {}
    body = {
        "id": str(upload.public_id),
        "status": upload.status,
        "outcome": outcome_of(upload),  # queued | read | manual | not_pedigree | blocked
        "created_at": s.iso(upload.created_at),
        "slow": (upload.status == PedigreeUpload.Status.QUEUED
                 and (timezone.now() - upload.created_at).total_seconds() > settings.AI_QUEUE_SLOW_SECONDS),
        "has_photo": bool(upload.photo),
        "ai_failed": bool(upload.ai_error) and upload.status != PedigreeUpload.Status.QUEUED,
        "root": {"ring": root.get("text") or root.get("ring", ""), "name": root.get("name", ""),
                 "sex": root.get("sex", ""), "year": int(root["year"]) if str(root.get("year") or "").isdigit() else None},
        # Las 14 posiciones del árbol (S padre, D madre, SS abuelo paterno…). Lo dudoso llega marcado o vacío.
        "nodes": [_node(pos, (upload.nodes or {}).get(pos, {})) for pos in POSITIONS],
        "verification": None,
        "loft_choices": None,
        "saved_pigeon": s.pigeon_mini(upload.saved_pigeon, status=True) if upload.saved_pigeon_id else None,
    }
    if upload.status == PedigreeUpload.Status.VERIFIED:
        body["verification"] = [{**row, "label": str(row["label"]), "status_label": str(row["status_label"]),
                                 "explain": str(row["explain"]), "issues": [str(i) for i in row["issues"]],
                                 "info": [str(i) for i in row["info"]]} for row in verification_rows(upload)]
        body["has_conflicts"] = upload.has_conflicts
        # «¿Cuáles tienes en tu palomar?»: sin casilla (selectable false) las dudosas, en disputa o de otro palomar.
        body["loft_choices"] = [{"position": row["pos"], "label": str(row["label"]), "ring": row["ring"],
                                 "name": row["name"], "selectable": not row["reason"],
                                 "reason": str(row["reason"]) if row["reason"] else ""}
                                for row in _loft_choices(upload, request.user)]
    return body


@endpoint(("GET", "POST"), login=True)
def uploads(request):
    """GET: subidas sin terminar. POST: multipart con «photo», o {"manual": true} para rellenarlo a mano."""
    if request.method == "GET":
        pending = (PedigreeUpload.objects.filter(user=request.user)
                   .exclude(status__in=[PedigreeUpload.Status.SAVED, PedigreeUpload.Status.DISCARDED]))
        return ok(paginate(request, pending, lambda u: {
            "id": str(u.public_id), "status": u.status, "created_at": s.iso(u.created_at),
            "ring": (u.root or {}).get("text") or (u.root or {}).get("ring", "")}, size=20))
    require_ready(request.user, _("Activa tu cuenta con el enlace que te enviamos por email antes de subir pedigríes."))
    require_can_write(request.user)
    if as_bool(payload(request).get("manual")):
        upload = PedigreeUpload.objects.create(user=request.user)
        return ok(_upload_data(request, upload), status=201)
    if ai_reads_left(request.user) <= 0:
        raise ApiError(429, "ai_limit", _("Llegaste al límite de lecturas con IA de hoy. Puedes rellenar el pedigrí a mano."))
    photo = request.FILES.get("photo")
    if not photo:
        raise ApiError(400, "invalid", _("Sube una foto."), {"photo": [_("Sube una foto.")]})
    try:
        jpeg = images.prepare(photo)
    except images.ImageError as exc:
        raise ApiError(400, "bad_image", str(exc), {"photo": [str(exc)]})
    # ai_used = True desde ya: la lectura cuenta para el límite diario aunque espere en cola.
    upload = PedigreeUpload(user=request.user, ai_used=True, status=PedigreeUpload.Status.QUEUED)
    upload.photo.save("pedigri.jpg", ContentFile(jpeg), save=False)
    upload.save()
    if settings.AI_BACKGROUND:
        return ok(_upload_data(request, upload), status=202)
    from pedigrees.processing import process

    process(upload)
    upload.refresh_from_db()
    body = _upload_data(request, upload)
    if body["outcome"] == "blocked":
        request.user.refresh_from_db()
        require_can_write(request.user)
    if body["outcome"] == "not_pedigree":
        raise ApiError(422, "not_pedigree", _("Esa foto no parece un pedigrí de paloma. Sube una foto del pedigrí o "
                                              "rellénalo a mano. Varias fotos seguidas que no sean pedigríes pausan "
                                              "las subidas durante una hora."))
    return ok(body, status=201)


@endpoint(("GET",), login=True)
def upload_detail(request, public_id):
    return ok(_upload_data(request, _upload(request, public_id)))


@endpoint(("POST",), login=True)
def upload_manual(request, public_id):
    """Cansado de esperar a la IA: sigue a mano (el lector ya no toca esta subida)."""
    upload = _upload(request, public_id)
    PedigreeUpload.objects.filter(pk=upload.pk, status=PedigreeUpload.Status.QUEUED).update(
        status=PedigreeUpload.Status.READ, ai_error="la persona siguió a mano")
    upload.refresh_from_db()
    return ok(_upload_data(request, upload))


@endpoint(("POST",), login=True)
def upload_review(request, public_id):
    """{ring, name, sex, year, nodes: {"S": {"ring", "name"}, "D": {...}, ...}, attest: true}"""
    upload = _upload(request, public_id)
    if upload.status == PedigreeUpload.Status.QUEUED:
        raise ApiError(409, "still_reading", _("La foto todavía se está leyendo."))
    if upload.status in (PedigreeUpload.Status.SAVED, PedigreeUpload.Status.DISCARDED):
        raise ApiError(409, "closed", _("Esta subida ya está cerrada."), extra={"status": upload.status})
    require_ready(request.user)
    require_can_write(request.user)
    data = payload(request)
    nodes = data.get("nodes") or {}
    if not isinstance(nodes, dict):
        raise ApiError(400, "invalid", _("Revisa los datos."))
    form_data = {"ring": data.get("ring", ""), "name": data.get("name", ""), "sex": data.get("sex", ""),
                 "year": data.get("year") or "", "attest": as_bool(data.get("attest"))}
    for pos in POSITIONS:
        node = nodes.get(pos) or {}
        if isinstance(node, dict):
            form_data[f"ring_{pos}"] = node.get("ring", "")
            form_data[f"name_{pos}"] = node.get("name", "")
    form = ReviewForm(form_data)
    if not form.is_valid():
        raise invalid(form)
    problem = review_upload(upload, form.cleaned_data, request.user)
    if problem:
        raise ApiError(409, "ring_taken", problem, {"ring": [problem]})
    return ok(_upload_data(request, upload))


@endpoint(("POST",), login=True)
def upload_save(request, public_id):
    """{loft_positions: ["root", "S", "DD", ...]}: las que el palomero tiene en su palomar. Nada se añade al
    palomar sin elegirlo; sin la lista se añade solo la paloma principal."""
    upload = _upload(request, public_id)
    if upload.status == PedigreeUpload.Status.SAVED and upload.saved_pigeon_id:
        return ok({"pigeon": s.pigeon_mini(upload.saved_pigeon, status=True), "already_saved": True})
    if upload.status != PedigreeUpload.Status.VERIFIED:
        raise ApiError(409, "not_reviewed", _("Revisa y confirma el pedigrí antes de guardarlo."))
    require_ready(request.user)
    require_can_write(request.user)
    chosen = payload(request).get("loft_positions")
    if chosen is not None and not isinstance(chosen, list):
        raise ApiError(400, "invalid", _("Revisa los datos."))
    try:
        pigeon = save_upload(upload, loft_positions=[str(p) for p in chosen] if chosen is not None else None)
    except SaveError as exc:
        raise ApiError(409, "not_saved", str(exc))
    return ok({"pigeon": s.pigeon_mini(pigeon, status=True), "has_conflicts": upload.has_conflicts,
               "loft_added": upload.loft_added, "loft_skipped": upload.loft_skipped}, status=201)


@endpoint(("POST",), login=True)
def upload_discard(request, public_id):
    upload = _upload(request, public_id)
    if upload.status != PedigreeUpload.Status.SAVED:
        upload.status = PedigreeUpload.Status.DISCARDED
        upload.save(update_fields=["status"])
    return ok({"discarded": upload.status == PedigreeUpload.Status.DISCARDED})


@endpoint(("GET",), login=True)
def upload_photo(request, public_id):
    upload = _upload(request, public_id)
    if not upload.photo:
        raise Http404
    response = FileResponse(upload.photo.open("rb"), content_type="image/jpeg")
    response["X-Robots-Tag"] = "noindex"
    return response
