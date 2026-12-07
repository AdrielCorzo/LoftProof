"""Lectura del pedigrí con IA (Haiku por defecto; Sonnet solo si la respuesta no sirve)."""
import base64
import re

from core.ai import run_json
from pigeons.rings import tidy_ring

from .models import POSITIONS

PROMPT = """You read racing pigeon pedigree documents (photos, scans or printed cards). Extract the main pigeon and every ancestor shown, up to 4 generations.
Reply with JSON only, no other text: {"bird":{"ring":"","raw":"","name":"","sex":"M|H|","year":""},"ancestors":[{"pos":"S","ring":"","raw":"","name":"","conf":0.9}]}
- pos is the path from the main pigeon: S = sire (father), D = dam (mother); SD = the sire's dam; DSS = the dam's sire's sire. At most 4 letters. In each pair on a pedigree card the sire is shown above the dam.
- raw: the ring exactly as printed, including custom rings. Do not convert or abbreviate it.
- ring: the same as raw.
- conf: 0 to 1, your confidence that you read the ring correctly. name: the pigeon's name if printed, else "".
- sex: M for cock, H for hen, "" if unknown. year: 4 digits if known.
- Never invent ancestors that are not on the document. If the image is not a pigeon pedigree, return {"bird":null,"ancestors":[]}."""

_POS = re.compile(r"^[SD]{1,4}$")


def validate(data):
    if not isinstance(data, dict) or "ancestors" not in data or not isinstance(data["ancestors"], list):
        raise ValueError("Falta la lista de antepasados.")
    bird = data.get("bird")
    if bird is not None and not isinstance(bird, dict):
        raise ValueError("«bird» no es un objeto.")
    for item in data["ancestors"]:
        if not isinstance(item, dict) or not _POS.match(str(item.get("pos", ""))):
            raise ValueError("Antepasado con posición no válida.")


def _clean(value, limit=60):
    return str(value or "").strip()[:limit]


def _ring(item):
    """La anilla tal como está impresa manda sobre la que interpretó la IA, y se enseña sin abreviar.
    La clave interna (la misma para cada forma de escribirla) se calcula al verificar."""
    raw = _clean(item.get("raw"), 60)
    if raw:
        return tidy_ring(raw)
    return _clean(item.get("ring"), 60)


def read_image(jpeg_bytes: bytes, client=None):
    """Devuelve (root, nodes, ai_result). root/nodes vacíos si la imagen no es un pedigrí."""
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                     "data": base64.b64encode(jpeg_bytes).decode("ascii")}},
        {"type": "text", "text": "Read this pedigree."},
    ]
    result = run_json("read_pedigree", PROMPT, content, validate=validate, client=client)
    data = result.data
    bird = data.get("bird") or {}
    root = {
        "ring": _ring(bird),
        "raw": _clean(bird.get("raw"), 60),
        "name": _clean(bird.get("name"), 120),
        "sex": bird.get("sex") if bird.get("sex") in ("M", "H") else "",
        "year": _clean(bird.get("year"), 4),
    }
    nodes = {}
    for item in data.get("ancestors", []):
        pos = item["pos"]
        if pos not in POSITIONS or pos in nodes:
            continue
        try:
            conf = max(0.0, min(1.0, float(item.get("conf", 1))))
        except (TypeError, ValueError):
            conf = 1.0
        nodes[pos] = {
            "ring": _ring(item),
            "raw": _clean(item.get("raw"), 60),
            "name": _clean(item.get("name"), 120),
            "conf": conf,
        }
    return root, nodes, result
