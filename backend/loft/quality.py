"""Revisión rápida de la foto ANTES de gastar IA.

Descarta las fotos que seguro no se pueden leer (muy pequeñas, oscuras o borrosas) sin llamar
a la API. Las que pasan esta revisión las vuelve a juzgar la IA, que puede pedir otra foto si
hay reflejos, falta parte de la hoja o no se leen bien las anillas.

Nitidez: se buscan bordes en la imagen y se mide la zona más nítida (la hoja se divide en
4 × 4 trozos). Así una hoja con pocas anillas pero nítida pasa, y una foto movida no.
Los umbrales están en config/security.py (LOFT_PHOTO_*).
"""
from io import BytesIO

from django.conf import settings
from PIL import Image, ImageFilter, ImageStat

GRID = 4


def sharpness(gray: Image.Image) -> float:
    edges = gray.filter(ImageFilter.FIND_EDGES)
    w, h = edges.size
    edges = edges.crop((3, 3, max(4, w - 3), max(4, h - 3)))  # el borde de la imagen no es nitidez
    w, h = edges.size
    tw, th = max(1, w // GRID), max(1, h // GRID)
    best = 0.0
    for i in range(GRID):
        for j in range(GRID):
            tile = edges.crop((i * tw, j * th, (i + 1) * tw, (j + 1) * th))
            best = max(best, ImageStat.Stat(tile).var[0])
    return best


def check(jpeg_bytes: bytes) -> str:
    """Devuelve el problema («small», «dark», «blurry») o "" si la foto se puede enviar a leer."""
    with Image.open(BytesIO(jpeg_bytes), formats=("JPEG",)) as img:
        if max(img.size) < settings.LOFT_PHOTO_MIN_SIDE:
            return "small"
        gray = img.convert("L")
    gray.thumbnail((1000, 1000))
    if ImageStat.Stat(gray).mean[0] < settings.LOFT_PHOTO_MIN_BRIGHTNESS:
        return "dark"
    if sharpness(gray) < settings.LOFT_PHOTO_MIN_SHARPNESS:
        return "blurry"
    return ""
