from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.contrib import admin
from django.contrib.sitemaps import views as sitemap_views
from django.urls import include, path
from django.views.decorators.cache import cache_page

from core import views as core_views
from web import views as web_views
from web import views_credits, views_seo
from web.sitemaps import SITEMAPS

SITEMAP_CACHE = 3600  # una hora: con millones de fichas no se regenera en cada visita de un buscador

# Sin idioma en la dirección: no son páginas, o las lee una máquina.
urlpatterns = [
    path("healthz", core_views.healthz, name="healthz"),
    path("robots.txt", views_seo.robots_txt, name="robots"),
    path("llms.txt", views_seo.llms_txt, name="llms"),
    path("sitemap.xml", cache_page(SITEMAP_CACHE)(sitemap_views.index),
         {"sitemaps": SITEMAPS, "sitemap_url_name": "sitemap_section"}, name="sitemap"),
    path("sitemap-<str:section>.xml", cache_page(SITEMAP_CACHE)(sitemap_views.sitemap), {"sitemaps": SITEMAPS},
         name="sitemap_section"),
    path("favicon.ico", views_seo.favicon, name="favicon"),
    path("pagos/stripe/webhook/", views_credits.stripe_webhook, name="stripe_webhook"),
    path("i18n/setlang/", web_views.switch_language, name="set_language"),
    path("api/v1/", include("api.urls")),
    path(settings.ADMIN_URL, admin.site.urls),
]

# El español va en la raíz (/ranking/) y el inglés bajo /en/ (/en/ranking/).
urlpatterns += i18n_patterns(
    path("", include("web.urls")),
    prefix_default_language=False,
)

handler400 = "web.views.bad_request"
handler403 = "web.views.permission_denied"
handler404 = "web.views.page_not_found"
handler500 = "web.views.server_error"
