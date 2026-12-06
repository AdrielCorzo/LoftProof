"""Escribir y verificar el registro encadenado."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import timezone as dt_timezone

from django.db import connection, transaction
from django.utils import timezone

from .models import GENESIS_HASH, REDACTED, LedgerEntry

# Clave fija del candado de PostgreSQL que serializa las escrituras del registro.
_LOCK_KEY = 0x4C6F667450726F  # "LoftPro"


def _ts(dt) -> str:
    return dt.astimezone(dt_timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def payload_hash(*, actor_id, actor_label, object_type, object_id, summary, data) -> str:
    payload = {
        "actor_id": actor_id,
        "actor": actor_label,
        "object_type": object_type,
        "object_id": object_id,
        "summary": summary,
        "data": data,
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def chain_hash(*, prev_hash: str, created_at, action: str, payload_hash_value: str) -> str:
    raw = f"{prev_hash}|{_ts(created_at)}|{action}|{payload_hash_value}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _actor_label(actor, fallback: str) -> str:
    if actor is None:
        return fallback
    return f"{getattr(actor, 'display_name', '') or actor} ({actor.pk})"


def append(*, action: str, summary: str, actor=None, actor_label: str = "Sistema", object_type: str = "",
           object_id: str = "", data: dict | None = None) -> LedgerEntry:
    """Añade una entrada al final de la cadena. Seguro con varias escrituras a la vez."""
    data = data or {}
    actor_obj = actor if getattr(actor, "pk", None) else None
    label = _actor_label(actor_obj, actor_label)
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [_LOCK_KEY])
        last = LedgerEntry.objects.order_by("-id").only("hash").first()
        prev = last.hash if last else GENESIS_HASH
        created = timezone.now()
        p_hash = payload_hash(
            actor_id=actor_obj.pk if actor_obj else None,
            actor_label=label,
            object_type=object_type,
            object_id=str(object_id),
            summary=summary,
            data=data,
        )
        entry = LedgerEntry(
            created_at=created,
            actor=actor_obj,
            actor_label=label,
            action=action,
            object_type=object_type,
            object_id=str(object_id),
            summary=summary,
            data=data,
            payload_hash=p_hash,
            prev_hash=prev,
            hash=chain_hash(prev_hash=prev, created_at=created, action=action, payload_hash_value=p_hash),
        )
        entry.save()
    return entry


def redact(entry: LedgerEntry) -> LedgerEntry:
    """Anonimiza los datos personales de una entrada sin romper la cadena."""
    if entry.redacted:
        return entry
    entry.actor_label = REDACTED
    entry.summary = REDACTED
    entry.data = {}
    entry.redacted = True
    entry.save(_allow_redaction=True, update_fields=["actor_label", "summary", "data", "redacted"])
    return entry


@dataclass
class ChainReport:
    ok: bool
    checked: int
    first_bad_id: int | None = None
    reason: str = ""


def verify_chain(batch_size: int = 5000) -> ChainReport:
    """Recalcula todas las huellas en orden. Devuelve la primera entrada que no cuadra."""
    prev = GENESIS_HASH
    checked = 0
    qs = LedgerEntry.objects.order_by("id")
    for entry in qs.iterator(chunk_size=batch_size):
        if entry.prev_hash != prev:
            return ChainReport(False, checked, entry.pk, "la huella anterior no coincide")
        if not entry.redacted:
            expected_payload = payload_hash(
                actor_id=entry.actor_id,
                actor_label=entry.actor_label,
                object_type=entry.object_type,
                object_id=entry.object_id,
                summary=entry.summary,
                data=entry.data,
            )
            if expected_payload != entry.payload_hash:
                return ChainReport(False, checked, entry.pk, "el contenido fue modificado")
        expected = chain_hash(
            prev_hash=entry.prev_hash, created_at=entry.created_at, action=entry.action,
            payload_hash_value=entry.payload_hash,
        )
        if expected != entry.hash:
            return ChainReport(False, checked, entry.pk, "la huella de la entrada no coincide")
        prev = entry.hash
        checked += 1
    return ChainReport(True, checked)
