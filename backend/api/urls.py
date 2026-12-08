"""Rutas de /api/v1/. Contrato completo en docs/API.md."""
from django.urls import path, re_path

from . import views_account as account
from . import views_auth as auth
from . import views_loft as loft
from . import views_pedigrees as pedigrees
from . import views_pigeons as pigeons
from . import views_public as public
from .http import endpoint, error

app_name = "api"


@endpoint(("GET", "POST", "PATCH", "DELETE"))
def not_found(request, rest=""):
    return error(404, "not_found", "Not found")


urlpatterns = [
    # Cuenta
    path("auth/csrf/", auth.csrf, name="csrf"),
    path("auth/me/", auth.me, name="me"),
    path("auth/login/", auth.login_view, name="login"),
    path("auth/logout/", auth.logout_view, name="logout"),
    path("auth/signup/", auth.signup, name="signup"),
    path("auth/activate/", auth.activate, name="activate"),
    path("auth/activate/resend/", auth.resend_activation, name="resend_activation"),
    path("auth/password/reset/", auth.password_reset, name="password_reset"),
    path("auth/password/reset/confirm/", auth.password_reset_confirm, name="password_reset_confirm"),
    path("auth/policies/", auth.policies_pending, name="policies_pending"),
    path("auth/policies/accept/", auth.policies_accept, name="policies_accept"),
    # Público
    path("home/", public.home, name="home"),
    path("regions/", public.regions, name="regions"),
    path("ranking/pairs/", public.ranking_pairs, name="ranking_pairs"),
    path("ranking/young/", public.ranking_young, name="ranking_young"),
    path("pairs/<str:sire>/<str:dam>/", public.pair_detail, name="pair"),
    path("faq/", public.faq, name="faq"),
    path("policies/<str:kind>/", public.policy, name="policy"),
    path("verify/<str:code>/", public.verify, name="verify"),
    # Palomas
    path("pigeons/", pigeons.search_view, name="pigeons"),
    path("pigeons/<str:ring>/", public.pigeon_detail, name="pigeon"),
    path("pigeons/<str:ring>/edit/", pigeons.edit, name="pigeon_edit"),
    path("pigeons/<str:ring>/unlock/", pigeons.unlock, name="pigeon_unlock"),
    path("pigeons/<str:ring>/full/", pigeons.full, name="pigeon_full"),
    path("pigeons/<str:ring>/pedigree/", pigeons.pedigree, name="pigeon_pedigree"),
    path("pigeons/<str:ring>/pedigree/pdf/", pigeons.pedigree_pdf_view, name="pigeon_pedigree_pdf"),
    path("pigeons/<str:ring>/photo/", pigeons.photo, name="pigeon_photo"),
    path("pigeons/<str:ring>/notes/", pigeons.notes, name="pigeon_notes"),
    path("pigeons/<str:ring>/back-in-loft/", pigeons.back_in_loft, name="pigeon_back"),
    # Mi palomar
    path("loft/seasons/", loft.seasons, name="seasons"),
    path("loft/seasons/<int:year>/", loft.season_detail, name="season"),
    path("loft/seasons/<int:year>/birds/", loft.add_bird, name="season_birds"),
    path("loft/seasons/<int:year>/birds/<int:pk>/", loft.remove_bird, name="season_bird"),
    path("loft/seasons/<int:year>/pairs/", loft.add_pair, name="season_pairs"),
    path("loft/seasons/<int:year>/pairs/<int:pk>/", loft.remove_pair, name="season_pair"),
    path("loft/seasons/<int:year>/pairs/<int:pk>/young/", loft.add_young, name="season_pair_young"),
    path("loft/seasons/<int:year>/ring-series/", loft.add_series, name="season_series"),
    path("loft/seasons/<int:year>/ring-series/<int:pk>/", loft.remove_series, name="season_series_item"),
    path("loft/seasons/<int:year>/records/", loft.record_upload, name="record_upload"),
    path("loft/records/<uuid:public_id>/", loft.record_detail, name="record"),
    path("loft/records/<uuid:public_id>/photo/", loft.record_photo, name="record_photo"),
    path("loft/records/<uuid:public_id>/confirm/", loft.record_confirm, name="record_confirm"),
    path("loft/records/<uuid:public_id>/discard/", loft.record_discard, name="record_discard"),
    path("loft/history/", loft.history, name="history"),
    # Pedigríes
    path("pedigrees/uploads/", pedigrees.uploads, name="uploads"),
    path("pedigrees/uploads/<uuid:public_id>/", pedigrees.upload_detail, name="upload"),
    path("pedigrees/uploads/<uuid:public_id>/manual/", pedigrees.upload_manual, name="upload_manual"),
    path("pedigrees/uploads/<uuid:public_id>/review/", pedigrees.upload_review, name="upload_review"),
    path("pedigrees/uploads/<uuid:public_id>/save/", pedigrees.upload_save, name="upload_save"),
    path("pedigrees/uploads/<uuid:public_id>/discard/", pedigrees.upload_discard, name="upload_discard"),
    path("pedigrees/uploads/<uuid:public_id>/photo/", pedigrees.upload_photo, name="upload_photo"),
    # Disputas, avisos, créditos y emparejar
    path("disputes/", account.disputes, name="disputes"),
    path("disputes/<int:pk>/", account.dispute_detail, name="dispute"),
    path("disputes/<int:pk>/messages/", account.dispute_message, name="dispute_messages"),
    path("disputes/<int:pk>/actions/", account.dispute_action, name="dispute_actions"),
    path("notifications/", account.notifications, name="notifications"),
    path("notifications/read/", account.notifications_read, name="notifications_read"),
    path("notifications/preferences/", account.notification_preferences, name="notification_preferences"),
    path("credits/", account.credits_view, name="credits"),
    path("credits/checkout/", account.credits_checkout, name="credits_checkout"),
    path("pairing/", account.pairing_view, name="pairing"),
    re_path(r"^(?P<rest>.*)$", not_found),
]
