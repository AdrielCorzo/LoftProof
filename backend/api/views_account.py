"""Disputas (solo las partes implicadas), avisos, créditos con compra por Stripe y «Emparejar»."""
from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.translation import gettext as _

from credits import payments
from credits import services as credits
from credits.models import CreditTransaction, PedigreeDownload, PigeonAccess
from notify.models import Notification
from pedigrees import cases
from pedigrees.messages import describe, position_label
from pedigrees.models import Dispute
from pigeons import kinship
from web import pairing
from web.forms_loft import PairingForm

from . import serializers as s
from .http import ApiError, as_bool, endpoint, invalid, ok, paginate, payload, require_ready, throttled

# Por la API solo actúan las partes. Lo que decide LoftProof se hace en el panel de administración.
PARTY_ACTIONS = ("withdraw", "confirm_typo", "accept_declared", "no_agreement", "dna")


# ---------------------------------------------------------------- disputas
def _party_role(dispute, user):
    role = cases.role_of(dispute, user)
    return role if role in ("uploader", "notified") else None


@endpoint(("GET",), login=True)
def disputes(request):
    """Casos en los que la cuenta es parte: los que abrió al declarar y en los que la avisaron."""
    qs = (Dispute.objects.filter(Q(upload__user=request.user) | Q(notify=request.user)).distinct()
          .select_related("pigeon", "upload").order_by("-created_at"))
    status = request.GET.get("status")
    if status in Dispute.Status.values:
        qs = qs.filter(status=status)
    return ok(paginate(request, qs, lambda d: s.dispute_summary(
        d, "uploader" if d.upload.user_id == request.user.pk else "notified"), size=20))


def _case(request, pk):
    dispute = get_object_or_404(Dispute.objects.select_related("pigeon", "upload__user"), pk=pk)
    role = _party_role(dispute, request.user)
    if role is None:
        raise ApiError(404, "not_found", _("No encontrado."))
    return dispute, role


def _case_body(request, dispute, role):
    rows = []
    for m in dispute.messages.filter(staff_only=False).select_related("author"):
        if m.kind == "user":
            who = _("Tú") if m.author_id == request.user.pk else (m.author.display_name if m.author else "—")
        else:
            who = {"staff": "LoftProof", "system": _("Sistema")}.get(m.kind)
            if who is None:
                continue  # los resúmenes con IA son solo para el equipo
        rows.append({"id": m.pk, "kind": m.kind, "author": str(who), "mine": m.author_id == request.user.pk,
                     "body": m.body, "created_at": s.iso(m.created_at)})
    i_said_no = (dispute.uploader_no_agreement_at if role == "uploader" else dispute.notified_no_agreement_at)
    return {
        **s.dispute_summary(dispute, role),
        "position_label": str(position_label(dispute.position)),
        "issues": [str(describe(code, args)) for _k, code, args in dispute.issues],
        "typo_suggestion": cases.typo_suggestion(dispute),
        "parties": [dispute.upload.user.display_name] + list(dispute.notify_labels),
        "actions": [a for a in cases.allowed_actions(dispute, role) if a in PARTY_ACTIONS],
        "escalated_at": s.iso(dispute.escalated_at),
        "dna_requested_at": s.iso(dispute.dna_requested_at),
        "i_said_no_agreement": bool(i_said_no),
        "messages": rows,
    }


@endpoint(("GET",), login=True)
def dispute_detail(request, pk):
    dispute, role = _case(request, pk)
    return ok(_case_body(request, dispute, role))


def _case_throttle(request):
    from web import throttle

    ident = str(request.user.pk)
    if throttle.is_blocked("case", ident, settings.CASE_MESSAGES_PER_HOUR):
        raise ApiError(429, "rate_limited", _("Demasiados mensajes seguidos. Espera un rato."))
    throttle.hit("case", ident, 3600)


@endpoint(("POST",), login=True)
def dispute_message(request, pk):
    dispute, role = _case(request, pk)
    _case_throttle(request)
    try:
        cases.post_message(dispute, request.user, role, str(payload(request).get("body") or ""))
    except cases.CaseError as exc:
        raise ApiError(400, "invalid", str(exc), {"body": [str(exc)]})
    return ok(_case_body(request, dispute, role), status=201)


@endpoint(("POST",), login=True)
def dispute_action(request, pk):
    """{action: withdraw | confirm_typo | accept_declared | no_agreement | dna}"""
    dispute, role = _case(request, pk)
    action = str(payload(request).get("action") or "")
    if action not in PARTY_ACTIONS:
        raise ApiError(400, "invalid", _("Esa acción no está disponible en este caso."))
    _case_throttle(request)
    try:
        dispute = cases.do_action(dispute, request.user, action)
    except cases.CaseError as exc:
        raise ApiError(409, "action_not_available", str(exc))
    dispute.refresh_from_db()
    return ok(_case_body(request, dispute, role))


