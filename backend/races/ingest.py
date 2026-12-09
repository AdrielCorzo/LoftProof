"""Importar resultados de carreras. Los resultados solo los añade LoftProof: ningún criador los sube.

- Si una paloma de los resultados no existe, se crea SIN DUEÑO («sin reclamar»), con el
  palomar que figura en los resultados. Su dueño la puede reclamar después desde su palomar.
- Cada importación queda sellada en el registro encadenado.
- Después se recalcula la puntuación de las palomas con resultados nuevos y de sus familias.
- Solo carreras: los entrenamientos y los vuelos de 100 millas o menos no se importan nunca.
- Una carrera se puede volver a leer (correcciones de la web) hasta RESULTS_UPDATE_DAYS días después de su
  fecha; luego sus resultados quedan cerrados, salvo que el administrador fuerce la reimportación.
- Al importar se comprueba si es una carrera ya guardada desde otra web (races/duplicates.py: solo cuenta una
  vez) y se deducen las palomas perdidas que la web no publica (races/lost.py).
"""
from __future__ import annotations

import logging

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import ProtectedError
from django.db.models.deletion import Collector
from django.utils import timezone

from ledger.services import append
from pigeons.lookup import find_pigeon
from pigeons.models import Pigeon
from pigeons.rings import is_placeholder, is_ring, normalize_ring, ring_key, tidy_ring
from pigeons.scoring import family, update_score

from . import duplicates, lost
from . import fetch as fetch_module
from .crawl import TRAINING, min_distance_km
from .models import ImportJob, Race, Result
from .parse import Row, field_size_hint, parse

logger = logging.getLogger("loftproof.ingest")


def import_rows(race: Race, rows: list[Row]) -> tuple[dict, list[int]]:
    """Guarda los resultados de una carrera. Devuelve (resumen, ids de palomas con resultado)."""
    # hidden: filas sin anilla publicada («UNPAID», «-») o con un código provisional del derby (KW020, sin
    # año: no es una anilla). custom: anillas personalizadas (no siguen el formato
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
        if not any(c.isdigit() for c in row.ring) or is_placeholder(text):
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
        pigeon = find_pigeon(key, is_key=True)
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


def _delete_if_unused(pigeon_id) -> bool:
    """Borra una paloma que solo existía por un resultado ya quitado: sin dueño, sin padres ni hijos y sin
    nada más que dependa de ella (palomar de alguien, notas, pedigríes, pagos…). Si algo la usa, se queda."""
    pigeon = Pigeon.objects.filter(pk=pigeon_id, owner__isnull=True, sire__isnull=True, dam__isnull=True).first()
    if pigeon is None or pigeon.results.exists() or pigeon.children_as_sire.exists() or pigeon.children_as_dam.exists():
        return False
    collector = Collector(using="default")
    try:
        collector.collect([pigeon])
    except ProtectedError:
        return False
    others = [m for m, objs in collector.data.items() if m is not Pigeon and objs]
    updates = [objs for batch in collector.field_updates.values() for objs in batch]
    if others or any(qs.exists() for qs in collector.fast_deletes) or any(
            (objs.exists() if hasattr(objs, "exists") else bool(objs)) for objs in updates):
        return False
    pigeon.delete()
    return True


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


def is_closed(race: Race, today=None) -> bool:
    """Pasaron más de RESULTS_UPDATE_DAYS días desde la carrera y ya tiene resultados: no se vuelve a leer."""
    today = today or timezone.localdate()
    return race.date + timedelta(days=settings.RESULTS_UPDATE_DAYS) < today and race.results.exists()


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
    if TRAINING.search(job.race_name or ""):
        return finish(ImportJob.Status.BLOCKED, "Es un entrenamiento: solo cuentan las carreras.")
    if job.distance_km is not None and job.distance_km <= min_distance_km():
        return finish(ImportJob.Status.BLOCKED, "Carrera de 100 millas o menos: no cuenta.")
    existing = Race.objects.filter(source_url=job.url).first() if len(job.url) <= 200 else None
    if existing and not job.force and is_closed(existing):
        return finish(ImportJob.Status.DONE, stats={"closed": True, "detail": "Resultados cerrados: pasaron más de "
                                                    f"{settings.RESULTS_UPDATE_DAYS} días desde la carrera."})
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
        # Al reimportar, la carrera queda exactamente como la publica ahora la fuente: fuera los resultados
        # que ya no salen (por ejemplo, códigos provisionales importados antes de filtrarlos).
        stale = Result.objects.filter(race=race, inferred=False).exclude(pigeon_id__in=touched)
        dropped = list(stale.values_list("pigeon_id", flat=True))
        stale.delete()
        stats["removed_results"] = len(dropped)
        stats["removed_pigeons"] = sum(1 for pid in dropped if _delete_if_unused(pid))
        original = duplicates.check(race)
        stats["duplicate_of"] = original.pk if original else None
        inferred = [] if original else lost.infer_lost(race)
        stats["inferred_lost"] = len(inferred)
        job.race = race
        append(action="race.import", actor_label="Sistema", object_type=race._meta.label, object_id=str(race.pk),
               summary=f"Resultados importados de {source.name}: {race.name} ({race.date:%Y-%m-%d}), "
               f"{stats['results']} resultados, {stats['new_pigeons']} palomas nuevas sin reclamar",
               data={"url": job.url, **stats})
    still_there = list(Pigeon.objects.filter(pk__in=dropped).values_list("pk", flat=True))
    affected = list(dict.fromkeys([*touched, *still_there, *inferred]))
    stats["scores_updated"] = recalc_scores(affected)
    from pigeons.pairs import refresh_pairs_of

    stats["pairs_updated"] = refresh_pairs_of(affected)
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
