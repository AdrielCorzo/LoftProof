"""De modelos a diccionarios JSON. Campos siempre explícitos: nunca emails, IDs de cuenta ni datos internos
(ajustes manuales, tokens de IA, huellas). De otros palomares solo se muestra el nombre del palomar."""
from __future__ import annotations

from django.utils.translation import get_language


def iso(value):
    return value.isoformat() if value else None


def score(value):
    return round(value, 2) if value is not None else None


def pigeon_basic(p):
    """Lo único que ve quien no tiene cuenta: anilla, nombre, sexo, año y nombre del palomar."""
    if p is None:
        return None
    return {
        "ring": p.ring,                  # clave para las direcciones de la API
        "ring_raw": p.ring_display,      # la anilla tal como apareció, sin abreviar: es la que se muestra
        "name": p.name,
        "sex": p.sex,
        "year": p.year,
        "loft_name": p.owner_label or "",
    }


def pigeon_mini(p, status=False):
    """Con cuenta: lo básico más la puntuación. El estado de verificación (status=True) solo va en lo que el usuario
    ya pagó o es suyo: palomas desbloqueadas, su palomar, sus subidas y sus disputas."""
    if p is None:
        return None
    data = {
        **pigeon_basic(p),
        "country": p.country,
        "score": score(p.shown_score),  # null = sin puntuación (menos de 2 carreras propias o hijos que corrieron)
        "scored": p.scored,
    }
    if status:
        data["link_status"] = p.link_status
    return data


def pigeon_public(p, status=False):
    """La ficha con cuenta: sin padres, parientes ni resultados (eso se desbloquea)."""
    return {
        **pigeon_mini(p, status=status),
        "score_sprint": score(p.score_sprint),
        "score_middle": score(p.score_middle),
        "score_long": score(p.score_long),
        "score_delta": score(p.score_delta),
        "score_confidence": score(p.score_confidence),
        "score_updated_at": iso(p.score_updated_at),
    }


def region(r):
    return {"code": r.code, "name": r.name_en if (get_language() or "").startswith("en") else r.name_es,
            "name_es": r.name_es, "name_en": r.name_en, "active": r.active, "continent": r.continent,
            "continent_name": r.get_continent_display(), "dates_verified": r.dates_verified}


def region_dates(d):
    return {
        "region": region(d.region),
        "year": d.year,
        "deadline": iso(d.deadline),
        "deadline_at": d.deadline_iso,
        "last_day": iso(d.last_day),
        "is_open": d.is_open,
        "days_left": d.days_left,
        "breeding": [iso(d.breeding[0]), iso(d.breeding[1])],
        "young": [iso(d.young[0]), iso(d.young[1])],
        "old": [iso(d.old[0]), iso(d.old[1])],
    }


def pair_score(row, position=None):
    return {
        "position": position if position is not None else getattr(row, "position", None),
        "region": row.region.code,
        "year": row.year,
        "age": row.age,
        "sire": pigeon_mini(row.sire),
        "dam": pigeon_mini(row.dam),
        "loft_name": row.sire.owner_label or row.dam.owner_label or "",
        "score": score(row.score),
        "score_returned": score(row.score_returned),
        "score_delta": score(row.score_delta),
        "confidence": score(row.confidence),
        "confidence_returned": score(row.confidence_returned),
        "children": row.children,
        "children_competed": row.children_competed,
        "children_returned": row.children_returned,
        "seasons": row.seasons,
        "complete": row.complete,
        "results": row.results,
        "updated_at": iso(row.updated_at),
    }


def race_result(r):
    race = r.race
    english = (get_language() or "").startswith("en")
    return {
        "race_name": (race.name_en if english and race.name_en else race.name),
        "date": iso(race.date),
        "country": race.country,
        "tier": race.tier,
        "distance_km": float(race.distance_km) if race.distance_km is not None else None,
        "field_size": race.field_size,
        "organizer": race.organizer,
        "rank": r.rank,  # null: la paloma se perdió en esa carrera
    }


def relative_groups(groups):
    return [{
        "relation": g["key"],
        "label": str(g["label"]),
        "count": g["count"],
        "more": g["more"],
        "pigeons": [{"label": str(row["label"]), "factor": row["factor"], **pigeon_mini(row["p"], status=True)}
                    for row in g["rows"]],
    } for g in groups]


def tree_node(node):
    if not node:
        return None
    return {
        "ring": node["ring"], "ring_raw": node.get("ring_display") or node["ring"], "name": node["name"],
        "sex": node["sex"], "year": node["year"], "loft_name": node["owner"], "link_status": node["link_status"],
        "score": node["score"], "best": node.get("best", []),
    }


def notification(n):
    return {"id": n.pk, "kind": n.kind, "title": n.title, "body": n.body, "url": n.url,
            "created_at": iso(n.created_at), "read_at": iso(n.read_at)}


def credit_transaction(tx):
    return {"id": tx.pk, "amount": tx.amount, "balance_after": tx.balance_after, "kind": tx.kind,
            "note": tx.note, "pigeon": tx.pigeon.ring if tx.pigeon_id else None, "created_at": iso(tx.created_at)}


def note(n):
    return {"id": n.pk, "category": n.category, "body": n.body, "happened_on": iso(n.happened_on),
            "created_at": iso(n.created_at)}


def season_summary(s):
    return {"year": s.year, "pairs": s.n_pairs, "birds": s.n_birds, "young": s.n_young, "other": s.n_other,
            "ring_total": s.ring_total, "ring_declared": s.ring_declared, "ring_coverage": s.ring_coverage}


def season_bird(entry, loft_status=None):
    return {
        "id": entry.pk,
        "category": entry.category,
        "pair": entry.pair.number if entry.pair_id else None,
        "pigeon": pigeon_mini(entry.pigeon, status=True),
        "loft_status": loft_status,
    }


def ring_series(s):
    return {"id": s.pk, "prefix": s.prefix, "first": s.first, "last": s.last, "label": str(s)}


def dispute_summary(d, role):
    return {
        "id": d.pk,
        "pigeon": pigeon_mini(d.pigeon, status=True),
        "position": d.position,
        "declared_ring": d.declared_ring,
        "kind": d.kind,
        "status": d.status,
        "outcome": d.outcome,
        "role": role,
        "created_at": iso(d.created_at),
        "resolved_at": iso(d.resolved_at),
        "staff_due_at": iso(d.staff_due_at),
    }
