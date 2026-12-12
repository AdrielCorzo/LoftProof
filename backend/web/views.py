from functools import wraps

from urllib.parse import urlsplit

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, PasswordResetConfirmView, PasswordResetView, redirect_to_login
from django.core import signing
from django.core.files.base import ContentFile
from django.core.paginator import Paginator
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponseServerError
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone, translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST
from django.views.i18n import set_language

from accounts.models import User
from core import security
from core.ai import AIError
from credits import services as credits_services
from ledger.services import append
from legal.models import PolicyVersion
from legal.services import accept, pending_for
from loft.services import ai_reads_left
from notify.models import Notification
from notify import emails
from notify.services import UNSUB_SALT, email_user
from pedigrees import cases, images
from pedigrees.messages import describe, position_label, status_label
from pedigrees.models import POSITIONS, Dispute, PedigreeUpload
from pedigrees.services import SaveError, root_ring_problem, save_upload
from pedigrees.verify import canonical, verify_tree
from pigeons import tiebreak
from pigeons.lookup import find_pigeon
from pigeons.models import RANKING_FIELDS, RANKING_ORDER, Pigeon, Region
from pigeons.rings import ring_country_year

from . import seo, throttle
from .search import filter_options, search, without
from .forms import LoginForm, PhotoForm, ResetForm, ReviewForm, SignupForm
from .forms_loft import NoteForm
from .markdown import render_policy


# ---------------------------------------------------------------- utilidades
def _safe_next(request, fallback):
    target = request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(target, {request.get_host()}, require_https=request.is_secure()):
        return target
    return fallback


