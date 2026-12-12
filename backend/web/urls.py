from django.contrib.auth.views import LogoutView, PasswordResetCompleteView, PasswordResetDoneView
from django.urls import path, register_converter

from . import views, views_credits, views_directory, views_loft, views_pairing
from .directory import CountryConverter, KindConverter

register_converter(KindConverter, "dirkind")
register_converter(CountryConverter, "cc")

app_name = "web"

urlpatterns = [
    path("", views.home, name="home"),
    path("ranking/", views.ranking_view, name="ranking"),
    path("pareja/<str:sire>/<str:dam>/", views.pair_detail, name="pair"),
    path("regiones/", views.regions_view, name="regions"),
    path("preguntas/", views.faq, name="faq"),
    # Directorio de one loft (/one-loft/) y de clubes (/clubes/): por país, estado y ciudad, y la ficha de cada uno.
    path("<dirkind:kind>/", views_directory.index, name="directory"),
    path("<dirkind:kind>/<cc:country>/", views_directory.index, name="directory_country"),
    path("<dirkind:kind>/<cc:country>/<slug:region>/", views_directory.index, name="directory_region"),
    path("<dirkind:kind>/<cc:country>/<slug:region>/<slug:city>/", views_directory.index, name="directory_city"),
    path("<dirkind:kind>/<slug:slug>/", views_directory.listing_detail, name="listing"),
    # El organizador, desde el enlace de su correo (sin cuenta) y con su cuenta.
    path("directorio/ficha/<str:token>/", views_directory.listing_manage, name="listing_manage"),
    path("directorio/ficha/<str:token>/acceso/", views_directory.listing_access, name="listing_access"),
    path("directorio/ficha/<str:token>/baja/", views_directory.listing_optout, name="listing_optout"),
    path("directorio/ficha/<str:token>/eliminar/", views_directory.listing_remove, name="listing_remove"),
    path("cuenta/directorio/<slug:slug>/", views_directory.listing_edit, name="listing_edit"),
    path("cuenta/registro/", views.signup, name="signup"),
    path("cuenta/entrar/", views.ThrottledLoginView.as_view(), name="login"),
    path("cuenta/salir/", LogoutView.as_view(), name="logout"),
    path("cuenta/recuperar/", views.ThrottledPasswordResetView.as_view(), name="password_reset"),
    path("cuenta/recuperar/enviado/", PasswordResetDoneView.as_view(template_name="web/password_reset_done.html"),
         name="password_reset_done"),
    path("cuenta/restablecer/<uidb64>/<token>/", views.PasswordChangedView.as_view(), name="password_reset_confirm"),
    path("cuenta/restablecer/listo/", PasswordResetCompleteView.as_view(template_name="web/password_reset_complete.html"),
         name="password_reset_complete"),
    path("cuenta/activar/reenviar/", views.resend_activation, name="resend_activation"),
    path("cuenta/activar/<str:token>/", views.activate, name="activate"),
    path("avisos/", views.notifications, name="notifications"),
    path("avisos/baja/<str:token>/", views.unsubscribe, name="unsubscribe"),
    path("cuenta/", views.dashboard, name="dashboard"),
    path("buscar/", views.search_view, name="search"),
    path("emparejar/", views_pairing.pairing_view, name="pairing"),
    path("politicas/aceptar/", views.accept_policies, name="accept_policies"),
    path("politicas/<str:kind>/", views.policy_detail, name="policy"),
    path("politicas/<str:kind>/v<int:version>/", views.policy_detail, name="policy_version"),
    path("subir/", views.upload_hub, name="upload"),
    path("pedigri/subir/", views.upload_start, name="upload_start"),
    path("pedigri/<uuid:public_id>/leyendo/", views.upload_wait, name="upload_wait"),
    path("pedigri/<uuid:public_id>/revisar/", views.upload_review, name="upload_review"),
    path("pedigri/<uuid:public_id>/resultado/", views.upload_result, name="upload_result"),
    path("pedigri/<uuid:public_id>/foto/", views.upload_photo, name="upload_photo"),
    path("pedigri/<uuid:public_id>/descartar/", views.upload_discard, name="upload_discard"),
    path("caso/<int:pk>/", views.case_detail, name="case"),
    path("paloma/<str:ring>/", views.pigeon_detail, name="pigeon"),
    path("paloma/<str:ring>/desbloquear/", views_credits.pigeon_unlock, name="pigeon_unlock"),
    path("paloma/<str:ring>/pedigri/", views_credits.pedigree_view, name="pedigree"),
    path("paloma/<str:ring>/pedigri.pdf", views_credits.pedigree_download, name="pedigree_pdf"),
    path("paloma/<str:ring>/foto/", views_credits.pigeon_photo, name="pigeon_photo"),
    path("paloma/<str:ring>/nota/", views_loft.pigeon_note, name="pigeon_note"),
    path("paloma/<str:ring>/editar/", views_loft.pigeon_edit, name="pigeon_edit"),
    path("paloma/<str:ring>/en-mi-palomar/", views_loft.pigeon_back_in_loft, name="pigeon_back"),
    # Créditos y pagos
    path("cuenta/creditos/", views_credits.credits_page, name="credits"),
    path("cuenta/creditos/comprar/", views_credits.credits_buy, name="credits_buy"),
    path("cuenta/creditos/pago/", views_credits.credits_return, name="credits_return"),
    path("verificar/", views_credits.verify_form, name="verify_form"),
    path("verificar/<str:code>/", views_credits.verify_pedigree, name="verify_pedigree"),
    # Palomar por años
    path("cuenta/palomar/", views_loft.seasons, name="seasons"),
    path("cuenta/palomar/exportar.csv", views_loft.loft_export, name="loft_export"),
    path("cuenta/palomar/<int:year>/", views_loft.season_detail, name="season"),
    path("cuenta/palomar/<int:year>/exportar.csv", views_loft.season_export, name="season_export"),
    path("cuenta/palomar/<int:year>/paloma/", views_loft.season_add_bird, name="season_add_bird"),
    path("cuenta/palomar/<int:year>/pareja/", views_loft.season_add_pair, name="season_add_pair"),
    path("cuenta/palomar/<int:year>/pareja/<int:pk>/pichones/", views_loft.pair_add_young, name="pair_add_young"),
    path("cuenta/palomar/<int:year>/pareja/<int:pk>/borrar/", views_loft.pair_remove, name="pair_remove"),
    path("cuenta/palomar/<int:year>/quitar/<int:pk>/", views_loft.season_remove_bird, name="season_remove_bird"),
    path("cuenta/palomar/<int:year>/anillas/", views_loft.season_add_series, name="season_add_series"),
    path("cuenta/palomar/<int:year>/anillas/<int:pk>/borrar/", views_loft.season_remove_series,
         name="season_remove_series"),
    path("cuenta/palomar/<int:year>/foto/", views_loft.record_upload, name="record_upload"),
    path("cuenta/palomar/foto/<uuid:public_id>/", views_loft.record_review, name="record_review"),
    path("cuenta/palomar/foto/<uuid:public_id>/leyendo/", views_loft.record_wait, name="record_wait"),
    path("cuenta/palomar/foto/<uuid:public_id>/imagen/", views_loft.record_photo, name="record_photo"),
    path("cuenta/palomar/foto/<uuid:public_id>/descartar/", views_loft.record_discard, name="record_discard"),
]
