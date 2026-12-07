"""Créditos: ver toda la información de una paloma (1 crédito), descargar su pedigrí en PDF (3 créditos),
comprar créditos con tarjeta (Stripe) y comprobar un pedigrí descargado con su código."""
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import FileResponse, Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from credits import payments, services
from credits import pedigree as pedigree_pdf
from credits.models import CreditTransaction, PedigreeDownload, PigeonAccess, Purchase
from legal.services import pending_for
from loft import services as loft_services
from loft.models import LoftBird
from pedigrees.images import ImageError
from pedigrees.images import prepare as prepare_image
from pigeons.models import Pigeon

from .views import _safe_next, _throttled


def _ready_to_pay(view):
    """Usar créditos o comprarlos: cuenta activada y políticas vigentes aceptadas."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        back = _safe_next(request, reverse("web:credits"))
        if settings.EMAIL_VERIFICATION_REQUIRED and not request.user.email_verified:
            messages.warning(request, _("Activa tu cuenta con el enlace que te enviamos por email antes de usar créditos."))
            return redirect(back)
        if any(p.effective_date <= timezone.localdate() for p in pending_for(request.user)):
            return redirect(f"{reverse('web:accept_policies')}?next={back}")
        return view(request, *args, **kwargs)

    return wrapper


def _pigeon(ring):
    return get_object_or_404(Pigeon.objects.select_related("owner"), ring=(ring or "").upper()[:40])


# ---------------------------------------------------------------- ver toda la información
@login_required
@require_POST
@_ready_to_pay
def pigeon_unlock(request, ring):
    pigeon = _pigeon(ring)
    back = _safe_next(request, reverse("web:pigeon", args=[pigeon.ring]))
    try:
        access = services.unlock(request.user, pigeon)
    except services.NoMoreInfo as exc:
        messages.info(request, str(exc))
        return redirect(back)
    except services.NotEnoughCredits as exc:
        messages.warning(request, str(exc) + " " + _("Compra créditos para seguir."))
        return redirect(f"{reverse('web:credits')}?next={back}")
    if access:
        messages.success(request, _("Listo: puedes ver toda la información de %(ring)s hasta el %(d)s.") % {
            "ring": pigeon.ring, "d": timezone.localtime(access.expires_at).strftime("%d/%m/%Y")})
    return redirect(back)


# ---------------------------------------------------------------- ver el pedigrí en pantalla
def pedigree_view(request, ring):
    """Árbol de 4 generaciones en pantalla. Gratis para sus palomas; para las demás, tras desbloquearlas."""
    pigeon = _pigeon(ring)
    if not services.can_see_full(request.user, pigeon):
        return redirect(reverse("web:pigeon", args=[pigeon.ring]) + "#desbloquear")
    if _throttled(request, "search", settings.SEARCHES_PER_USER_PER_HOUR):
        return render(request, "web/error.html", {"code": 429}, status=429)
    roles = [_("Paloma")] + [_("Padre") if i % 2 == 1 else _("Madre") for i in range(1, 15)]
    nodes = []
    for pos, node in enumerate(pedigree_pdf.tree(pigeon)):
        if node:
            node = {**node, "best_lines": [pedigree_pdf._result_line(r) for r in node["best"]]}
        nodes.append({"pos": pos, "role": roles[pos], "node": node})
    columns = [nodes[0:1], nodes[1:3], nodes[3:7], nodes[7:15]]
    return render(request, "web/pedigree.html", {
        "pigeon": pigeon,
        "columns": columns,
        "notes": pedigree_pdf.status_notes(),
        "panel": {"pigeon": pigeon, "has_info": True,
                  "record": (LoftBird.objects.filter(user=request.user, pigeon=pigeon).first()
                             if request.user.is_authenticated else None),
                  "pedigree_price": services.pedigree_price(request.user, pigeon),
                  "redownload_until": services.free_redownload_until(request.user, pigeon)},
    })


# ---------------------------------------------------------------- pedigrí en PDF
@login_required
@require_POST
@_ready_to_pay
def pedigree_download(request, ring):
    pigeon = _pigeon(ring)
    back = _safe_next(request, reverse("web:pigeon", args=[pigeon.ring]))
    if _throttled(request, "pedigree_pdf", settings.PEDIGREES_PER_USER_PER_HOUR):
        messages.error(request, _("Has descargado muchos pedigríes en poco tiempo. Prueba dentro de una hora."))
        return redirect(back)
    if not services.has_more_info(pigeon):
        messages.info(request, str(services.NoMoreInfo()))
        return redirect(back)
    price = services.pedigree_price(request.user, pigeon)
    if price and services.balance(request.user) < price:
        messages.warning(request, _("Necesitas %(n)s créditos y tienes %(b)s.") % {
            "n": price, "b": services.balance(request.user)} + " " + _("Compra créditos para seguir."))
        return redirect(f"{reverse('web:credits')}?next={back}")

    # Foto opcional de la paloma: solo si está en el palomar de quien descarga.
    record = LoftBird.objects.filter(user=request.user, pigeon=pigeon).first()
    photo, new_photo = None, False
    if record:
        upload = request.FILES.get("photo")
        if upload:
            try:
                photo, new_photo = prepare_image(upload, settings.PIGEON_PHOTO_MAX_SIDE), True
            except ImageError as exc:
                messages.error(request, str(exc))
                return redirect(back)  # nada se cobra ni se guarda
        elif request.POST.get("use_saved_photo") and record.photo:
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
        services.charge_pedigree(request.user, pigeon, download)
    except services.NotEnoughCredits as exc:
        messages.warning(request, str(exc) + " " + _("Compra créditos para seguir."))
        return redirect(f"{reverse('web:credits')}?next={back}")
    if new_photo:  # se guarda para la próxima descarga, solo tras cobrar y generar bien el PDF
        loft_services.save_bird_photo(record, photo)
    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="pedigri-{pigeon.ring}-{download.code}.pdf"'
    response["Cache-Control"] = "no-store"
    return response


@login_required
def pigeon_photo(request, ring):
    """La foto guardada de una paloma: solo la ve la cuenta que la subió."""
    pigeon = _pigeon(ring)
    record = LoftBird.objects.filter(user=request.user, pigeon=pigeon).first()
    if not record or not record.photo:
        raise Http404
    try:
        handle = record.photo.open("rb")
    except OSError:
        raise Http404
    response = FileResponse(handle, content_type="image/jpeg")
    response["Cache-Control"] = "private, no-cache"
    response["X-Robots-Tag"] = "noindex"
    return response


def verify_form(request):
    code = "".join(ch for ch in (request.GET.get("codigo") or "").upper() if ch.isalnum())[:16]
    if code:
        return redirect("web:verify_pedigree", code=code)
    return render(request, "web/verify_pedigree.html", {"code": "", "download": None, "form_only": True})


@never_cache
def verify_pedigree(request, code):
    """Página pública: cualquiera con el código comprueba que el PDF lo generó LoftProof y que no se alteró."""
    if _throttled(request, "verify_pedigree", settings.PEDIGREE_VERIFICATIONS_PER_IP_PER_HOUR):
        return render(request, "web/error.html", {"code": 429}, status=429)
    code = (code or "").strip().upper()[:16]
    download = PedigreeDownload.objects.filter(code=code).select_related("pigeon").first()
    if download is None:
        return render(request, "web/verify_pedigree.html", {"code": code, "download": None}, status=404)
    tree = download.snapshot.get("tree") or []
    return render(request, "web/verify_pedigree.html", {
        "code": code,
        "download": download,
        "intact": pedigree_pdf.fingerprint(download.snapshot) == download.fingerprint,
        "subject": tree[0] if tree else None,
        "parents": tree[1:3],
        "grandparents": tree[3:7],
        "n_results": download.snapshot.get("n_results", 0),
        "n_relatives": download.snapshot.get("n_relatives_with_results", 0),
    })


# ---------------------------------------------------------------- mis créditos y compra
@login_required
def credits_page(request):
    if request.GET.get("pago") == "cancelado":  # vuelta desde Stripe sin pagar
        messages.info(request, _("Pago cancelado. No se cobró nada."))
        return redirect("web:credits")
    movements = Paginator(CreditTransaction.objects.filter(user=request.user).select_related("pigeon"), 25)
    return render(request, "web/credits.html", {
        "balance": services.balance(request.user),
        "page": movements.get_page(request.GET.get("p")),
        "packs": [{"credits": n, "price": n * settings.CREDIT_PRICE_CENTS / 100} for n in settings.CREDIT_PACKS],
        "stripe": settings.STRIPE_CONFIGURED,
        "unlocked": PigeonAccess.objects.filter(user=request.user, expires_at__gt=timezone.now())
                    .select_related("pigeon").order_by("-expires_at")[:30],
        "downloads": PedigreeDownload.objects.filter(user=request.user).select_related("pigeon")[:20],
        "next": _safe_next(request, ""),
        "lookup_price": settings.CREDITS_LOOKUP,
        "pedigree_price": settings.CREDITS_PEDIGREE,
        "lookup_days": settings.LOOKUP_ACCESS_DAYS,
        "redownload_days": settings.PEDIGREE_REDOWNLOAD_DAYS,
        "welcome": settings.CREDITS_WELCOME,
        "referral_code": request.user.referral_code,
        "referral_link": request.build_absolute_uri(reverse("web:signup")) + f"?ref={request.user.referral_code}",
        "referral_credits": settings.CREDITS_REFERRAL,
        "referral_count": request.user.referrals.count(),
        "referral_earned": sum(CreditTransaction.objects.filter(
            user=request.user, kind=CreditTransaction.Kind.REFERRAL).values_list("amount", flat=True)),
    })


@login_required
@require_POST
@_ready_to_pay
def credits_buy(request):
    if not settings.STRIPE_CONFIGURED:
        messages.info(request, _("El pago con tarjeta aún no está activo. Escríbenos a %(email)s y te añadimos los créditos.")
                      % {"email": settings.CONTACT_EMAIL})
        return redirect("web:credits")
    try:
        credits = int(request.POST.get("credits", "0"))
    except ValueError:
        credits = 0
    if credits not in settings.CREDIT_PACKS:
        return HttpResponseBadRequest()
    if _throttled(request, "credits_buy", settings.CREDIT_CHECKOUTS_PER_USER_PER_HOUR):
        messages.error(request, _("Demasiados intentos de pago seguidos. Prueba dentro de una hora."))
        return redirect("web:credits")
    request.session["credits_next"] = _safe_next(request, "")
    try:
        url = payments.start_checkout(request, request.user, credits)
    except payments.PaymentError:
        messages.error(request, _("No pudimos abrir el pago. Prueba de nuevo en unos minutos."))
        return redirect("web:credits")
    return redirect(url)


@login_required
def credits_return(request):
    """Vuelta desde Stripe. Los créditos los suma el aviso de Stripe (webhook); aquí lo comprobamos por si llega antes."""
    session_id = (request.GET.get("session_id") or "")[:255]
    purchase = Purchase.objects.filter(stripe_session=session_id, user=request.user).first() if session_id else None
    if purchase is None:
        raise Http404
    if purchase.status != Purchase.Status.PAID:
        try:
            payments.fulfill_session_id(session_id)
        except payments.PaymentError:
            pass
        purchase.refresh_from_db()
    if purchase.status == Purchase.Status.PAID:
        messages.success(request, _("Pago recibido: %(n)s créditos añadidos a tu cuenta.") % {"n": purchase.credits})
    else:
        messages.info(request, _("Estamos confirmando el pago con el banco. Los créditos aparecerán en unos minutos."))
    next_url = request.session.pop("credits_next", "")
    return redirect(next_url or "web:credits")


@csrf_exempt
@require_POST
def stripe_webhook(request):
    """Stripe avisa aquí de los pagos. Sin una firma válida no se hace nada."""
    if not settings.STRIPE_CONFIGURED:
        raise Http404
    try:
        payments.handle_webhook(request.body, request.META.get("HTTP_STRIPE_SIGNATURE", ""))
    except payments.BadSignature:
        return HttpResponseBadRequest("bad signature")
    except payments.PaymentError:
        return HttpResponse(status=500)  # Stripe lo reintentará
    return HttpResponse("ok")