# ---------------------------------------------------------------- avisos
@endpoint(("GET",), login=True)
def notifications(request):
    qs = Notification.objects.filter(user=request.user)
    if as_bool(request.GET.get("unread")):
        qs = qs.filter(read_at__isnull=True)
    return ok(paginate(request, qs, s.notification, size=30, extra={
        "unread": Notification.objects.filter(user=request.user, read_at__isnull=True).count()}))


@endpoint(("POST",), login=True)
def notifications_read(request):
    """{ids: [1, 2, 3]} o {all: true}"""
    data = payload(request)
    qs = Notification.objects.filter(user=request.user, read_at__isnull=True)
    if not as_bool(data.get("all")):
        ids = data.get("ids") or []
        if not isinstance(ids, list):
            raise ApiError(400, "invalid", _("Revisa los datos."))
        qs = qs.filter(pk__in=[int(i) for i in ids[:200] if str(i).isdigit()])
    return ok({"marked": qs.update(read_at=timezone.now())})


@endpoint(("GET", "PATCH"), login=True)
def notification_preferences(request):
    if request.method == "PATCH":
        data = payload(request)
        if "marketing_opt_in" in data:
            request.user.marketing_opt_in = as_bool(data["marketing_opt_in"])
            request.user.save(update_fields=["marketing_opt_in"])
    return ok({"marketing_opt_in": request.user.marketing_opt_in})


# ---------------------------------------------------------------- créditos
@endpoint(("GET",), login=True)
def credits_view(request):
    user = request.user
    movements = CreditTransaction.objects.filter(user=user).select_related("pigeon")
    return ok(paginate(request, movements, s.credit_transaction, size=25, extra={
        "balance": credits.balance(user),
        "packs": [{"credits": n, "price_usd": n * settings.CREDIT_PRICE_CENTS / 100} for n in settings.CREDIT_PACKS],
        "card_payments": settings.STRIPE_CONFIGURED,
        "contact_email": settings.CONTACT_EMAIL,
        "prices": {"lookup": settings.CREDITS_LOOKUP, "pedigree": settings.CREDITS_PEDIGREE,
                   "lookup_days": settings.LOOKUP_ACCESS_DAYS, "redownload_days": settings.PEDIGREE_REDOWNLOAD_DAYS},
        "unlocked": [{"pigeon": s.pigeon_mini(a.pigeon, status=True), "until": s.iso(a.expires_at)} for a in
                     PigeonAccess.objects.filter(user=user, expires_at__gt=timezone.now())
                     .select_related("pigeon").order_by("-expires_at")[:30]],
        "downloads": [{"pigeon": s.pigeon_mini(d.pigeon, status=True), "code": d.code, "charged": d.charged,
                       "created_at": s.iso(d.created_at)} for d in
                      PedigreeDownload.objects.filter(user=user).select_related("pigeon")[:20]],
        "referral": {"code": user.referral_code, "credits": settings.CREDITS_REFERRAL,
                     "invited": user.referrals.count(),
                     "earned": sum(CreditTransaction.objects.filter(user=user, kind=CreditTransaction.Kind.REFERRAL)
                                   .values_list("amount", flat=True))},
    }))


@endpoint(("POST",), login=True)
def credits_checkout(request):
    """{credits: 5 | 10 | 25 | 50} → {checkout_url}. El importe lo pone el servidor; el pago se hace en Stripe.
    Al terminar, Stripe vuelve a la página de créditos de la web; los créditos los suma el aviso de Stripe."""
    require_ready(request.user, _("Activa tu cuenta con el enlace que te enviamos por email antes de usar créditos."))
    if not settings.STRIPE_CONFIGURED:
        message = _("El pago con tarjeta aún no está activo. Escríbenos a %(email)s y te añadimos los créditos.") % {
            "email": settings.CONTACT_EMAIL}
        raise ApiError(503, "payments_unavailable", message)
    try:
        amount = int(payload(request).get("credits") or 0)
    except (TypeError, ValueError):
        amount = 0
    if amount not in settings.CREDIT_PACKS:
        message = _("Elige uno de los paquetes de créditos.")
        raise ApiError(400, "invalid", message, {"credits": [message]})
    throttled(request, "credits_buy", settings.CREDIT_CHECKOUTS_PER_USER_PER_HOUR)
    try:
        url = payments.start_checkout(request, request.user, amount)
    except payments.PaymentError:
        raise ApiError(502, "payment_error", _("No pudimos abrir el pago. Prueba de nuevo en unos minutos."))
    return ok({"checkout_url": url}, status=201)


