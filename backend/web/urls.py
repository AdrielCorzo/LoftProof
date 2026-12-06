from django.contrib.auth.views import (LogoutView, PasswordResetCompleteView, PasswordResetConfirmView,
                                       PasswordResetDoneView)
from django.urls import path

from . import views, views_loft

app_name = "web"

urlpatterns = [
    path("", views.home, name="home"),
    path("cuenta/registro/", views.signup, name="signup"),
    path("cuenta/entrar/", views.ThrottledLoginView.as_view(), name="login"),
    path("cuenta/salir/", LogoutView.as_view(), name="logout"),
    path("cuenta/recuperar/", views.ThrottledPasswordResetView.as_view(), name="password_reset"),
    path("cuenta/recuperar/enviado/", PasswordResetDoneView.as_view(template_name="web/password_reset_done.html"),
         name="password_reset_done"),
    path("cuenta/restablecer/<uidb64>/<token>/",
         PasswordResetConfirmView.as_view(template_name="web/password_reset_confirm.html",
                                          success_url="/cuenta/restablecer/listo/"), name="password_reset_confirm"),
    path("cuenta/restablecer/listo/", PasswordResetCompleteView.as_view(template_name="web/password_reset_complete.html"),
         name="password_reset_complete"),
    path("cuenta/activar/reenviar/", views.resend_activation, name="resend_activation"),
    path("cuenta/activar/<str:token>/", views.activate, name="activate"),
    path("avisos/", views.notifications, name="notifications"),
    path("avisos/baja/<str:token>/", views.unsubscribe, name="unsubscribe"),
    path("cuenta/", views.dashboard, name="dashboard"),
    path("buscar/", views.search_view, name="search"),
    path("politicas/aceptar/", views.accept_policies, name="accept_policies"),
    path("politicas/<str:kind>/", views.policy_detail, name="policy"),
    path("politicas/<str:kind>/v<int:version>/", views.policy_detail, name="policy_version"),
    path("pedigri/subir/", views.upload_start, name="upload_start"),
    path("pedigri/<uuid:public_id>/revisar/", views.upload_review, name="upload_review"),
    path("pedigri/<uuid:public_id>/resultado/", views.upload_result, name="upload_result"),
    path("pedigri/<uuid:public_id>/foto/", views.upload_photo, name="upload_photo"),
    path("pedigri/<uuid:public_id>/descartar/", views.upload_discard, name="upload_discard"),
    path("caso/<int:pk>/", views.case_detail, name="case"),
    path("paloma/<str:ring>/", views.pigeon_detail, name="pigeon"),
    path("paloma/<str:ring>/nota/", views_loft.pigeon_note, name="pigeon_note"),
    path("paloma/<str:ring>/en-mi-palomar/", views_loft.pigeon_back_in_loft, name="pigeon_back"),
    # Palomar por años
    path("cuenta/palomar/", views_loft.seasons, name="seasons"),
    path("cuenta/palomar/<int:year>/", views_loft.season_detail, name="season"),
    path("cuenta/palomar/<int:year>/paloma/", views_loft.season_add_bird, name="season_add_bird"),
    path("cuenta/palomar/<int:year>/pareja/", views_loft.season_add_pair, name="season_add_pair"),
    path("cuenta/palomar/<int:year>/pareja/<int:pk>/pichones/", views_loft.pair_add_young, name="pair_add_young"),
    path("cuenta/palomar/<int:year>/pareja/<int:pk>/borrar/", views_loft.pair_remove, name="pair_remove"),
    path("cuenta/palomar/<int:year>/quitar/<int:pk>/", views_loft.season_remove_bird, name="season_remove_bird"),
    path("cuenta/palomar/<int:year>/foto/", views_loft.record_upload, name="record_upload"),
    path("cuenta/palomar/foto/<uuid:public_id>/", views_loft.record_review, name="record_review"),
    path("cuenta/palomar/foto/<uuid:public_id>/imagen/", views_loft.record_photo, name="record_photo"),
    path("cuenta/palomar/foto/<uuid:public_id>/descartar/", views_loft.record_discard, name="record_discard"),
]
