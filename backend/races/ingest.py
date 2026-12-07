"""Importar resultados de carreras. Los resultados solo los añade LoftProof: ningún criador los sube.

- Si una paloma de los resultados no existe, se crea SIN DUEÑO («sin reclamar»), con el
  palomar que figura en los resultados. Su dueño la puede reclamar después desde su palomar.
- Cada importación queda sellada en el registro encadenado.
- Después se recalcula la puntuación de las palomas con resultados nuevos y de sus familias.
"""
from __future__ import annotations

import logging

from django.db import transaction
from django.utils import timezone

from ledger.services import append
from pigeons.models import Pigeon
from pigeons.rings import is_ring, normalize_ring, ring_key, tidy_ring
from pigeons.scoring import family, update_score

from . import fetch as fetch_module
from .models import ImportJob, Race, Result
from .parse import Row, field_size_hint, parse

logger = logging.getLogger("loftproof.ingest")


def import_rows(race: Race, rows: list[Row]) -> tuple[dict, list[int]]:
    """Guarda los resultados de una carrera. Devuelve (resumen, ids de palomas con resultado)."""
    # hidden: filas sin anilla publicada («UNPAID», «-»). custom: anillas personalizadas (no siguen el formato
    # país-año-número): se importan tal cual. bad_rings: textos demasiado largos para ser una anilla.
    stats = {"rows": len(rows), "results": 0, "new_pigeons": 0, "hidden": 0, "custom": 0, "bad_rings": 0,
             "duplicates": 0, "custom_examples": [], "bad_ring_examples": []}
    touched: list[int] = []
    seen = set()
    biggest = max((r.rank or 0 for r in rows), default=0)
    if biggest > race.field_size:
        race.field_size = biggest
        race.save(update_fields=["field_size"])
    for row in rows:
        text = tidy_ring(row.ring)
        if not any(c.isdigit() for c in row.ring):
            stats["hidden"] += 1
            continue
        if not is_ring(row.ring):
            stats["bad_rings"] += 1
            if len(stats["bad_ring_examples"]) < 10:
                stats["bad_ring_examples"].append(text[:40])
            continue
        if not normalize_ring(text).ok:
            stats["custom"] += 1
            if len(stats["custom_examples"]) < 10 and text not in stats["custom_examples"]:
                stats["custom_examples"].append(text)
        key = ring_key(text)
        if key in seen:
            stats["duplicates"] += 1
            continue
        seen.add(key)
        pigeon = Pigeon.objects.filter(ring=key).first()
        if pigeon is None:
            pigeon = Pigeon.objects.create(ring=text, name=row.name[:120], owner_label=row.loft[:120],
                                           link_status=Pigeon.LinkStatus.PENDING)
            stats["new_pigeons"] += 1
        else:
            fields = []
            if not pigeon.ring_raw and text != pigeon.ring:
                pigeon.ring_raw = text
                fields.append("ring_raw")
            if not pigeon.owner_id and not pigeon.owner_label and row.loft:
                pigeon.owner_label = row.loft[:120]
                fields.append("owner_label")
            if not pigeon.name and row.name:
                pigeon.name = row.name[:120]
                fields.append("name")
            if fields:
                pigeon.save(update_fields=fields)
        rank = row.rank if row.rank and row.rank >= 1 else None
        Result.objects.update_or_create(race=race, pigeon=pigeon, defaults={"rank": rank})
        stats["results"] += 1
        touched.append(pigeon.pk)
    return stats, touched


def recalc_scores(pigeon_ids, limit: int | None = None) -> int:
    """Recalcula la puntuación de estas palomas y de sus familias (cada una una sola vez)."""
    done: set[int] = set()
    for pid in pigeon_ids:
        pigeon = Pigeon.objects.filter(pk=pid).first()
        if pigeon is None:
            continue
        for member in [pid, *family(pigeon)]:
            if member in done:
                continue
            done.add(member)
            target = pigeon if member == pid else Pigeon.objects.filter(pk=member).first()
            if target:
                update_score(target)
            if limit and len(done) >= limit:
                return len(done)
    return len(done)


