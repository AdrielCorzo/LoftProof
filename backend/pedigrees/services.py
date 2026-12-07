"""Guardar un pedigrí revisado: crea las palomas, abre disputas y aplica la regla de los 3 conflictos."""
from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from accounts.models import User
from ledger.services import append
from loft.models import LoftBird
from loft.services import request_claim, same_loft
from legal.models import PolicyVersion
from pigeons.lookup import find_pigeon
from pigeons.models import Pigeon
from pigeons.rings import ring_key, tidy_ring
from pigeons.scoring import refresh_family

from .models import Dispute, PedigreeUpload
from .verify import AUTO, DISP, NEW, PEND, RING, canonical, verify_tree


class SaveError(Exception):
    pass


def _printed(node: dict, key: str) -> str:
    """La anilla tal como la confirmó el criador al revisar el pedigrí (si no cambia nada, vacío)."""
    text = tidy_ring(node.get("text") or node.get("raw") or "")
    return text if text and ring_key(text) == key and text != key else ""


def root_ring_problem(ring: str, user) -> str | None:
    """¿Se puede registrar esta anilla como paloma de esta cuenta?"""
    existing = find_pigeon(ring)
    if not existing:
        return None
    if existing.owner_id and existing.owner_id != user.pk:
        return _("Esa anilla ya está registrada por otro palomar. Si es tuya, abre una disputa desde su ficha.")
    if not existing.owner_id and existing.owner_label and not same_loft(existing.owner_label, user):
        # Paloma importada de resultados a nombre de otro palomar: decide un administrador.
        request_claim(user, existing)
        return _("Esa anilla figura en los resultados a nombre de «%(loft)s». Enviamos un pedido para que un "
                 "administrador compruebe que es tuya; cuando lo apruebe podrás subir su pedigrí.") % {
            "loft": existing.owner_label}
    if existing.sire_id or existing.dam_id:
        return _("Esa anilla ya tiene padres registrados.")
    return None  # existe sin dueño ni padres (p. ej. importada de resultados): se puede reclamar


def save_upload(upload: PedigreeUpload) -> Pigeon:
    if upload.status == PedigreeUpload.Status.SAVED:
        return upload.saved_pigeon
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=upload.user_id)
        if not user.can_upload:
            raise SaveError(_("Tu cuenta está en revisión: no puedes guardar pedigríes hasta que un administrador la revise."))
        root = upload.root
        ring = canonical(root["ring"])
        problem = root_ring_problem(ring, user)
        if problem:
            raise SaveError(problem)

        # Se vuelve a verificar al guardar: el registro pudo cambiar desde la revisión.
        results = verify_tree(root, upload.nodes, user)
        created: dict[str, Pigeon] = {}

        def pigeon_for(pos):
            res = results.get(pos)
            if not res or res["status"] not in (AUTO, PEND, NEW):
                return None
            if res["rec"]:
                return Pigeon.objects.get(pk=res["rec"]["id"])
            return created.get(pos)

        for pos in sorted((p for p, r in results.items() if r["status"] == NEW), key=len, reverse=True):
            res = results[pos]
            node = upload.nodes[pos]
            pigeon = Pigeon.objects.filter(ring=res["ring"]).first()
            if pigeon is None:
                pigeon = Pigeon(ring=res["ring"], ring_raw=_printed(node, res["ring"]), name=node.get("name", "")[:120],
                                sex=res["role"], link_status=Pigeon.LinkStatus.PENDING)
                pigeon.sire = pigeon_for(pos + "S")
                pigeon.dam = pigeon_for(pos + "D")
                pigeon.save()
            created[pos] = pigeon

        all_auto = all(results.get(p) is None or results[p]["status"] == AUTO for p in ("S", "D"))
        terms = PolicyVersion.current(PolicyVersion.Kind.TERMS)
        now = timezone.now()
        main = Pigeon.objects.filter(ring=ring).first() or Pigeon(ring=ring)
        if not main.ring_raw:
            main.ring_raw = _printed(root, ring)
        main.owner = user
        main.owner_label = user.display_name
        main.name = root.get("name", "")[:120] or main.name
        main.sex = root.get("sex") or main.sex
        if str(root.get("year") or "").isdigit():
            main.year = int(root["year"])
        main.sire = pigeon_for("S")
        main.dam = pigeon_for("D")
        main.link_status = Pigeon.LinkStatus.VERIFIED if all_auto else Pigeon.LinkStatus.PENDING
        main.attested_by = user
        main.attested_at = upload.attested_at or now
        main.attested_terms_version = terms.version if terms else None
        main.save()
        LoftBird.objects.get_or_create(user=user, pigeon=main)

        disputes = 0
        for pos, res in results.items():
            if res["status"] not in (RING, DISP):
                continue
            child = main if len(pos) == 1 else (pigeon_for(pos[:-1]) or main)
            dispute = Dispute.objects.create(
                upload=upload, pigeon=child, position=pos, declared_ring=res["ring"], kind=res["status"],
                issues=res["issues"],
                notify_labels=[u.display_name for u in User.objects.filter(pk__in=res["notify"])],
            )
            dispute.notify.set(res["notify"])
            if res["status"] == DISP:
                disputes += 1

        append(
            action="pedigree.attest",
            actor=user,
            object_type=main._meta.label,
            object_id=str(main.pk),
            summary=f"Declaró bajo su responsabilidad que el pedigrí de {main.ring} es verdadero"
            + (f" (Términos v{main.attested_terms_version})" if main.attested_terms_version else ""),
            data={"upload": str(upload.public_id), "terms_version": main.attested_terms_version},
        )
        counts = {s: sum(1 for r in results.values() if r["status"] == s) for s in (AUTO, PEND, NEW, RING, DISP)}
        append(
            action="pedigree.upload",
            actor=user,
            object_type=main._meta.label,
            object_id=str(main.pk),
            summary=f"Pedigrí guardado para {main.ring}: {len(results)} antepasados, "
            f"{counts[AUTO]} verificados solos, {counts[DISP]} en disputa",
            data={"upload": str(upload.public_id), "counts": counts},
        )

        if disputes:
            user.strikes += 1
            fields = ["strikes"]
            if user.strikes >= User.STRIKE_LIMIT and user.status == User.Status.ACTIVE:
                user.status = User.Status.REVIEW
                fields.append("status")
                append(
                    action="account.review",
                    actor_label="Sistema",
                    object_type=user._meta.label,
                    object_id=str(user.pk),
                    summary=f"Cuenta {user.display_name} detenida automáticamente: {user.strikes} pedigríes "
                    "en conflicto con registros verificados. Pasa a revisión humana.",
                    data={"strikes": user.strikes},
                )
            user.save(update_fields=fields)

        new_disputes = list(Dispute.objects.filter(upload=upload))
        upload.verification = results
        upload.status = PedigreeUpload.Status.SAVED
        upload.saved_pigeon = main
        upload.save(update_fields=["verification", "status", "saved_pigeon"])

    from .cases import announce_new

    for dispute in new_disputes:
        announce_new(dispute)
    refresh_family(main)
    return main
