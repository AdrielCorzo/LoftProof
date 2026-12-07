"""Verificación de un pedigrí subido contra lo que ya está en LoftProof.

Mismo criterio que el prototipo (verifyTree). Para cada antepasado:
- auto: se verifica solo (vínculo ya verificado, declaración del criador, padres propios).
- pend: la anilla existe pero el vínculo aún no tiene prueba → cuenta a la mitad.
- new:  anilla nueva en el sistema.
- ring: anilla dudosa (formato, edad imposible, posible error de lectura).
- disp: choca con el registro (otro padre registrado, sexo opuesto, declaración del criador).
"""
from __future__ import annotations

import re
import unicodedata

from pigeons.models import BreedingDeclaration, DeclaredYoungster, Pigeon
from pigeons.rings import is_ring, ring_country_year, ring_key

from .models import POSITIONS

AUTO, PEND, NEW, RING, DISP = "auto", "pend", "new", "ring", "disp"
_YEAR4 = re.compile(r"\b(19|20)(\d{2})\b")


def compact(ring: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(ring or "").upper())


def fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(text or "")) if unicodedata.category(c) != "Mn").casefold().strip()


def canonical(ring: str) -> str:
    return ring_key(ring)


def near(declared: str, recorded: str) -> bool:
    """¿Parece la misma anilla con 1 o 2 caracteres mal leídos?"""
    a, b = compact(_YEAR4.sub(r"\2", str(declared or ""))), compact(recorded)
    if not a or len(a) != len(b):
        return False
    diff = sum(1 for x, y in zip(a, b) if x != y)
    return 0 < diff <= 2


def find_pigeon(ring: str):
    if not str(ring or "").strip():
        return None
    from pigeons.lookup import find_pigeon as find_by_ring

    return find_by_ring(ring)


def breeder_of(pigeon):
    """Quién crió la paloma: el dueño de su padre o de su madre (o su propio dueño)."""
    for parent_id in (pigeon.sire_id, pigeon.dam_id):
        if parent_id:
            parent = Pigeon.objects.select_related("owner").filter(pk=parent_id).first()
            if parent and parent.owner_id:
                return parent.owner
    return pigeon.owner


def label_of(pigeon) -> str:
    return pigeon.name or pigeon.ring


def _ref(pigeon):
    return {"id": pigeon.pk, "ring": pigeon.ring, "name": pigeon.name} if pigeon else None


def _sort_key(pos):
    return len(pos), pos.replace("S", "0").replace("D", "1")


def verify_tree(root: dict, nodes: dict, user) -> dict:
    """root = {ring, name, year}; nodes = {pos: {ring, name}}. Devuelve {pos: resultado}."""
    root_ring = canonical(root.get("ring", ""))
    root_rec = find_pigeon(root_ring)
    root_year = int(root["year"]) if str(root.get("year") or "").isdigit() else None
    youngster = (
        DeclaredYoungster.objects.select_related("declaration__breeder", "declaration__sire", "declaration__dam")
        .filter(ring=root_ring)
        .order_by("-declaration__season", "-declaration__created_at")
        .first()
    )
    declaration: BreedingDeclaration | None = youngster.declaration if youngster else None

    results: dict[str, dict] = {}
    records: dict[str, Pigeon | None] = {}
    positions = sorted((p for p in nodes if p in POSITIONS and str(nodes[p].get("ring") or "").strip()), key=_sort_key)
    for pos in positions:
        node = nodes[pos]
        role = "M" if pos.endswith("S") else "H"
        parent_field = "sire_id" if role == "M" else "dam_id"
        child_pos = pos[:-1]
        if child_pos:
            child = results.get(child_pos)
            child_rec = records.get(child_pos)
            child_year = child["year"] if child else None
            child_label = child["label"] if child else "?"
        else:
            child_rec, child_year, child_label = root_rec, root_year, root.get("name") or root_ring

        parsed = ring_country_year(canonical(node["ring"]))
        rec = find_pigeon(node["ring"])
        year = rec.year if rec and rec.year else (parsed[1] if parsed else None)
        issues, info, notify = [], [], set()

        if not parsed and not rec:
            if is_ring(node["ring"]):
                info.append(["v_custom", []])  # anilla personalizada: vale tal como está escrita
            else:
                issues.append([RING, "v_fmt", []])
        if year and child_year and year > child_year:
            issues.append([RING, "v_age", [year, child_year]])
        if rec and rec.sex and rec.sex != role:
            issues.append([DISP, "v_sex", []])
        recorded_id = getattr(child_rec, parent_field) if child_rec else None
        if recorded_id and (not rec or rec.pk != recorded_id):
            recorded = Pigeon.objects.filter(pk=recorded_id).first()
            if not rec and recorded and near(node["ring"], recorded.ring):
                issues.append([RING, "v_typo", [recorded.ring, recorded.name]])
            else:
                issues.append([DISP, "v_conflict", [label_of(child_rec), recorded.name if recorded else "",
                                                     recorded.ring if recorded else ""]])
        declared_parent_id = getattr(declaration, parent_field) if declaration else None
        if (not child_pos and declared_parent_id and (not rec or declared_parent_id != rec.pk)
                and not (root_rec and root_rec.link_status == Pigeon.LinkStatus.VERIFIED)):
            declared_parent = declaration.sire if role == "M" else declaration.dam
            issues.append([DISP, "v_declx", [declaration.breeder.display_name, declared_parent.ring]])
            notify.add(declaration.breeder_id)
        if rec and node.get("name") and fold(rec.name) != fold(node["name"]):
            info.append(["v_name", [rec.name]])

        explain, explain_args = "", []
        if any(i[0] == DISP for i in issues):
            status = DISP
        elif issues:
            status = RING
        elif not child_pos:
            if root_rec and root_rec.link_status == Pigeon.LinkStatus.VERIFIED:
                status, explain = AUTO, "v_conf"
            elif declaration and rec and declared_parent_id == rec.pk:
                status, explain, explain_args = AUTO, "v_decl", [declaration.breeder.display_name, declaration.season]
            elif rec and user and rec.owner_id == user.pk:
                status, explain = AUTO, "v_own"
            elif rec:
                status, explain = PEND, "v_rootp"
            else:
                status, explain = NEW, "v_new"
        elif (child_rec and rec and recorded_id == rec.pk
              and child_rec.link_status == Pigeon.LinkStatus.VERIFIED):
            status, explain = AUTO, "v_chain"
        elif rec:
            status, explain = PEND, "v_wait"
        else:
            status, explain = NEW, "v_new"

        if status in (RING, DISP) and child_rec:
            if child_rec.owner_id:
                notify.add(child_rec.owner_id)
            breeder = breeder_of(child_rec)
            if breeder:
                notify.add(breeder.pk)
        notify.discard(getattr(user, "pk", None))

        records[pos] = rec
        results[pos] = {
            "status": status,
            "explain": explain,
            "explain_args": explain_args,
            "rec": _ref(rec),
            "year": year,
            "role": role,
            "recorded_parent": recorded_id,
            "issues": issues,
            "info": info,
            "notify": sorted(n for n in notify if n),
            "label": node.get("name") or (rec.name if rec else "") or canonical(node["ring"]),
            "ring": rec.ring if rec else canonical(node["ring"]),
            "child_label": child_label,
        }
    return results
