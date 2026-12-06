from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "web"

urlpatterns = [
    path("", views.home, name="home"),
    path("cuenta/registro/", views.signup, name="signup"),
    path("cuenta/entrar/", views.ThrottledLoginView.as_view(), name="login"),
    path("cuenta/salir/", LogoutView.as_view(), name="logout"),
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
]
