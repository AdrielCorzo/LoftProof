"""Guardar un pedigrí revisado: crea las palomas, abre disputas y aplica la regla de los 3 conflictos."""
from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from accounts.models import User
from ledger.services import append
from loft.models import LoftBird
from loft.services import request_claim, same_loft, take_ownership, track
from legal.models import PolicyVersion
from pigeons.lookup import find_pigeon
from pigeons.models import Pigeon
from pigeons.rings import ring_key, tidy_ring
from pigeons.scoring import refresh_family

from .models import POSITIONS, Dispute, PedigreeUpload
from .verify import AUTO, DISP, NEW, PEND, RING, canonical, verify_tree


ROOT = "root"  # la paloma principal en la lista «¿cuáles tienes en tu palomar?»
LOFT_STATUSES = (AUTO, PEND, NEW)  # las que se guardan como paloma; las dudosas y en disputa no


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


def save_upload(upload: PedigreeUpload, loft_positions=None) -> Pigeon:
    """Guarda el pedigrí revisado.

    loft_positions: las palomas que el criador marcó como suyas, en su palomar ("root" = la principal,
    "S", "D", "SS"…). Solo esas se añaden al palomar. Sin lista (None) se añade solo la principal.
    Deja en upload.loft_added / upload.loft_skipped las anillas añadidas y las que no se pudieron añadir."""
    upload.loft_added, upload.loft_skipped = [], []
    if upload.status == PedigreeUpload.Status.SAVED:
        return upload.saved_pigeon
    chosen = {ROOT} if loft_positions is None else {p for p in loft_positions if p == ROOT or p in POSITIONS}
    sent_to_review = False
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
            if not res or res["status"] not in LOFT_STATUSES:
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
        main.owner_label = user.loft_name.strip()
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
        if ROOT in chosen:
            LoftBird.objects.get_or_create(user=user, pigeon=main)
            upload.loft_added.append(main.ring_display)

        # Los antepasados que el criador tiene en su palomar. La misma paloma puede salir dos veces.
        seen = {main.pk}
        for pos in sorted(chosen - {ROOT}, key=lambda p: (len(p), p)):
            pigeon = pigeon_for(pos)
            if pigeon is None:  # anilla dudosa o en disputa: no se guardó
                upload.loft_skipped.append(results[pos]["ring"] if pos in results else pos)
                continue
            if pigeon.pk in seen:
                continue
            seen.add(pigeon.pk)
            if take_ownership(user, pigeon) == "other":  # es de otra cuenta: no entra en tu palomar
                upload.loft_skipped.append(pigeon.ring_display)
                continue
            track(user, pigeon)
            upload.loft_added.append(pigeon.ring_display)

        disputes = 0
        for pos, res in results.items():
            if res["status"] not in (RING, DISP):
                continue
            child = main if len(pos) == 1 else (pigeon_for(pos[:-1]) or main)
            dispute = Dispute.objects.create(
                upload=upload, pigeon=child, position=pos, declared_ring=res["ring"], kind=res["status"],
                issues=res["issues"],
                notify_labels=[u.public_name for u in User.objects.filter(pk__in=res["notify"])],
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
                sent_to_review = True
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

    from notify import emails
    from notify.services import notify

    from .cases import announce_new

    for dispute in new_disputes:
        announce_new(dispute)
    if sent_to_review:
        notify(user, lambda: emails.account_in_review("conflicts", user.strikes), url="/cuenta/", email=True)
    refresh_family(main)
    return main
