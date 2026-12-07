"""Lectura con IA de una foto de pedigrí ya guardada. La usan la web (en el momento, en desarrollo)
y el lector en segundo plano (procesar_lecturas, en el servidor)."""
from core import security
from core.ai import AIError

from .models import PedigreeUpload
from .reader import read_image

NOT_PEDIGREE = "no es un pedigrí"


def _jpeg(upload):
    with upload.photo.open("rb") as handle:
        return handle.read()


def process(upload: PedigreeUpload) -> str:
    """Devuelve 'read', 'manual' (la IA falló: se rellena a mano), 'not_pedigree' o 'blocked'."""
    try:
        root, nodes, result = read_image(_jpeg(upload))
    except AIError as exc:
        upload.ai_error = str(exc)[:300]
        upload.status = PedigreeUpload.Status.READ
        upload.save()
        return "manual"
    upload.ai_used = True
    upload.root, upload.nodes = root, nodes
    upload.ai_model = result.model
    upload.ai_input_tokens, upload.ai_output_tokens = result.input_tokens, result.output_tokens
    if not root.get("ring") and not nodes:
        upload.status, upload.ai_error = PedigreeUpload.Status.DISCARDED, NOT_PEDIGREE
        upload.save()
        outcome = security.register_bad_image(upload.user, f"subida {upload.public_id}")
        return "not_pedigree" if outcome == "ok" else "blocked"
    upload.status = PedigreeUpload.Status.READ
    upload.save()
    return "read"


def outcome_of(upload: PedigreeUpload) -> str:
    """El resultado de una lectura ya hecha (para la pantalla de espera)."""
    if upload.status == PedigreeUpload.Status.QUEUED:
        return "queued"
    if upload.status == PedigreeUpload.Status.DISCARDED and upload.ai_error == NOT_PEDIGREE:
        return "blocked" if not upload.user.can_upload or security.upload_block_minutes_left(upload.user) else "not_pedigree"
    if upload.ai_error:
        return "manual"
    return "read"
