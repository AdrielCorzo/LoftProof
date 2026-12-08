"""Preparar la foto del pedigrí antes de guardarla o enviarla a la IA.

- Acepta JPEG, PNG y WebP.
- Gira la imagen según la orientación de la cámara.
- La reduce a 1.568 px de lado mayor: más grande no lee mejor y gasta más tokens
  (la foto de una paloma para el PDF usa un lado menor: PIGEON_PHOTO_MAX_SIDE).
- Quita todos los metadatos (EXIF, ubicación GPS del palomar, modelo del teléfono).
"""
from __future__ import annotations

from io import BytesIO

from django.conf import settings
from django.utils.translation import gettext as _
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "MPO"}
# Solo se prueban estos lectores: un archivo TIFF, BMP, GIF, EPS… disfrazado de foto nunca llega a su lector
# (por ahí entran la mayoría de los fallos de seguridad de Pillow). MPO (foto de algunos móviles) lo abre el de JPEG.
OPEN_FORMATS = ("JPEG", "PNG", "WEBP")
Image.MAX_IMAGE_PIXELS = 60_000_000  # frena imágenes gigantes o maliciosas


class ImageError(ValueError):
    pass


def prepare(file_obj, max_side: int | None = None) -> bytes:
    max_side = max_side or settings.PEDIGREE_IMAGE_MAX_SIDE
    max_bytes = settings.PEDIGREE_MAX_UPLOAD_MB * 1024 * 1024
    if getattr(file_obj, "size", 0) > max_bytes:
        raise ImageError(_("La foto pesa más de %(mb)s MB.") % {"mb": settings.PEDIGREE_MAX_UPLOAD_MB})
    try:
        with Image.open(file_obj, formats=OPEN_FORMATS) as probe:
            fmt = probe.format
            probe.verify()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise ImageError(_("No se pudo abrir la imagen. Usa una foto JPG o PNG."))
    if fmt not in ALLOWED_FORMATS:
        raise ImageError(_("Formato no admitido. Usa una foto JPG, PNG o WebP."))
    file_obj.seek(0)
    with Image.open(file_obj, formats=OPEN_FORMATS) as img:
        img = ImageOps.exif_transpose(img)
        img = img.convert("RGB")
        img.thumbnail((max_side, max_side))
        out = BytesIO()
        img.save(out, format="JPEG", quality=85, optimize=True)  # sin exif=…: se guarda sin metadatos
    return out.getvalue()