# ---------------------------------------------------------------- emparejar
@endpoint(("GET",), login=True)
def pairing_view(request):
    """?sire=&dam=: consanguinidad (COI) del pichón, antepasados comunes, perfil e historial.
    Con una sola: las candidatas del palomar con su COI. Solo palomas que la cuenta ve completas."""
    sire_ring, dam_ring = (request.GET.get("sire") or "").strip(), (request.GET.get("dam") or "").strip()
    if not sire_ring and not dam_ring:
        options = pairing.loft_options(request.user)
        return ok({"sires": [{"ring_raw": ring, "name": name} for ring, name in options["sires"]],
                   "dams": [{"ring_raw": ring, "name": name} for ring, name in options["dams"]]})
    form = PairingForm({"macho": sire_ring, "hembra": dam_ring})
    if not form.is_valid():
        raise invalid(form)
    throttled(request, "pairing", settings.PAIRINGS_PER_USER_PER_HOUR)
    birds, fields = {}, {}
    for field, api_field in (("macho", "sire"), ("hembra", "dam")):
        ring = form.cleaned_data[field]
        if not ring:
            continue
        pigeon, state = pairing.find(request.user, ring)
        if state == "missing":
            fields[api_field] = [_("No tenemos esa paloma. Añádela a tu palomar o sube su pedigrí.")]
        elif state == "locked":
            fields[api_field] = [_("No es tuya ni la tienes desbloqueada.")]
        else:
            birds[api_field] = pigeon
    if fields:
        raise ApiError(400, "invalid", next(iter(fields.values()))[0], fields)
    if len(birds) == 2:
        sire, dam, swapped, problem = pairing.arrange(birds["sire"], birds["dam"])
        if problem:
            raise ApiError(400, "invalid", str(problem))
        try:
            report = pairing.report(request.user, sire, dam)
        except kinship.TooComplex:
            raise ApiError(422, "too_complex", _("Estos pedigríes son demasiado grandes para calcularlos ahora."))
        return ok({"swapped": swapped, **_report(report)})
    api_field, focus = next(iter(birds.items()))
    as_sire = focus.sex == pairing.MALE if focus.sex else api_field == "sire"
    order = pairing.BY_COI if request.GET.get("order") == "coi" else ""
    found = pairing.candidates(request.user, focus, as_sire, order)
    return ok({
        "focus": s.pigeon_mini(found["focus"]), "as_sire": found["as_sire"], "total": found["total"],
        "shown": found["shown"], "without_sex": found["no_sex"],
        "candidates": [{"pigeon": s.pigeon_mini(r["pigeon"]), "coi": r["coi"], "band": str(r["band_label"])}
                       for r in found["rows"]],
    })


def _report(r):
    mating = r["mating"]
    history = r["history"]

    def mates(side):
        return {"mates": side["mates"], "children": side["children"],
                "rows": [{"mate": s.pigeon_mini(row["mate"]), "children": row["n"], "scored": row["scored"],
                          "mean_score": s.score(row["mean"])} for row in side["rows"]]}

    saving = r["saving"]
    return {
        "sire": s.pigeon_mini(r["sire"]), "dam": s.pigeon_mini(r["dam"]),
        "coi": round(r["coi"], 3), "coi_verified": round(r["coi_verified"], 3),
        "band": mating.band, "band_label": str(r["band_label"]), "band_note": str(r["band_note"]),
        "sire_inbreeding": round(r["sire_inbreeding"], 3), "dam_inbreeding": round(r["dam_inbreeding"], 3),
        "reliability": mating.reliability,
        "common_ancestors": [{"pigeon": s.pigeon_mini(c["pigeon"]), "share": round(c["share"], 3),
                              "contribution": round(c["contribution"], 3), "sire_generation": c["sire_generation"],
                              "dam_generation": c["dam_generation"], "sire_paths": c["sire_paths"],
                              "dam_paths": c["dam_paths"], "inbreeding": round(c["inbreeding"], 3)}
                             for c in r["common"]],
        "common_total": r["common_total"], "common_more": r["common_more"],
        "known_by_generation": [{**level, "name": str(level["name"])} for level in r["levels"]],
        "pedigree_generations": r["pedigree_generations"],
        "profile": {"rows": [{"label": str(row["label"]), "sire": s.score(row["sire"]), "dam": s.score(row["dam"]),
                              "mean": s.score(row["mean"])} for row in r["profile"]["rows"]],
                    "note": str(r["profile"]["note"]), "has_data": r["profile"]["has_data"]},
        "history": {"together": {"children": history["together"]["n"], "scored": history["together"]["scored"],
                                 "mean_score": s.score(history["together"]["mean"])},
                    "sire_other_mates": mates(history["sire"]), "dam_other_mates": mates(history["dam"])},
        "saved_in_loft": ({"year": saving["mine"].season.year, "number": saving["mine"].number}
                          if saving["mine"] else None),
        "deadline": s.region_dates(saving["deadline"]) if saving["deadline"] else None,
        "checks": [{"level": level, "text": str(text)} for level, text in r["checks"]],
    }
