"""Lista de inscritos de un one loft: qué palomas inscritas tienen padre y madre en LoftProof.

El organizador sube un Excel o CSV por temporada desde su ficha (anilla y palomar; lo demás se ignora). Cada
anilla se busca en el registro, también por sus variantes guardadas. El informe se calcula al abrirlo, así que
las palomas que sus dueños declaran después aparecen ya con sus padres.

A los dueños con cuenta de las palomas inscritas sin padre o madre se les avisa una sola vez por temporada y
ficha (aviso en la web y correo, con todas sus palomas en el mismo mensaje). A los palomeros sin cuenta no les
escribimos: el organizador tiene en su ficha el mensaje para enviarles.
"""
from collections import defaultdict
from datetime import timedelta

from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from ledger.services import append
from notify import emails
from notify.services import notify
from pigeons.models import Pigeon, RingAlias
from pigeons.rings import ring_key

from .models import Entry, EntryList

MISSING, NO_PARENTS, PARENTS = "missing", "no_parents", "parents"


def lists_today(listing):
    since = timezone.now() - timedelta(days=1)
    return listing.entry_lists.filter(created_at__gte=since).count()


@transaction.atomic
def save_list(listing, user, season, rows, filename):
    """Guarda la lista (una fila por anilla, sin repetir) y avisa a los dueños con cuenta que faltan."""
    entry_list = EntryList.objects.create(listing=listing, season=season, uploaded_by=user,
                                          original_name=filename[:200])
    seen, entries = set(), []
    for row in rows:
        key = ring_key(row.ring)
        if key and key in seen:
            continue
        seen.add(key)
        entries.append(Entry(entry_list=entry_list, ring=row.ring.strip()[:60], ring_key=key[:60],
                             loft=row.loft.strip()[:120]))
    Entry.objects.bulk_create(entries)
    entry_list.rows = len(entries)
    entry_list.save(update_fields=["rows"])
    relink(entry_list)
    append(action="directory.entries.upload", actor=user, object_type=entry_list._meta.label,
           object_id=str(entry_list.pk),
           summary=f"«{listing.name}» subió su lista de inscritos de {season}: {len(entries)} palomas")
    entry_list.owners_notified = notify_owners(entry_list)
    entry_list.save(update_fields=["owners_notified"])
    return entry_list


def relink(entry_list):
    """Busca en el registro las anillas que todavía no tienen paloma (por su clave o por una variante)."""
    pending = {entry.ring_key: entry for entry in entry_list.entries.filter(pigeon__isnull=True).exclude(ring_key="")}
    if not pending:
        return
    found = dict(Pigeon.objects.filter(ring__in=pending).values_list("ring", "pk"))
    for key, pigeon_id in RingAlias.objects.filter(key__in=pending).values_list("key", "pigeon_id"):
        found.setdefault(key, pigeon_id)
    for key, pigeon_id in found.items():
        Entry.objects.filter(pk=pending[key].pk).update(pigeon_id=pigeon_id)


def status_of(entry):
    if entry.pigeon_id is None:
        return MISSING
    return PARENTS if entry.pigeon.sire_id and entry.pigeon.dam_id else NO_PARENTS


def report(entry_list):
    """Cuántas tienen padres, cuántas no y cuáles faltan, por palomar. Solo dice si hay padre y madre: quiénes son
    se ve en la ficha de cada paloma, con las reglas de siempre."""
    relink(entry_list)
    counts = {PARENTS: 0, NO_PARENTS: 0, MISSING: 0}
    lofts = defaultdict(list)
    for entry in entry_list.entries.select_related("pigeon"):
        status = status_of(entry)
        counts[status] += 1
        if status != PARENTS:
            lofts[entry.loft or "—"].append((entry.ring, status))
    total = sum(counts.values())
    return {"counts": counts, "total": total,
            "percent": round(100 * counts[PARENTS] / total) if total else 0,
            "lofts": sorted(lofts.items(), key=lambda item: item[0].lower())}


def notify_owners(entry_list):
    """Avisa a cada dueño con cuenta de sus palomas inscritas sin padre o madre. Devuelve a cuántos."""
    from . import services

    listing = entry_list.listing
    done = set(Entry.objects.filter(entry_list__listing=listing, entry_list__season=entry_list.season,
                                    notified_at__isnull=False).values_list("pigeon_id", flat=True))
    by_owner = defaultdict(list)
    for entry in entry_list.entries.select_related("pigeon__owner").filter(pigeon__owner__isnull=False):
        pigeon = entry.pigeon
        if (pigeon.sire_id and pigeon.dam_id) or pigeon.pk in done or not pigeon.owner.is_active:
            continue
        by_owner[pigeon.owner].append(entry)
    deadline = services.pedigree_deadline(listing)
    for owner, owned in by_owner.items():
        rings = ", ".join(entry.pigeon.ring_display for entry in owned[:20])
        more = len(owned) - 20 if len(owned) > 20 else 0
        when = deadline.date if deadline else None
        notify(owner, lambda: emails.entry_without_parents(listing.name, rings, more, when),
               url=reverse("web:seasons"), email=True, button=emails.BUTTON_DECLARE)
        Entry.objects.filter(pk__in=[entry.pk for entry in owned]).update(notified_at=timezone.now())
    return len(by_owner)
