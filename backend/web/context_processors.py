from django.conf import settings
from django.urls import translate_url
from django.utils import timezone

from legal.models import PolicyVersion
from legal.services import pending_for

from . import menu, seo


# Qué parte del menú se marca como actual según la página (nombre de la ruta en web/urls.py).
NAV_SECTIONS = {
    "loft": {"dashboard", "seasons", "season", "season_add_bird", "season_add_pair", "pair_add_young", "pair_remove",
             "season_remove_bird", "record_upload", "record_review", "record_wait", "record_photo", "record_discard"},
    "search": {"search", "pigeon", "pedigree"},
    "pairing": {"pairing"},
    "upload": {"upload", "upload_start", "upload_wait", "upload_review", "upload_result", "upload_photo"},
    "ranking": {"ranking", "pair"},
    "notifications": {"notifications"},
    "credits": {"credits", "credits_buy", "credits_return"},
}
DIRECTORY_ROUTES = {"directory", "directory_country", "directory_region", "directory_city", "listing"}


def nav_active(request):
    match = getattr(request, "resolver_match", None)
    name = match.url_name if match is not None else None
    if name in DIRECTORY_ROUTES:  # /one-loft/… o /clubes/…: se marca el directorio que se está viendo
        return match.kwargs.get("kind", "")
    return next((section for section, names in NAV_SECTIONS.items() if name in names), "")


def site(request):
    pending, unread, my_listings = [], 0, []
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        unread = user.notifications.filter(read_at__isnull=True).count()
        # Fichas del directorio que gestiona esta cuenta (organizadores de un one loft o de un club).
        my_listings = list(user.listings.exclude(status="removed").only("name", "slug").order_by("id")[:5])
        if not user.is_staff:
            pending = pending_for(user)
    indexable = seo.is_indexable(request)
    seo_title, seo_description = seo.page_meta(request) if indexable else (None, None)
    return {
        "nav_active": nav_active(request),
        "robots": seo.robots_value(request),
        "indexable": indexable,
        "canonical": request.build_absolute_uri(request.path) if indexable else "",
        "hreflang": seo.alternates(request, settings.LANGUAGES) if indexable else [],
        "x_default": (request.build_absolute_uri(translate_url(request.path, settings.LANGUAGE_CODE))
                      if indexable else ""),
        "seo_title": seo_title,
        "seo_description": seo_description,
        "og_image": seo.absolute_static(request, "img/og-image.png"),
        "CONTACT_EMAIL": settings.CONTACT_EMAIL,
        "POLICY_KINDS": PolicyVersion.Kind.choices,
        "unread_notifications": unread,
        "my_listings": my_listings,
        "general_menu": menu.sections(request),
        "needs_activation": bool(user is not None and user.is_authenticated and settings.EMAIL_VERIFICATION_REQUIRED
                                 and not user.email_verified),
        "pending_policies": pending,
        "pending_policies_due": [p for p in pending if p.effective_date <= timezone.localdate()],
    }
