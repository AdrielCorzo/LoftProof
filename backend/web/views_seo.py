from django.conf import settings
from django.contrib.staticfiles.storage import staticfiles_storage
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET

from legal.models import PolicyVersion

PRIVATE = ["/cuenta/$", "/cuenta/palomar/", "/cuenta/creditos/", "/pedigri/", "/avisos/", "/pagos/", "/caso/",
           "/paloma/", "/pareja/", "/buscar/"]


@require_GET
@cache_control(max_age=3600)
def robots_txt(request):
    lines = ["User-agent: *"] + [f"Disallow: {path}" for path in PRIVATE]
    lines += ["", f"Sitemap: {request.build_absolute_uri(reverse('web:sitemap'))}", ""]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")


@require_GET
@cache_control(max_age=3600)
def sitemap_xml(request):
    paths = [reverse("web:home"), reverse("web:ranking"), reverse("web:faq"), reverse("web:verify_form")]
    if settings.SIGNUP_OPEN:
        paths.append(reverse("web:signup"))
    published = PolicyVersion.objects.filter(published_at__isnull=False).values_list("kind", flat=True).distinct()
    paths += [reverse("web:policy", args=[kind]) for kind in ("terms", "privacy", "sources") if kind in set(published)]
    urls = "".join(f"<url><loc>{request.build_absolute_uri(p)}</loc></url>" for p in paths)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")


def favicon(request):
    return redirect(staticfiles_storage.url("img/favicon.ico"), permanent=True)
