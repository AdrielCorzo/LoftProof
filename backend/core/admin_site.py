from django.conf import settings
from django.contrib import messages
from django.contrib.admin import AdminSite

from .admin_categories import CATEGORIES, OTHER
from .admin_dashboard import dashboard


class LoftProofAdminSite(AdminSite):
    site_header = "LoftProof · Administración"
    site_title = "LoftProof"
    index_title = "Panel"
    enable_nav_sidebar = True

    def get_app_list(self, request, app_label=None):
        """Agrupa los modelos por categorías de LoftProof en vez de por app de Django.
        Solo incluye lo que el usuario tiene permiso de ver (lo filtra Django antes)."""
        if app_label:
            return super().get_app_list(request, app_label)
        available = {}
        for app in self._build_app_dict(request).values():
            for model in app["models"]:
                available[f'{app["app_label"]}.{model["object_name"]}'] = model
        used, result = set(), []

        def block(category, rows):
            return {
                "name": category.title, "app_label": category.key, "app_url": "", "has_module_perms": True,
                "models": rows, "icon": category.icon, "description": category.description,
                "soon": category.soon if request.user.is_superuser else (),
            }

        for category in CATEGORIES:
            rows = []
            for key, help_text in category.models:
                if key in available:
                    rows.append({**available[key], "help": help_text})
                    used.add(key)
            if rows:
                result.append(block(category, rows))
        rest = [model for key, model in sorted(available.items()) if key not in used]
        if rest:
            result.append(block(OTHER, [{**m, "help": ""} for m in rest]))
        return result

    def has_permission(self, request):
        """Solo entra el administrador (superusuario). Con ADMIN_SUPERUSER_ONLY=0 también entra el equipo
        con acceso al panel, cada uno con sus permisos. Un criador nunca entra: no tiene acceso al panel."""
        user = request.user
        if not (user.is_active and user.is_staff):
            return False
        return user.is_superuser or not settings.ADMIN_SUPERUSER_ONLY

    def login(self, request, extra_context=None):
        """Mismo límite de intentos que la web: 5 fallos por email y conexión, 15 minutos de espera."""
        from web import throttle

        if request.method == "POST":
            email = (request.POST.get("username") or "").strip().lower()
            ip = throttle.client_ip(request)
            ident = f"admin|{email}|{ip}"
            if (throttle.is_blocked("admin_login", ident, settings.LOGIN_ATTEMPTS_LIMIT)
                    or throttle.is_blocked("admin_login_ip", ip, settings.LOGIN_FAILURES_PER_IP)):
                messages.error(request, "Demasiados intentos. Espera 15 minutos.")
                request.method = "GET"
                return super().login(request, extra_context)
            response = super().login(request, extra_context)
            if request.user.is_authenticated and self.has_permission(request):
                throttle.reset("admin_login", ident)
            else:
                throttle.hit("admin_login", ident, 15 * 60)
                throttle.hit("admin_login_ip", ip, 15 * 60)
            return response
        return super().login(request, extra_context)

    def index(self, request, extra_context=None):
        context = {"lp": dashboard(request)}
        context.update(extra_context or {})
        return super().index(request, context)
