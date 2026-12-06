"""Lectura con IA de fotos de registros del palomar (parejas, pichones, listas de anillas).

Reglas que se le dan a la IA y que el servidor vuelve a aplicar:
- Si la foto no se puede leer bien, lo dice (ok=false y el motivo) y no devuelve datos.
- Copia solo lo que está escrito. Si duda de un dato, lo deja en blanco: el criador lo rellena.
- Nunca completa anillas ni inventa palomas.
El servidor además borra cualquier anilla con caracteres dudosos («?», «_», «…») y pasa las
anillas al formato de LoftProof con el mismo algoritmo que el resto de la web.
"""
import base64
import re

from core.ai import run_json
from pigeons.rings import normalize_ring

PROMPT = """You read photos of a racing pigeon breeder's own loft records for one season: breeding cards, pair lists, nest cards, ring lists or notebook pages.
Reply with JSON only: {"ok":true,"problem":"","pairs":[{"no":"","sire":"","dam":"","young":[""]}],"birds":[{"ring":"","name":"","sex":""}]}
- If you cannot read the rings reliably, reply {"ok":false,"problem":"blurry|dark|glare|cut|not_records","pairs":[],"birds":[]}. not_records = the photo does not show pigeon records.
- Copy only what is written. Never guess or complete anything. If any character of a ring is unclear, or you are not sure of a field, leave that field "" (empty).
- Rings exactly as written (e.g. "BE 2024 6123456", "24-NL-1543210", "AU 2023 ARPU 4410").
- pairs: pairs shown on the page (cock = sire, hen = dam), "no" = the pair or nest number if written, young = rings of their youngsters.
- birds: any other pigeon listed that is not in a pair. sex: "M" cock, "H" hen, "" unknown. name only if written."""

MAX_PAIRS = 60
MAX_BIRDS = 200
MAX_YOUNG = 40
PROBLEMS = {"blurry", "dark", "glare", "cut", "not_records"}
_DOUBT = re.compile(r"[?_…*]|\.\.\.")


def validate(data):
    if not isinstance(data, dict) or not isinstance(data.get("ok"), bool):
        raise ValueError("Falta «ok».")
    for key in ("pairs", "birds"):
        if not isinstance(data.get(key, []), list):
            raise ValueError(f"«{key}» no es una lista.")
        if any(not isinstance(item, dict) for item in data.get(key, [])):
            raise ValueError(f"Elemento no válido en «{key}».")


def _text(value, limit):
    return str(value or "").strip()[:limit]


def ring_field(value) -> str:
    """La anilla en formato LoftProof; tal como se escribió si no se reconoce; vacía si hay dudas."""
    raw = _text(value, 60)
    if not raw or _DOUBT.search(raw):
        return ""
    normalized = normalize_ring(raw)
    return normalized.ring if normalized.ok else raw.upper()


def tidy(data: dict) -> dict:
    """Deja solo lo que sirve, con anillas normalizadas y los límites de filas."""
    pairs = []
    for item in data.get("pairs", [])[:MAX_PAIRS]:
        number = _text(item.get("no"), 6)
        young = item.get("young") if isinstance(item.get("young"), list) else []
        pairs.append({
            "no": number if number.isdigit() else "",
            "sire": ring_field(item.get("sire")),
            "dam": ring_field(item.get("dam")),
            "young": [r for r in (ring_field(y) for y in young[:MAX_YOUNG]) if r],
        })
    birds = []
    for item in data.get("birds", [])[:MAX_BIRDS]:
        ring = ring_field(item.get("ring"))
        name = _text(item.get("name"), 120)
        if not ring and not name:
            continue
        birds.append({"ring": ring, "name": name, "sex": item.get("sex") if item.get("sex") in ("M", "H") else ""})
    return {"pairs": pairs, "birds": birds}


def read_records(jpeg_bytes: bytes, client=None):
    """Devuelve (ok, problema, datos, resultado_ia)."""
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                     "data": base64.b64encode(jpeg_bytes).decode("ascii")}},
        {"type": "text", "text": "Read these loft records."},
    ]
    result = run_json("read_loft_records", PROMPT, content, validate=validate, client=client)
    data = result.data
    if not data.get("ok"):
        problem = data.get("problem") if data.get("problem") in PROBLEMS else "blurry"
        return False, problem, {"pairs": [], "birds": []}, result
    cleaned = tidy(data)
    if not cleaned["pairs"] and not cleaned["birds"]:
        return False, "not_records", cleaned, result
    readable = any(p["sire"] or p["dam"] or p["young"] for p in cleaned["pairs"]) or any(b["ring"] for b in cleaned["birds"])
    if not readable:
        return False, "blurry", cleaned, result
    return True, "", cleaned, result
