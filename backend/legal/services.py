from django.db import transaction
from django.utils import timezone

from ledger.services import append

from .models import PolicyAcceptance, PolicyVersion


def publish(policy: PolicyVersion, by=None) -> PolicyVersion:
    if policy.is_published:
        return policy
    with transaction.atomic():
        policy.published_at = timezone.now()
        policy.published_by = by if getattr(by, "pk", None) else None
        policy.save(_publishing=True, update_fields=["published_at", "published_by"])
        append(
            action="policy.publish",
            actor=policy.published_by,
            object_type=policy._meta.label,
            object_id=str(policy.pk),
            summary=f"Publicó «{policy.title_es}» v{policy.version}"
            + (": exige nueva aceptación" if policy.requires_acceptance else ""),
            data={"kind": policy.kind, "version": policy.version, "text_hash": policy.text_hash},
        )
    return policy


def new_draft_from(policy: PolicyVersion) -> PolicyVersion:
    latest = PolicyVersion.objects.filter(kind=policy.kind).order_by("-version").first()
    return PolicyVersion.objects.create(
        kind=policy.kind,
        version=latest.version + 1,
        title_es=policy.title_es,
        title_en=policy.title_en,
        body_es=policy.body_es,
        body_en=policy.body_en,
        effective_date=timezone.localdate(),
        requires_acceptance=False,
    )


def pending_for(user):
    """Políticas cuya versión vigente con aceptación obligatoria la cuenta todavía no aceptó."""
    pending = []
    for kind in PolicyVersion.Kind.values:
        required = (
            PolicyVersion.objects.filter(kind=kind, published_at__isnull=False, requires_acceptance=True)
            .order_by("-version")
            .first()
        )
        if not required:
            continue
        accepted = PolicyAcceptance.objects.filter(
            user=user, policy__kind=kind, policy__version__gte=required.version
        ).exists()
        if not accepted:
            pending.append(PolicyVersion.current(kind))
    return pending


def accept(user, policy: PolicyVersion, ip=None, user_agent="") -> PolicyAcceptance:
    with transaction.atomic():
        acceptance, created = PolicyAcceptance.objects.get_or_create(
            user=user,
            policy=policy,
            defaults={"ip_address": ip, "user_agent": (user_agent or "")[:300], "text_hash": policy.text_hash},
        )
        if created:
            append(
                action="policy.accept",
                actor=user,
                object_type=policy._meta.label,
                object_id=str(policy.pk),
                summary=f"Aceptó «{policy.title_es}» v{policy.version}",
                data={"kind": policy.kind, "version": policy.version, "text_hash": acceptance.text_hash},
            )
    return acceptance
