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

    def index(self, request, extra_context=None):
        context = {"lp": dashboard(request)}
        context.update(extra_context or {})
        return super().index(request, context)
