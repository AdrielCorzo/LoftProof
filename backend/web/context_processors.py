from django.conf import settings
from django.utils import timezone

from legal.models import PolicyVersion
from legal.services import pending_for


def site(request):
    pending = []
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated and not user.is_staff:
        pending = pending_for(user)
    return {
        "CONTACT_EMAIL": settings.CONTACT_EMAIL,
        "POLICY_KINDS": PolicyVersion.Kind.choices,
        "pending_policies": pending,
        "pending_policies_due": [p for p in pending if p.effective_date <= timezone.localdate()],
    }
