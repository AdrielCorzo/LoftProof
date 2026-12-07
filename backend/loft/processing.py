"""Lectura con IA de una foto de registros del palomar ya guardada (en el momento o en segundo plano)."""
from core import security
from core.ai import AIError

from .models import RecordUpload
from .reader import read_records


def process(upload: RecordUpload) -> str:
    """Devuelve 'read', 'manual' (falló la IA), el problema de la foto ('blurry', 'glare'…) o 'blocked'."""
    with upload.photo.open("rb") as handle:
        jpeg = handle.read()
    try:
        ok, problem, data, result = read_records(jpeg)
    except AIError as exc:
        upload.ai_error = str(exc)[:300]
        upload.status = RecordUpload.Status.READ
        upload.save()
        return "manual"
    upload.ai_used = True
    upload.ai_model = result.model
    upload.ai_input_tokens, upload.ai_output_tokens = result.input_tokens, result.output_tokens
    if ok:
        upload.data, upload.status = data, RecordUpload.Status.READ
        upload.save()
        return "read"
    upload.status, upload.problem, upload.checked_by = RecordUpload.Status.REJECTED, problem, "ia"
    if problem != "not_records":
        upload.photo.delete(save=False)  # una foto ilegible no hace falta guardarla
    upload.save()
    if problem == "not_records" and security.register_bad_image(upload.user, f"registro {upload.public_id}") != "ok":
        return "blocked"
    return problem


def outcome_of(upload: RecordUpload) -> str:
    if upload.status == RecordUpload.Status.QUEUED:
        return "queued"
    if upload.status == RecordUpload.Status.REJECTED:
        if upload.problem == "not_records" and (not upload.user.can_upload
                                                or security.upload_block_minutes_left(upload.user)):
            return "blocked"
        return upload.problem or "blurry"
    if upload.ai_error:
        return "manual"
    return "read"
