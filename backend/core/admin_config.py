from django.contrib.admin.apps import AdminConfig


class LoftProofAdminConfig(AdminConfig):
    """Hace que todo el proyecto use el panel de LoftProof (categorías, portada y tema propios)."""

    default_site = "core.admin_site.LoftProofAdminSite"