def policies_accepted(view):
    """Antes de subir información, la cuenta tiene que haber aceptado las versiones vigentes."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if settings.EMAIL_VERIFICATION_REQUIRED and not request.user.email_verified:
            messages.warning(request, _("Activa tu cuenta con el enlace que te enviamos por email antes de subir pedigríes."))
            return redirect("web:dashboard")
        due = [p for p in pending_for(request.user) if p.effective_date <= timezone.localdate()]
        if due:
            return redirect(f"{reverse('web:accept_policies')}?next={request.get_full_path()}")
        return view(request, *args, **kwargs)

    return wrapper


def _client_meta(request):
    return throttle.client_ip(request) or None, request.META.get("HTTP_USER_AGENT", "")[:300]


# ---------------------------------------------------------------- páginas de error
def page_not_found(request, exception=None):
    return render(request, "web/error.html", {"code": 404}, status=404)


def permission_denied(request, exception=None):
    return render(request, "web/error.html", {"code": 403}, status=403)


def bad_request(request, exception=None):
    return render(request, "web/error.html", {"code": 400}, status=400)


def csrf_failure(request, reason=""):
    if request.path.startswith("/api/"):
        from api.http import error

        return error(403, "csrf_failed", _("Falta el token CSRF o caducó. Pide uno nuevo en /api/v1/auth/csrf/."))
    return render(request, "web/error.html", {"code": "csrf"}, status=403)


def server_error(request):
    """Sin consultas ni contexto: tiene que funcionar aunque falle la base de datos."""
    from django.template import loader

    return HttpResponseServerError(loader.get_template("500.html").render())


def _throttled(request, scope, limit, ident=None, crawlers_ok=False):
    """Cuenta una consulta y dice si se pasó del límite por hora.

    Con crawlers_ok, Googlebot, Bingbot y Applebot verificados por DNS no se cortan (recorren el sitemap desde
    pocas IP). Solo para páginas públicas que se indexan: ranking y fichas sin cuenta."""
    ident = ident or (str(request.user.pk) if request.user.is_authenticated else throttle.client_ip(request))
    if throttle.is_blocked(scope, ident, limit):
        if crawlers_ok and not request.user.is_authenticated:
            from .crawlers import is_verified_search_crawler

            return not is_verified_search_crawler(request)
        return True
    throttle.hit(scope, ident, 3600)
    return False


def _pairs_of(pigeon):
    """Parejas reproductoras en las que figura la paloma, con su puntuación en cada región disponible
    (todos los años, todas las carreras)."""
    from django.db.models import Q as _Q

    from pigeons.models import PairScore

    return list(PairScore.objects.filter(_Q(sire=pigeon) | _Q(dam=pigeon), year=0, age=PairScore.Age.ALL,
                                         region__active=True)
                .select_related("sire", "dam", "region").order_by("-score")[:12])


# ---------------------------------------------------------------- páginas públicas
def home(request):
    from django.utils.safestring import mark_safe

    from pigeons.scoring import get_params

    from . import faq as faq_data
    from . import home as home_data
    from . import ranking, seo

    young_season, young = home_data.youngsters()
    params = get_params()
    title, description = seo.page_meta(request)
    modified = seo.modified_date("pigeons")
    questions = faq_data.subset(faq_data.items(params), faq_data.HOME_QUESTIONS)
    json_ld = mark_safe(seo.graph(
        seo.website(request, description), seo.organization(request),
        seo.webpage(request, title, description, modified), seo.faq_page(questions)))
    top_region, top_rows, top_listing = ranking.top()
    # Vistas de «Dueño de one loft» y «Organizador de club»: quien ya gestiona una ficha va directo a editarla.
    org = {}
    if request.user.is_authenticated:
        for listing in request.user.listings.exclude(status="removed").only("slug", "kind").order_by("id"):
            org.setdefault(str(listing.kind), listing)
    return render(request, "web/home.html", {
        "org_one_loft": org.get("one_loft"), "org_club": org.get("club"),
        "stats": home_data.stats(), "top": top_rows, "top_region": top_region,
        "top_open": top_listing == ranking.OPEN, "zones": home_data.zones(),
        "young": young, "young_season": young_season, "weights": home_data.kinship_weights(),
        "welcome_credits": settings.CREDITS_WELCOME, "json_ld": json_ld, "questions": questions,
        "modified": modified, "min_field": params.min_field, "min_children": params.pair_min_children,
        "lookup_credits": settings.CREDITS_LOOKUP, "pedigree_credits": settings.CREDITS_PEDIGREE,
    })


def ranking_view(request):
    from . import ranking
    from .search import country_name

    if not request.user.is_authenticated and _throttled(request, "ranking", settings.PIGEON_PAGES_PER_IP_PER_HOUR,
                                                         crawlers_ok=True):
        return render(request, "web/error.html", {"code": 429}, status=429)
    qs, active, region = ranking.filtered(request.GET)
    try:
        number = int(request.GET.get("p") or 1)
    except ValueError:
        number = 1
    result = ranking.page(qs, number, active.get("orden", ranking.ALL))
    params = request.GET.copy()
    params.pop("p", None)
    open_params = params.copy()
    open_params["lista"] = ranking.OPEN
    params_ = ranking.get_params()
    return render(request, "web/ranking.html", {
        "result": result, "active": active, "qs_no_page": params.urlencode(), "region": region,
        "open_link": open_params.urlencode(),
        "options": {"countries": filter_options()["countries"], "years": ranking.available_years(region),
                    "regions": ranking.regions(), "region_groups": Region.grouped(ranking.regions())},
        "country_label": country_name(active["pais"]) if "pais" in active else "",
        "min_children": params_.pair_min_children, "returned_order": ranking.RETURNED,
        "open_listing": ranking.OPEN, "coverage_pct": round(params_.complete_coverage * 100),
        "seasons": params_.pair_max_years + 1, "min_field": params_.min_field,
        "decay_pct": round((1 - params_.pair_decay) * 100), **_ranking_seo(request, params_),
    })


def _ranking_seo(request, params):
    """Preguntas, fecha y JSON-LD del ranking. Solo en la versión que se indexa (sin filtros ni páginas)."""
    from django.utils.safestring import mark_safe

    from . import faq as faq_data
    from . import seo

    if not seo.is_indexable(request):
        return {"questions": [], "json_ld": "", "modified": None}
    title, description = seo.page_meta(request)
    modified = seo.modified_date("pairs")
    questions = faq_data.subset(faq_data.items(params), faq_data.RANKING_QUESTIONS)
    crumbs = seo.breadcrumb_list(request, [(_("Inicio"), request.build_absolute_uri(reverse("web:home"))),
                                           (_("Ranking"), request.build_absolute_uri(request.path))])
    json_ld = mark_safe(seo.graph(seo.webpage(request, title, description, modified, breadcrumb=True), crumbs,
                                  seo.faq_page(questions)))
    return {"questions": questions, "json_ld": json_ld, "modified": modified}


def pair_detail(request, sire, dam):
    """Ficha pública de una pareja reproductora: su puntuación por años y sus hijos."""
    from pigeons.models import PairScore

    from . import ranking

    if _page_limit_reached(request):
        return render(request, "web/error.html", {"code": 429}, status=429)
    sire_p = find_pigeon(sire)
    dam_p = find_pigeon(dam)
    if not sire_p or not dam_p:
        raise Http404
    all_rows = list(PairScore.objects.filter(sire=sire_p, dam=dam_p, region__active=True)
                    .select_related("region").order_by("region__position", "year"))
    if not all_rows and not Pigeon.objects.filter(sire=sire_p, dam=dam_p).exists():
        raise Http404
    pair_regions = list(dict.fromkeys(r.region for r in all_rows))
    region = next((r for r in pair_regions if r.code == request.GET.get("region")), None) or (
        pair_regions[0] if pair_regions else None)
    rows = [r for r in all_rows if region and r.region_id == region.pk]
    overall = next((r for r in rows if r.year == 0 and r.age == PairScore.Age.ALL), None)
    by_age = {r.age: r for r in rows if r.year == 0}
    for row in rows:
        row.position = ranking.position(row)
        row.position_open = ranking.position(row, listing=ranking.OPEN)
        row.position_returned = ranking.position(row, ranking.RETURNED, listing=ranking.OPEN)
    children_qs = Pigeon.objects.filter(sire=sire_p, dam=dam_p).annotate(n_results=Count("results")).order_by(
        *RANKING_ORDER)
    children = tiebreak.rank_rows(children_qs, children_qs[:200], 0, 200, RANKING_FIELDS, tiebreak.pigeon_results)
    from .faq import pair_relation_labels

    labels = pair_relation_labels()
    breakdown = []
    if overall:
        for key, label in labels.items():
            item = (overall.breakdown or {}).get(key)
            if item:
                breakdown.append({"label": label, **item})
    params = ranking.get_params()
    return render(request, "web/pair.html", {
        "sire": sire_p, "dam": dam_p, "overall": overall, "region": region, "pair_regions": pair_regions,
        "young": by_age.get(PairScore.Age.YOUNG), "old": by_age.get(PairScore.Age.OLD),
        "years": [r for r in rows if r.year and r.age == PairScore.Age.ALL],
        "breakdown": breakdown, "children": children, "min_children": params.pair_min_children,
        "coverage_pct": round(params.complete_coverage * 100), "seasons": params.pair_max_years + 1,
    })


def regions_view(request):
    """Todas las regiones del ranking con su temporada de pichones y los días que faltan para declarar."""
    from loft import deadlines

    groups = deadlines.for_all()
    return render(request, "web/regions.html", {
        "groups": groups, "total": sum(len(rows) for _label, rows in groups), "nav_active": "ranking"})


def faq(request):
    from django.utils.safestring import mark_safe

    from pigeons.scoring import get_params

    from .faq import items, json_ld

    faq_items = items(get_params())
    return render(request, "web/faq.html", {"items": faq_items, "json_ld": mark_safe(json_ld(faq_items))})


def policy_detail(request, kind, version=None):
    if kind not in PolicyVersion.Kind.values:
        raise Http404
    qs = PolicyVersion.objects.filter(kind=kind, published_at__isnull=False)
    if version and not request.user.is_staff:
        raise Http404  # El público solo ve la versión vigente; el historial completo queda en el panel.
    policy = get_object_or_404(qs, version=version) if version else qs.order_by("-version").first()
    if policy is None:
        raise Http404
    lang = request.LANGUAGE_CODE
    body = policy.body_en if lang == "en" else policy.body_es
    html, toc = render_policy(body, f"s-{kind}")
    return render(request, "web/policy.html", {
        "policy": policy,
        "title": policy.title_en if lang == "en" else policy.title_es,
        "note": policy.change_note_en if lang == "en" else policy.change_note_es,
        "body_html": html,
        "toc": toc,
        "versions": qs.order_by("-version"),
        "is_current": policy.version == qs.order_by("-version").first().version,
    })


def _page_limit_reached(request):
    """Fichas abiertas por hora: por IP sin cuenta y por usuario con cuenta (frena a quien las copie en bloque)."""
    if request.user.is_authenticated:
        return _throttled(request, "pigeon_page_user", settings.SEARCHES_PER_USER_PER_HOUR)
    return _throttled(request, "pigeon_page", settings.PIGEON_PAGES_PER_IP_PER_HOUR, crawlers_ok=True)


def pigeon_detail(request, ring):
    if _page_limit_reached(request):
        return render(request, "web/error.html", {"code": 429}, status=429)
    pigeon = Pigeon.objects.filter(ring=ring.upper()).select_related("owner", "sire", "dam").first()
    if pigeon is None:
        found = find_pigeon(ring)  # otra forma de escribir la anilla, o una variante guardada
        if found is not None and found.ring != ring:
            return redirect("web:pigeon", ring=found.ring)
        raise Http404
    if ring != pigeon.ring:  # una sola dirección por paloma, la de la anilla en mayúsculas
        return redirect("web:pigeon", ring=pigeon.ring, permanent=True)
    parents = [pigeon.sire, pigeon.dam]
    grand = []
    for parent in parents:
        grand += [parent.sire if parent else None, parent.dam if parent else None]
    from loft import profile

    panel = profile.build(pigeon, request.user)
    seo_title, seo_description = seo.pigeon_meta(pigeon)
    json_ld = ""
    if seo.is_indexable(request):
        from django.utils.safestring import mark_safe

        crumbs = seo.breadcrumb_list(request, [
            (_("Inicio"), request.build_absolute_uri(reverse("web:home"))),
            (_("Ranking"), request.build_absolute_uri(reverse("web:ranking"))),
            (pigeon.ring_display, request.build_absolute_uri(request.path))])
        json_ld = mark_safe(seo.graph(
            seo.webpage(request, seo_title, seo_description,
                        timezone.localdate(pigeon.score_updated_at or pigeon.updated_at), breadcrumb=True), crumbs))
    return render(request, "web/pigeon.html", {
        "seo_title": seo_title,
        "seo_description": seo_description,
        "json_ld": json_ld,
        "pigeon": pigeon,
        "p": pigeon,
        "parents": parents,
        "grand": grand,
        "panel": panel,
        "results": panel["results"],
        "open_disputes": pigeon.disputes.filter(status=Dispute.Status.OPEN).count(),
        "is_owner": panel["is_owner"],
        "on_pigeon_page": True,
        "pairs": _pairs_of(pigeon),
    })


# ---------------------------------------------------------------- cuentas
def signup(request):
    if request.user.is_authenticated:
        return redirect("web:dashboard")
    closed = not settings.SIGNUP_OPEN and not settings.SIGNUP_INVITE_CODE
    if closed:
        return render(request, "web/signup_closed.html")
    ip = throttle.client_ip(request)
    # Enlace de invitación: /cuenta/registro/?ref=CÓDIGO deja el código ya escrito.
    form = SignupForm(request.POST or None, initial={"invite_code": request.GET.get("ref", "").strip()[:12]})
    if request.method == "POST":
        if throttle.is_blocked("signup", ip, settings.SIGNUPS_PER_IP_PER_HOUR):
            messages.error(request, _("Demasiados registros desde esta conexión. Prueba más tarde."))
        elif form.is_valid():
            user, welcome = create_account(request, form)
            if settings.EMAIL_VERIFICATION_REQUIRED:
                messages.success(request, _("Cuenta creada. Te enviamos un email para activarla."))
            else:
                messages.success(request, _("Cuenta creada. Ya puedes subir el pedigrí de tus palomas."))
                if welcome:
                    messages.info(request, _("Te regalamos %(n)s créditos para que pruebes LoftProof.") % {
                        "n": welcome.amount})
            return redirect("web:dashboard")
    return render(request, "web/signup.html", {"form": form})


def create_account(request, form):
    """Crea la cuenta de un SignupForm válido, registra la aceptación de las políticas y abre la sesión.

    Lo usan el formulario web y la API. Devuelve (cuenta, créditos de bienvenida o None)."""
    data = form.cleaned_data
    welcome = None
    with transaction.atomic():
        user = User.objects.create_user(
            data["email"], data["password1"], name=data["name"], loft_name=data["loft_name"],
            country=data["country"] if data["country"] != "OT" else "", role=data["role"],
            language=request.LANGUAGE_CODE[:2], marketing_opt_in=data.get("marketing", False),
            email_verified=not settings.EMAIL_VERIFICATION_REQUIRED, referred_by=form.referrer,
        )
        invited = f" (invitado por {form.referrer.display_name})" if form.referrer else ""
        append(action="user.signup", actor=user, object_type=user._meta.label, object_id=str(user.pk),
               summary=f"Nuevo palomar registrado: {user.display_name}{invited}")
        if user.email_verified:
            welcome = credits_services.grant_welcome(user)
            credits_services.grant_referral(user)
        ip_addr, agent = _client_meta(request)
        for kind in PolicyVersion.GENERAL:
            policy = PolicyVersion.current(kind)
            if policy:
                accept(user, policy, ip=ip_addr, user_agent=agent)
    throttle.hit("signup", throttle.client_ip(request), 3600)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    if settings.EMAIL_VERIFICATION_REQUIRED:
        send_activation(user)
    else:
        send_welcome(user, welcome)
    return user, welcome


class ThrottledLoginView(LoginView):
    template_name = "web/login.html"
    form_class = LoginForm
    redirect_authenticated_user = True

    def _ident(self):
        email = (self.request.POST.get("username") or "").strip().lower()
        return f"{email}|{throttle.client_ip(self.request)}"

    def post(self, request, *args, **kwargs):
        if throttle.is_blocked("login", self._ident(), settings.LOGIN_ATTEMPTS_LIMIT):
            messages.error(request, _("Demasiados intentos. Espera 15 minutos y vuelve a probar."))
            return self.render_to_response(self.get_context_data(form=self.form_class(request)))
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        throttle.hit("login", self._ident(), 15 * 60)
        return super().form_invalid(form)

    def form_valid(self, form):
        throttle.reset("login", self._ident())
        return super().form_valid(form)


def _search_context(request, default_mine=False):
    qs, active, sort = search(request.GET, user=request.user)
    return {
        "q": (request.GET.get("q") or "").strip(),
        "params": request.GET,
        "active": [{"key": key, "label": label, "remove": without(request.GET, key)} for key, label in active],
        "n_filters": sum(1 for key, _label in active if key != "mias"),
        "filters_open": any(key != "mias" for key, _label in active),
        "sort": sort,
        "options": filter_options(),
        "scope_mine": request.GET.get("mias") == "1" or (default_mine and "mias" not in request.GET),
    }, qs


@login_required
def search_view(request):
    """Lista de resultados y, debajo, todo lo que sabemos de la paloma elegida (la primera, o ?sel=ANILLA)."""
    from loft import profile

    context, qs = _search_context(request)
    searched = bool(context["q"] or context["active"] or request.GET.get("orden"))
    if (searched or request.GET.get("sel")) and _throttled(request, "search", settings.SEARCHES_PER_USER_PER_HOUR):
        context.update({"page": None, "searched": False, "panel": None, "limited": True})
        return render(request, "web/search.html", context, status=429)
    page = Paginator(qs, 20).get_page(request.GET.get("p")) if searched else None
    if page and context.get("sort") == "score":  # empates de puntuación: por resultados, nunca por anilla
        page.object_list = tiebreak.rank_rows(qs, list(page.object_list), (page.number - 1) * 20, 20,
                                              RANKING_FIELDS, tiebreak.pigeon_results)
    params = request.GET.copy()
    params.pop("p", None)
    selected = None
    sel = (request.GET.get("sel") or "").strip()[:40]
    if sel:
        selected = find_pigeon(sel)
    elif page and page.object_list:
        selected = page.object_list[0]
    if (searched or sel) and (request.GET.get("p") or "1") == "1":  # las páginas siguientes son la misma búsqueda
        from accounts.activity import log_search

        log_search(request.user, query=context["q"],
                   filters=" · ".join(str(item["label"]) for item in context["active"]),
                   selected=selected.ring if (sel and selected) else "")
    sel_params = request.GET.copy()
    sel_params.pop("sel", None)
    params.pop("sel", None)
    context.update({
        "page": page, "searched": searched, "qs_no_page": params.urlencode(),
        "sel_base": sel_params.urlencode(), "sel_missing": bool(sel and not selected),
        "panel": profile.build(selected, request.user) if selected else None,
        "pairs": _pairs_of(selected) if selected else [],
        "note_form": NoteForm(),
    })
    return render(request, "web/search.html", context)


ACTIVATE_SALT = "loftproof.activate"


def send_activation(user):
    token = signing.dumps({"u": user.pk, "e": user.email}, salt=ACTIVATE_SALT)
    return email_user(user, emails.activation, url=reverse("web:activate", args=[token]),
                      button=emails.BUTTON_ACTIVATE, now=True)


def send_welcome(user, welcome):
    """El correo de bienvenida: al crear la cuenta o, si se exige confirmar el email, al activarla."""
    email_user(user, lambda: emails.welcome(welcome.amount if welcome else 0), url="/cuenta/",
               button=emails.BUTTON_LOFT)


def confirm_activation(token):
    """Confirma el email del enlace de activación. Devuelve (cuenta, créditos de bienvenida o None).

    signing.BadSignature si el enlace no es válido o caducó. Lo usan la web y la API."""
    data = signing.loads(token, salt=ACTIVATE_SALT, max_age=settings.ACTIVATION_LINK_DAYS * 86400)
    user = User.objects.filter(pk=data.get("u"), email=data.get("e")).first()
    welcome = None
    if user and not user.email_verified:
        user.email_verified = True
        user.save(update_fields=["email_verified"])
        append(action="user.activate", actor=user, object_type=user._meta.label, object_id=str(user.pk),
               summary=f"Email confirmado: {user.display_name}")
        welcome = credits_services.grant_welcome(user)
        credits_services.grant_referral(user)
        send_welcome(user, welcome)
    return user, welcome


def activate(request, token):
    try:
        _user, welcome = confirm_activation(token)
    except signing.BadSignature:
        messages.error(request, _("El enlace de activación no es válido o caducó. Entra en tu cuenta y pide uno nuevo."))
        return redirect("web:login")
    if welcome:
        messages.info(request, _("Te regalamos %(n)s créditos para que pruebes LoftProof.") % {"n": welcome.amount})
    messages.success(request, _("Cuenta activada. Ya puedes subir el pedigrí de tus palomas."))
    return redirect("web:dashboard" if request.user.is_authenticated else "web:login")


@login_required
@require_POST
def resend_activation(request):
    ident = str(request.user.pk)
    if request.user.email_verified:
        return redirect("web:dashboard")
    if throttle.is_blocked("activation", ident, settings.ACTIVATION_EMAILS_PER_HOUR):
        messages.error(request, _("Ya te enviamos varios correos. Revisa también la carpeta de spam y prueba más tarde."))
    else:
        throttle.hit("activation", ident, 3600)
        if send_activation(request.user):
            messages.success(request, _("Te enviamos otro email de activación."))
        else:
            messages.error(request, _("No pudimos enviar el email ahora. Prueba más tarde."))
    return redirect("web:dashboard")


class ThrottledPasswordResetView(PasswordResetView):
    template_name = "web/password_reset.html"
    form_class = ResetForm
    success_url = reverse_lazy("web:password_reset_done")

    def post(self, request, *args, **kwargs):
        ip = throttle.client_ip(request)
        if throttle.is_blocked("pwreset", ip, settings.PASSWORD_RESETS_PER_IP_PER_HOUR):
            messages.error(request, _("Demasiadas solicitudes. Prueba más tarde."))
            return self.render_to_response(self.get_context_data())
        throttle.hit("pwreset", ip, 3600)
        return super().post(request, *args, **kwargs)


class PasswordChangedView(PasswordResetConfirmView):
    """Elegir la contraseña nueva desde el enlace del correo. Al cambiarla se avisa a la cuenta."""
    template_name = "web/password_reset_confirm.html"
    success_url = reverse_lazy("web:password_reset_complete")

    def form_valid(self, form):
        response = super().form_valid(form)
        email_user(form.user, emails.password_changed)
        return response


@login_required
def notifications(request):
    if request.method == "POST":
        request.user.marketing_opt_in = request.POST.get("marketing") == "on"
        request.user.deadline_reminders = request.POST.get("deadline") == "on"
        request.user.save(update_fields=["marketing_opt_in", "deadline_reminders"])
        messages.success(request, _("Preferencias guardadas."))
        return redirect("web:notifications")
    page = Paginator(request.user.notifications.all(), 30).get_page(request.GET.get("p"))
    unread = [n.pk for n in page.object_list if n.read_at is None]
    items = list(page.object_list)
    if unread:
        Notification.objects.filter(pk__in=unread).update(read_at=timezone.now())
    return render(request, "web/notifications.html", {"page": page, "items": items, "unread_ids": set(unread),
                                                      "unread_notifications": 0})


def unsubscribe(request, token):
    try:
        user = User.objects.filter(pk=signing.loads(token, salt=UNSUB_SALT)).first()
    except signing.BadSignature:
        raise Http404
    done = False
    if request.method == "POST" and user:
        user.marketing_opt_in = False
        user.save(update_fields=["marketing_opt_in"])
        done = True
    return render(request, "web/unsubscribe.html", {"done": done})


def deadline_unsubscribe(request, token):
    """Baja del recordatorio del cierre de declaraciones. Pide un clic: un antivirus que abre el enlace no da de baja."""
    from loft import reminders

    user = reminders.read_unsubscribe(token)
    if user is None:
        raise Http404
    done = False
    if request.method == "POST":
        reminders.opt_out(user)
        done = True
    return render(request, "web/unsubscribe.html", {"done": done, "deadline": True})


@login_required
def dashboard(request):
    """Panel del criador: su palomar organizado por años, el buscador (por defecto, sus palomas) y los avisos."""
    from loft.models import LoftBird
    from .views_loft import seasons_summary

    uploads = (PedigreeUpload.objects.filter(user=request.user)
               .exclude(status__in=[PedigreeUpload.Status.SAVED, PedigreeUpload.Status.DISCARDED])[:5])
    notices = Dispute.objects.filter(notify=request.user, status=Dispute.Status.OPEN).select_related("pigeon")[:20]
    my_disputes = Dispute.objects.filter(upload__user=request.user, status=Dispute.Status.OPEN).select_related("pigeon")[:20]
    context, _qs = _search_context(request, default_mine=True)
    seasons = list(seasons_summary(request.user)[:12])
    this_year = timezone.localdate().year
    from loft.deadlines import for_dashboard

    context.update({
        "seasons": seasons, "this_year": this_year, "deadlines": for_dashboard(request.user),
        "has_this_year": any(s.year == this_year for s in seasons),
        "n_mine": LoftBird.objects.filter(user=request.user).count(),
        "recent": [r.pigeon for r in LoftBird.objects.filter(user=request.user)
                   .select_related("pigeon").order_by("-created_at")[:6]],
        "uploads": uploads, "notices": notices, "my_disputes": my_disputes,
        "strike_limit": User.STRIKE_LIMIT,
    })
    return render(request, "web/dashboard.html", context)


@login_required
def accept_policies(request):
    pending = pending_for(request.user)
    next_url = _safe_next(request, reverse("web:dashboard"))
    if not pending:
        return redirect(next_url)
    if request.method == "POST":
        if request.POST.get("accept") != "on":
            messages.error(request, _("Marca la casilla para continuar."))
        else:
            ip_addr, agent = _client_meta(request)
            for policy in pending:
                accept(request.user, policy, ip=ip_addr, user_agent=agent)
            messages.success(request, _("Gracias. Tu aceptación quedó registrada."))
            return redirect(next_url)
    lang = request.LANGUAGE_CODE
    items = [{
        "policy": p,
        "title": p.title_en if lang == "en" else p.title_es,
        "note": p.change_note_en if lang == "en" else p.change_note_es,
    } for p in pending]
    return render(request, "web/accept_policies.html", {
        "items": items, "next": next_url, "has_terms": any(p.kind == PolicyVersion.Kind.TERMS for p in pending),
    })


# ---------------------------------------------------------------- subida de pedigrí
def _upload_for(request, public_id):
    upload = get_object_or_404(PedigreeUpload, public_id=public_id)
    if upload.user_id != request.user.pk and not request.user.is_staff:
        raise Http404
    return upload


def _blocked_reason(user):
    minutes = security.upload_block_minutes_left(user)
    if user.can_upload and minutes:
        return _("Las subidas están en pausa porque varias fotos seguidas no eran pedigríes de palomas. "
                 "Podrás volver a subir en %(n)s minutos.") % {"n": minutes}
    if not user.can_upload:
        return _("Tu cuenta está en revisión. No puedes subir pedigríes hasta que un administrador la revise. "
                 "Te contactaremos y podrás dar tu versión y aportar pruebas; la revisión no tiene coste.")
    return None


def upload_hub(request):
    """«Subir»: elegir qué se sube (el palomar de un año, con parejas y pichones, o un pedigrí) y cómo
    (foto que lee la IA o a mano), con el porqué de pasar la libreta a digital."""
    from loft import deadlines
    from loft import services as loft_services
    from loft.models import Season
    from loft.services import LoftError

    from .forms_loft import YearForm

    this_year = timezone.localdate().year
    form = YearForm(request.POST or None, initial={"year": this_year})
    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if form.is_valid():
            try:
                season = loft_services.season_for(request.user, form.cleaned_data["year"])
            except LoftError as exc:
                form.add_error("year", str(exc))
            else:
                if request.POST.get("modo") == "foto":
                    return redirect("web:record_upload", year=season.year)
                return redirect("web:season", year=season.year)
    years, reads_left = [], None
    if request.user.is_authenticated:
        years = list(Season.objects.filter(user=request.user).order_by("-year").values_list("year", flat=True)[:8])
        reads_left = ai_reads_left(request.user)
    open_dates = [d for d in deadlines.for_dashboard(request.user) if d.is_open]
    return render(request, "web/upload_hub.html", {
        "year_form": form, "years": years, "reads_left": reads_left, "this_year": this_year,
        "next_deadline": min(open_dates, key=lambda d: d.deadline) if open_dates else None,
    })


@login_required
@policies_accepted
def upload_start(request):
    blocked = _blocked_reason(request.user)
    reads_left = ai_reads_left(request.user)  # pedigríes y fotos del palomar comparten el límite diario
    form = PhotoForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and not blocked:
        manual = "manual" in request.POST
        if manual:
            upload = PedigreeUpload.objects.create(user=request.user)
            return redirect("web:upload_review", public_id=upload.public_id)
        if reads_left <= 0:
            messages.error(request, _("Llegaste al límite de lecturas con IA de hoy. Puedes rellenar el pedigrí a mano."))
        elif form.is_valid():
            try:
                jpeg = images.prepare(form.cleaned_data["photo"])
            except images.ImageError as exc:
                form.add_error("photo", str(exc))
            else:
                # ai_used = True desde ya: la lectura cuenta para el límite diario aunque espere en cola.
                upload = PedigreeUpload(user=request.user, ai_used=True, status=PedigreeUpload.Status.QUEUED)
                upload.photo.save("pedigri.jpg", ContentFile(jpeg), save=False)
                upload.save()
                if settings.AI_BACKGROUND:
                    return redirect("web:upload_wait", public_id=upload.public_id)
                from pedigrees.processing import process

                process(upload)
                return _after_pedigree_read(request, upload)
    return render(request, "web/upload_start.html", {"form": form, "blocked": blocked, "reads_left": reads_left})


def _after_pedigree_read(request, upload):
    """Mensaje y siguiente pantalla según cómo fue la lectura (en el momento o en segundo plano)."""
    from pedigrees.processing import outcome_of

    outcome = outcome_of(upload)
    if outcome == "read":
        messages.success(request, _("Pedigrí leído. Compara cada anilla con la foto antes de confirmar."))
    elif outcome == "manual":
        messages.warning(request, _("No se pudo leer la foto automáticamente. Rellena los datos a mano."))
    elif outcome == "not_pedigree":
        messages.warning(request, _("Esa foto no parece un pedigrí de paloma. Sube una foto del pedigrí o rellénalo a mano. "
                                    "Varias fotos seguidas que no sean pedigríes pausan las subidas durante una hora."))
        return redirect("web:upload_start")
    else:
        request.user.refresh_from_db()
        messages.error(request, _blocked_reason(request.user))
        return redirect("web:upload_start")
    return redirect("web:upload_review", public_id=upload.public_id)


@login_required
def upload_wait(request, public_id):
    """Pantalla «Leyendo la foto…»: se recarga sola hasta que el lector en segundo plano termina."""
    upload = _upload_for(request, public_id)
    if upload.status != PedigreeUpload.Status.QUEUED:
        return _after_pedigree_read(request, upload)
    if request.method == "POST":  # cansado de esperar: sigue a mano (el lector ya no la toca)
        PedigreeUpload.objects.filter(pk=upload.pk, status=PedigreeUpload.Status.QUEUED).update(
            status=PedigreeUpload.Status.READ, ai_error="la persona siguió a mano")
        return redirect("web:upload_review", public_id=upload.public_id)
    slow = (timezone.now() - upload.created_at).total_seconds() > settings.AI_QUEUE_SLOW_SECONDS
    return render(request, "web/reading.html", {"slow": slow, "kind": "pedigree", "upload": upload})


@login_required
@policies_accepted
def upload_review(request, public_id):
    upload = _upload_for(request, public_id)
    if upload.status == PedigreeUpload.Status.SAVED:
        return redirect("web:pigeon", ring=upload.saved_pigeon.ring)
    if upload.status == PedigreeUpload.Status.QUEUED:
        return redirect("web:upload_wait", public_id=upload.public_id)
    blocked = _blocked_reason(request.user)
    root, nodes = upload.root or {}, upload.nodes or {}
    initial = {"ring": root.get("ring", ""), "name": root.get("name", ""), "sex": root.get("sex", ""),
               "year": root.get("year") or None}
    for pos, node in nodes.items():
        initial[f"ring_{pos}"] = node.get("ring", "")
        initial[f"name_{pos}"] = node.get("name", "")
    low = [p for p, n in nodes.items() if n.get("ring") and float(n.get("conf", 1)) < 0.8]
    form = ReviewForm(request.POST or None, initial=initial, low_confidence=low)
    if request.method == "POST" and not blocked and form.is_valid():
        problem = review_upload(upload, form.cleaned_data, request.user)
        if problem:
            form.add_error("ring", problem)
        else:
            return redirect("web:upload_result", public_id=upload.public_id)
    return render(request, "web/upload_review.html", {"upload": upload, "form": form, "blocked": blocked})


def review_upload(upload, data, user):
    """Guarda lo que el criador revisó (cleaned_data de ReviewForm), verifica el árbol y deja la subida lista
    para guardar. Devuelve el problema de la anilla principal (y no cambia nada) o None. Web y API."""
    root, nodes = upload.root or {}, upload.nodes or {}
    ring = canonical(data["ring"])
    problem = root_ring_problem(ring, user)
    if problem:
        return problem
    new_nodes = {}
    for pos in POSITIONS:
        raw = (data.get(f"ring_{pos}") or "").strip()
        if not raw:
            continue
        previous = nodes.get(pos, {})
        new_nodes[pos] = {
            "ring": canonical(raw),
            "raw": previous.get("raw") or raw,
            "text": raw,
            "name": (data.get(f"name_{pos}") or "").strip(),
            "conf": 1 if previous.get("ring") != raw else previous.get("conf", 1),
        }
    year = data.get("year")
    if not year:
        parsed = ring_country_year(ring)
        year = parsed[1] if parsed else None
    upload.root = {"ring": ring, "raw": root.get("raw", ""), "text": data["ring"].strip(),
                   "name": data.get("name", "").strip(),
                   "sex": data.get("sex", ""), "year": str(year) if year else ""}
    upload.nodes = new_nodes
    upload.verification = verify_tree(upload.root, new_nodes, user)
    upload.attested_at = timezone.now()
    terms = PolicyVersion.current(PolicyVersion.Kind.TERMS)
    upload.terms_version = terms.version if terms else None
    upload.status = PedigreeUpload.Status.VERIFIED
    upload.save()
    return None


@login_required
@policies_accepted
def upload_result(request, public_id):
    upload = _upload_for(request, public_id)
    if upload.status == PedigreeUpload.Status.SAVED and upload.saved_pigeon:
        return redirect("web:pigeon", ring=upload.saved_pigeon.ring)
    if upload.status != PedigreeUpload.Status.VERIFIED:
        return redirect("web:upload_review", public_id=upload.public_id)
    loft_rows = _loft_choices(upload, request.user)
    if request.method == "POST":
        # Sin la lista (formularios antiguos) se añade solo la paloma principal, como antes.
        chosen = request.POST.getlist("loft") if "loft_choice" in request.POST else None
        try:
            pigeon = save_upload(upload, loft_positions=chosen)
        except SaveError as exc:
            messages.error(request, str(exc))
        else:
            if upload.has_conflicts:
                messages.warning(request, _("Pedigrí guardado. Los vínculos en disputa no cuentan hasta que se resuelvan."))
            else:
                messages.success(request, _("Pedigrí guardado y sellado en el registro."))
            if upload.loft_added:
                messages.info(request, _("Añadidas a tu palomar: %(rings)s.") % {"rings": ", ".join(upload.loft_added)})
            if upload.loft_skipped:
                messages.warning(request, _("No se añadieron a tu palomar (en disputa o de otro palomar): %(rings)s.") % {
                    "rings": ", ".join(upload.loft_skipped)})
            return redirect("web:pigeon", ring=pigeon.ring)
    rows = verification_rows(upload)
    counts = {s: sum(1 for r in rows if r["status"] == s) for s in ("auto", "pend", "new", "ring", "disp")}
    return render(request, "web/upload_result.html", {"upload": upload, "rows": rows, "counts": counts,
                                                      "loft_rows": loft_rows, "strike_limit": User.STRIKE_LIMIT})


def verification_rows(upload):
    """Resultado de la verificación por posición del árbol, con los textos ya traducidos (web y API)."""
    rows = []
    for pos in sorted(upload.verification or {}, key=lambda p: (len(p), p.replace("S", "0").replace("D", "1"))):
        res = upload.verification[pos]
        rows.append({
            "pos": pos,
            "label": position_label(pos),
            "ring": res["ring"],
            "name": res["label"] if res["label"] != res["ring"] else "",
            "status": res["status"],
            "status_label": status_label(res["status"]),
            "explain": describe(res["explain"], res["explain_args"]) if res["explain"] else "",
            "issues": [describe(code, args) for _kind, code, args in res["issues"]],
            "info": [describe(code, args) for code, args in res["info"]],
            "notified": bool(res["notify"]),
        })
    return rows


def _loft_choices(upload, user):
    """La lista «¿cuáles tienes en tu palomar?»: la principal y cada antepasado que se va a guardar.

    Cada anilla sale una vez aunque aparezca en dos sitios del pedigrí. Las dudosas, en disputa o
    registradas por otra cuenta se muestran sin casilla y con el motivo."""
    from pedigrees.services import LOFT_STATUSES, ROOT

    root = upload.root or {}
    rows = [{"pos": ROOT, "label": _("Paloma principal"), "ring": root.get("text") or root.get("ring", ""),
             "name": root.get("name", ""), "checked": True, "reason": ""}]
    results = upload.verification or {}
    ordered = sorted(results, key=lambda p: (len(p), p.replace("S", "0").replace("D", "1")))
    owners = dict(Pigeon.objects.filter(pk__in=[r["rec"]["id"] for r in results.values() if r.get("rec")])
                  .values_list("pk", "owner_id"))
    by_ring = {}
    for pos in ordered:
        res = results[pos]
        rec = res.get("rec")
        reason = ""
        if res["status"] not in LOFT_STATUSES:
            reason = _("En disputa o anilla dudosa: no se puede añadir hasta que se resuelva.")
        elif rec and owners.get(rec["id"]) not in (None, user.pk):
            reason = _("Registrada por otro palomar.")
        row = by_ring.get(res["ring"])
        if row is None:
            row = by_ring[res["ring"]] = {"pos": pos, "labels": [], "ring": res["ring"],
                                          "name": res["label"] if res["label"] != res["ring"] else "",
                                          "checked": False, "reason": reason}
            rows.append(row)
        elif row["reason"] and not reason:  # la misma anilla en otro sitio sí se puede añadir
            row["pos"], row["reason"] = pos, ""
        row["labels"].append(position_label(pos))
    for row in rows[1:]:
        row["label"] = " · ".join(row.pop("labels"))
    return rows


@login_required
def case_detail(request, pk):
    dispute = get_object_or_404(Dispute.objects.select_related("pigeon", "upload__user"), pk=pk)
    role = cases.role_of(dispute, request.user)
    if role is None:
        raise Http404
    if request.method == "POST":
        action = request.POST.get("action", "message")
        ident = str(request.user.pk)
        try:
            if throttle.is_blocked("case", ident, settings.CASE_MESSAGES_PER_HOUR):
                raise cases.CaseError(_("Demasiados mensajes seguidos. Espera un rato."))
            throttle.hit("case", ident, 3600)
            if action == "message":
                cases.post_message(dispute, request.user, role, request.POST.get("body"))
            elif action == "summary" and role == "staff":
                cases.ai_summary(dispute, request.user)
            else:
                cases.do_action(dispute, request.user, action)
        except cases.CaseError as exc:
            messages.error(request, str(exc))
        except AIError:
            messages.error(request, _("No se pudo generar el resumen ahora."))
        return redirect("web:case", pk=dispute.pk)
    thread = dispute.messages.select_related("author")
    if role != "staff":
        thread = thread.filter(staff_only=False)
    rows = []
    for m in thread:
        if m.kind == "user":
            who = _("Tú") if m.author_id == request.user.pk else (m.author.public_name if m.author else "—")
        else:
            who = {"staff": "LoftProof", "system": _("Sistema"), "ai": _("Resumen con IA (solo equipo)")}[m.kind]
        rows.append({"m": m, "who": who, "mine": m.author_id == request.user.pk and m.kind in ("user", "staff")})
    return render(request, "web/case.html", {
        "dispute": dispute, "role": role, "rows": rows,
        "actions": cases.allowed_actions(dispute, role),
        "position": position_label(dispute.position),
        "issues": [describe(code, args) for _k, code, args in dispute.issues],
        "typo": cases.typo_suggestion(dispute),
        "parties": [dispute.upload.user.public_name] + list(dispute.notify_labels),
        "staff_due": dispute.staff_due_at, "staff_can_decide": dispute.staff_can_decide,
        "i_said_no": (role == "uploader" and dispute.uploader_no_agreement_at) or (role == "notified" and dispute.notified_no_agreement_at),
    })


@login_required
def upload_photo(request, public_id):
    upload = _upload_for(request, public_id)
    if not upload.photo:
        raise Http404
    response = FileResponse(upload.photo.open("rb"), content_type="image/jpeg")
    response["Cache-Control"] = "private, max-age=600"
    response["X-Robots-Tag"] = "noindex"
    return response


@login_required
@require_POST
def upload_discard(request, public_id):
    upload = _upload_for(request, public_id)
    if upload.status != PedigreeUpload.Status.SAVED:
        upload.status = PedigreeUpload.Status.DISCARDED
        upload.save(update_fields=["status"])
    return redirect("web:dashboard")


@require_POST
def switch_language(request):
    """Cambia de idioma y lleva a la misma página en el otro idioma (/ranking/ ↔ /en/ranking/).

    La de Django resuelve la dirección en el idioma activo, que aquí siempre es el español porque esta vista
    no lleva prefijo; desde /en/… no encontraría la página. Se resuelve en el idioma de la propia dirección."""
    origin = translation.get_language_from_path(urlsplit(request.POST.get("next", "")).path)
    with translation.override(origin or settings.LANGUAGE_CODE):
        return set_language(request)