def run_job(job: ImportJob, fetcher=None) -> ImportJob:
    """Procesa una página de resultados de la cola."""
    fetcher = fetcher or fetch_module.fetch
    source = job.source
    job.status, job.started_at, job.error = ImportJob.Status.RUNNING, timezone.now(), ""
    job.save(update_fields=["status", "started_at", "error"])

    def finish(status, error="", stats=None):
        job.status, job.error, job.finished_at = status, error[:500], timezone.now()
        if stats is not None:
            job.stats = stats
        job.save(update_fields=["status", "error", "finished_at", "stats", "race"])
        return job

    if not source.enabled:
        return finish(ImportJob.Status.BLOCKED, "La fuente está desactivada.")
    if source.permission == Race.Permission.NOT_ALLOWED:
        return finish(ImportJob.Status.BLOCKED, "La fuente no permite importar resultados.")
    try:
        text = fetcher(job.url, source.base_url)
    except fetch_module.Blocked as exc:
        source.robots_allowed = False if "robots" in str(exc) else source.robots_allowed
        source.robots_checked_at = timezone.now()
        source.save(update_fields=["robots_allowed", "robots_checked_at"])
        return finish(ImportJob.Status.BLOCKED, str(exc))
    except fetch_module.FetchError as exc:
        return finish(ImportJob.Status.FAILED, str(exc))
    source.robots_allowed, source.robots_checked_at = True, timezone.now()
    source.save(update_fields=["robots_allowed", "robots_checked_at"])

    rows = parse(text, source.adapter, source.config)
    if not rows:
        return finish(ImportJob.Status.FAILED, "No se encontró una tabla de resultados con anillas.")

    with transaction.atomic():
        race = Race.objects.filter(source_url=job.url).first() if len(job.url) <= 200 else None
        if race is None:
            race = Race(source_url=job.url if len(job.url) <= 200 else "")
        race.name = job.race_name
        race.date = job.race_date
        race.country = job.country
        race.tier = job.tier
        # Palomas que compitieron: las que indique la importación, si no las que dice la página
        # («Basketed: 1728») y como mínimo las filas leídas. Cuenta para la puntuación.
        race.field_size = max(job.field_size or field_size_hint(text) or 0, len(rows), 1)
        race.organizer = job.organizer or race.organizer
        race.distance_km = job.distance_km or race.distance_km
        race.permission = source.permission
        race.source_status = Race.SourceStatus.IMPORTED
        race.source = source
        race.save()
        stats, touched = import_rows(race, rows)
        job.race = race
        append(action="race.import", actor_label="Sistema", object_type=race._meta.label, object_id=str(race.pk),
               summary=f"Resultados importados de {source.name}: {race.name} ({race.date:%Y-%m-%d}), "
               f"{stats['results']} resultados, {stats['new_pigeons']} palomas nuevas sin reclamar",
               data={"url": job.url, **stats})
    stats["scores_updated"] = recalc_scores(touched)
    from pigeons.pairs import refresh_pairs_of

    stats["pairs_updated"] = refresh_pairs_of(touched)
    return finish(ImportJob.Status.DONE, stats=stats)


def run_queue(limit: int, fetcher=None) -> list[ImportJob]:
    done = []
    for _ in range(limit):
        with transaction.atomic():
            job = (ImportJob.objects.select_for_update(skip_locked=True)
                   .filter(status=ImportJob.Status.QUEUED).order_by("created_at").first())
            if job is None:
                break
            job.status = ImportJob.Status.RUNNING
            job.save(update_fields=["status"])
        try:
            done.append(run_job(job, fetcher=fetcher))
        except Exception as exc:  # una página rota no detiene la cola
            logger.exception("import job %s falló", job.pk)
            job.status, job.error, job.finished_at = ImportJob.Status.FAILED, f"Error interno: {exc}"[:500], timezone.now()
            job.save(update_fields=["status", "error", "finished_at"])
            done.append(job)
    return done
