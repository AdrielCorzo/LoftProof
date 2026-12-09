"""Pedigrí en PDF.

1. snapshot(pigeon): todo lo que sabemos de la paloma en ese momento, como datos (JSON).
   - Árbol de 4 generaciones (la paloma, padres, abuelos y bisabuelos) con la puntuación,
     el estado del vínculo y los mejores resultados de cada uno.
   - Resultados de la paloma y de todos sus parientes con resultados (hijos, hermanos, sobrinos, primos…).
2. fingerprint(snapshot): huella SHA-256. Se guarda con la descarga y se imprime en el PDF.
3. render(snapshot, code, verify_url, language, photo): el PDF.
   Página 1: el árbol y, si quien descarga la subió, la foto de la paloma (debajo de la leyenda de estados).
   Página 2 en adelante: los resultados de la familia.

Solo se usan resultados de fuentes que permiten importarlos (mismo criterio que la ficha).
Los textos van en Helvetica: nada de símbolos fuera de Windows-1252 (♂, →, ≥…).
"""
from __future__ import annotations

import hashlib
import io
import json
from xml.sax.saxutils import escape

from django.utils import timezone, translation
from django.utils.translation import gettext as _

from loft.profile import ORDER, allowed_results, relation_label
from pigeons.models import Pigeon
from pigeons.scoring import family
from races.models import Result

SNAPSHOT_VERSION = 1
BEST_PER_ANCESTOR = 3
RESULTS_PER_RELATIVE = 6
MAX_RELATIVES = 120
MAX_OWN_RESULTS = 60
TREE_SIZE = 15  # 1 + 2 + 4 + 8


# ---------------------------------------------------------------- datos
def _result_row(r: Result) -> dict:
    return {
        "race": r.race.name[:80],
        "date": r.race.date.isoformat() if r.race.date else "",
        "rank": r.rank,
        "field": r.race.field_size or None,
        "tier": r.race.tier,
        "country": r.race.country or "",
    }


def _quality(row) -> tuple:
    """Mejor primero: puesto relativo al tamaño del lote; las perdidas al final."""
    if not row["rank"]:
        return (2.0, row["date"])
    field = row["field"] or row["rank"]
    return (row["rank"] / max(field, 1), "~" + row["date"])


def _results_by_pigeon(ids, per_pigeon=None) -> dict[int, list]:
    out: dict[int, list] = {}
    if not ids:
        return out
    qs = allowed_results(Result.objects.filter(pigeon_id__in=list(ids)).select_related("race")).order_by("-race__date")
    for r in qs[:20000]:
        out.setdefault(r.pigeon_id, []).append(_result_row(r))
    for pid, rows in out.items():
        rows.sort(key=_quality)
        if per_pigeon:
            out[pid] = rows[:per_pigeon]
    return out


def _shown(node: dict) -> str:
    """La anilla tal como apareció (los PDF anteriores a este cambio solo guardaron la clave)."""
    return node.get("ring_display") or node["ring"]


def _score_text(value, suffix=" / 100") -> str:
    """Puntuación con 2 decimales, o «sin puntuación» (None: menos de 2 carreras propias o hijos que corrieron)."""
    return _("sin puntuación") if value is None else f"{value:.2f}{suffix}"


def _node(p: Pigeon | None, best: list) -> dict | None:
    if p is None:
        return None
    return {
        "ring": p.ring, "ring_display": p.ring_display, "name": p.name, "sex": p.sex, "year": p.year,
        "owner": p.owner_display, "link_status": p.link_status,
        "score": round(p.score, 2) if p.scored else None,  # None = sin puntuación
        "best": best[:BEST_PER_ANCESTOR],
    }


def _tree(pigeon: Pigeon) -> list:
    """Posiciones como un montón binario: 0 la paloma; de i salen 2i+1 (padre) y 2i+2 (madre)."""
    nodes: list[Pigeon | None] = [None] * TREE_SIZE
    nodes[0] = pigeon
    for level_start in (0, 1, 3):
        level = range(level_start, level_start * 2 + 1)
        want = {}
        for i in level:
            p = nodes[i]
            if p is not None:
                if p.sire_id:
                    want[2 * i + 1] = p.sire_id
                if p.dam_id:
                    want[2 * i + 2] = p.dam_id
        found = Pigeon.objects.select_related("owner").in_bulk(set(want.values()))
        for pos, pid in want.items():
            nodes[pos] = found.get(pid)
    return nodes


def tree(pigeon: Pigeon) -> list:
    """Las 15 posiciones del árbol (None donde no hay paloma), cada una con sus mejores resultados.
    Lo usan el PDF y la página «Ver pedigrí»."""
    nodes = _tree(pigeon)
    best = _results_by_pigeon({p.pk for p in nodes if p is not None}, BEST_PER_ANCESTOR)
    return [_node(p, best.get(p.pk, []) if p else []) for p in nodes]


def status_notes() -> list:
    """Qué significa el estado de cada paloma (el vínculo con sus padres). Mismo texto en la web y en el PDF."""
    return [
        ("verified", _("Verificada"), _("Hay prueba del vínculo con sus padres: un vínculo ya verificado, la "
                                         "declaración de pichones del criador o una prueba de ADN.")),
        ("pending", _("Sin prueba todavía"), _("Lo declaró quien subió el pedigrí, pero aún no hay prueba que lo "
                                               "confirme. Cuenta a la mitad en la puntuación.")),
        ("disputed", _("En disputa"), _("Hay datos que contradicen el vínculo y todavía no se ha resuelto. "
                                        "No cuenta en la puntuación.")),
        ("rejected", _("Vínculo rechazado"), _("Se comprobó que el vínculo no es correcto. No cuenta.")),
    ]


def snapshot(pigeon: Pigeon, photo: bytes | None = None) -> dict:
    tree_nodes = tree(pigeon)
    own = _results_by_pigeon([pigeon.pk]).get(pigeon.pk, [])
    own.sort(key=lambda r: r["date"], reverse=True)

    relations = family(pigeon)
    with_results = set(allowed_results(Result.objects.filter(pigeon_id__in=list(relations)))
                       .values_list("pigeon_id", flat=True).distinct()[:5000])
    rel_pigeons = Pigeon.objects.filter(pk__in=with_results).only("id", "ring", "name", "sex", "year", "score", "scored",
                                                                  "link_status")
    order = {key: i for i, key in enumerate(ORDER)}
    rel_list = sorted(rel_pigeons, key=lambda p: (order.get(relations[p.pk], 99), -p.score, p.ring))
    total_relatives = len(rel_list)
    rel_list = rel_list[:MAX_RELATIVES]
    rel_results = _results_by_pigeon([p.pk for p in rel_list])
    relatives = []
    for p in rel_list:
        rows = rel_results.get(p.pk, [])
        relatives.append({
            "relation": relations[p.pk], "ring": p.ring, "ring_display": p.ring_display, "name": p.name,
            "sex": p.sex, "year": p.year,
            "score": round(p.score, 2) if p.scored else None, "link_status": p.link_status,
            "n_results": len(rows), "results": rows[:RESULTS_PER_RELATIVE],
        })

    data = {
        "v": SNAPSHOT_VERSION,
        "generated_at": timezone.now().isoformat(timespec="seconds"),
        "tree": tree_nodes,
        "results": own[:MAX_OWN_RESULTS],
        "n_results": len(own),
        "relatives": relatives,
        "n_relatives_with_results": total_relatives,
        "score_results": pigeon.score_results,
        "score_relatives": pigeon.score_relatives,
    }
    if photo:  # solo queda la huella de la foto: el PDF la incluye, pero la foto no se guarda en el registro
        data["photo_sha256"] = hashlib.sha256(photo).hexdigest()
    return data


def fingerprint(data: dict) -> str:
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


# ---------------------------------------------------------------- textos
def _sex(code):
    return {"M": _("Macho"), "H": _("Hembra")}.get(code or "", "")


def _link(code):
    return {
        "verified": _("Verificada"), "pending": _("Sin prueba todavía"),
        "disputed": _("En disputa"), "rejected": _("Vínculo rechazado"),
    }.get(code, code or "")


def _tier(code):
    return {"final": _("Final de derby"), "national": _("Nacional"), "hotspot": _("Hot spot"),
            "club": _("Club")}.get(code, code or "")


def _date(iso):
    if not iso:
        return ""
    y, m, d = iso[:10].split("-")
    return f"{d}/{m}/{y}"


def _place(row):
    if not row["rank"]:
        return _("Perdida")
    return f"{row['rank']} / {row['field']}" if row["field"] else str(row["rank"])


def _result_line(row):
    return f"{_place(row)} · {row['race']} · {_date(row['date'])}"


# ---------------------------------------------------------------- PDF
def render(data: dict, code: str, verify_url: str, language: str = "es", photo: bytes | None = None) -> bytes:
    with translation.override(language):
        return _render(data, code, verify_url, photo)


def _render(data, code, verify_url, photo=None):
    from reportlab.graphics import renderPDF
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import landscape, letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader, simpleSplit
    from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, NextPageTemplate, PageBreak, PageTemplate,
                                    Paragraph, Spacer, Table, TableStyle)

    page_w, page_h = landscape(letter)
    margin = 12 * mm
    ink = colors.HexColor("#1d2a35")
    muted = colors.HexColor("#5f6b76")
    line = colors.HexColor("#c9d1d8")
    ok = colors.HexColor("#1f7a4d")
    warn = colors.HexColor("#a45d00")
    subject = data["tree"][0]
    generated = _date(data["generated_at"])
    title = subject["name"] or _shown(subject)

    def footer(canvas):
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(muted)
        text = _("Código de verificación %(code)s · Compruébalo en %(url)s · Generado el %(date)s · Página %(n)s") % {
            "code": code, "url": verify_url, "date": generated, "n": canvas.getPageNumber()}
        canvas.drawString(margin, 7 * mm, text)
        canvas.drawRightString(page_w - margin, 7 * mm, "LoftProof · loftproof.cloud")

    # ---------- página 1: el árbol
    def draw_tree(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(ink)
        canvas.setFont("Helvetica-Bold", 16)
        canvas.drawString(margin, page_h - margin - 6, _("Pedigrí de %(name)s") % {"name": title})
        canvas.setFont("Helvetica", 9)
        canvas.setFillColor(muted)
        canvas.drawString(margin, page_h - margin - 20,
                          _("Datos de LoftProof al %(date)s. Puntuación familiar de 0 a 100; los vínculos sin verificar "
                            "se indican en cada paloma.") % {"date": generated})

        qr = QrCodeWidget(verify_url)
        b = qr.getBounds()
        size = 22 * mm
        drawing = Drawing(size, size, transform=[size / (b[2] - b[0]), 0, 0, size / (b[3] - b[1]), 0, 0])
        drawing.add(qr)
        renderPDF.draw(drawing, canvas, page_w - margin - size, page_h - margin - size + 2)
        canvas.setFont("Helvetica-Bold", 8)
        canvas.setFillColor(ink)
        canvas.drawRightString(page_w - margin - size - 4, page_h - margin - 8, code)

        top = page_h - margin - 30 * mm
        bottom = 14 * mm
        height = top - bottom
        cols = [(0, 1), (1, 2), (3, 4), (7, 8)]  # (primera posición, cuántas)
        gap = 4 * mm
        col_w = (page_w - 2 * margin - 3 * gap) / 4
        centers = {}
        for col, (first, count) in enumerate(cols):
            slot = height / count
            box_h = min(slot - 2 * mm, 62 * mm if col == 0 else slot - 2 * mm)
            x = margin + col * (col_w + gap)
            for k in range(count):
                pos = first + k
                cy = top - slot * (k + 0.5)
                if col == 0:
                    cy = top - box_h / 2 - 8 * mm  # arriba: debajo va la explicación de los estados
                centers[pos] = (x, cy, box_h)
                _box(canvas, x, cy, col_w, box_h, data["tree"][pos], pos, col)
        legend_end = _legend(canvas, margin, centers[0][1] - centers[0][2] / 2 - 7 * mm, col_w, bottom)
        if photo:
            _photo(canvas, margin, legend_end - 3 * mm, col_w, bottom)
        # líneas entre generaciones
        canvas.setStrokeColor(line)
        canvas.setLineWidth(0.8)
        for pos in range(7):
            x, cy, _h = centers[pos]
            for child in (2 * pos + 1, 2 * pos + 2):
                cx, ccy, _ch = centers[child]
                mid = x + col_w + gap / 2
                canvas.line(x + col_w, cy, mid, cy)
                canvas.line(mid, cy, mid, ccy)
                canvas.line(mid, ccy, cx, ccy)
        footer(canvas)
        canvas.restoreState()

    def _legend(canvas, x, y, w, bottom):
        """Por qué una paloma sale «sin prueba todavía», «en disputa»…"""
        canvas.setFillColor(ink)
        canvas.setFont("Helvetica-Bold", 7.5)
        canvas.drawString(x, y, _("Qué significa el estado de cada paloma"))
        y -= 3
        for code, label, text in status_notes():
            lines = simpleSplit(f"{label}: {text}", "Helvetica", 6.4, w)
            if y - 7.8 * len(lines) - 3 < bottom:
                break
            y -= 3
            for i, part in enumerate(lines):
                y -= 7.8
                canvas.setFont("Helvetica-Bold" if i == 0 else "Helvetica", 6.4)
                canvas.setFillColor((ok if code == "verified" else warn) if i == 0 else muted)
                if i == 0:  # la etiqueta en negrita y color, el resto normal
                    head = f"{label}:"
                    canvas.drawString(x, y, head)
                    canvas.setFont("Helvetica", 6.4)
                    canvas.setFillColor(muted)
                    canvas.drawString(x + canvas.stringWidth(head + " ", "Helvetica-Bold", 6.4), y,
                                      part[len(head):].lstrip())
                else:
                    canvas.drawString(x, y, part)
        return y

    def _photo(canvas, x, top_y, w, bottom_y):
        """La foto de la paloma, entera y centrada, en el hueco que queda bajo la leyenda."""
        avail_h = top_y - bottom_y
        if avail_h < 20 * mm:  # no cabe: mejor sin foto que una foto diminuta
            return
        try:
            reader = ImageReader(io.BytesIO(photo))
            iw, ih = reader.getSize()
        except Exception:  # noqa: BLE001 - una foto dañada no debe impedir el pedigrí
            return
        scale = min(w / iw, avail_h / ih)
        pw, ph = iw * scale, ih * scale
        px = x + (w - pw) / 2
        py = top_y - ph
        canvas.drawImage(reader, px, py, pw, ph, mask=None)
        canvas.setStrokeColor(line)
        canvas.setLineWidth(0.8)
        canvas.rect(px, py, pw, ph, stroke=1, fill=0)

    def _box(canvas, x, cy, w, h, node, pos, col):
        y = cy - h / 2
        canvas.setStrokeColor(line)
        canvas.setFillColor(colors.white if node else colors.HexColor("#f4f6f8"))
        canvas.roundRect(x, y, w, h, 3, stroke=1, fill=1)
        role = _("Paloma") if pos == 0 else (_("Padre") if pos % 2 == 1 else _("Madre"))
        pad = 2.2 * mm
        ty = y + h - pad - 6
        canvas.setFont("Helvetica", 6.5)
        canvas.setFillColor(muted)
        canvas.drawString(x + pad, ty, role.upper())
        if not node:
            canvas.setFont("Helvetica", 8)
            canvas.drawString(x + pad, ty - 11, _("Sin datos"))
            return
        small = col == 3
        canvas.setFont("Helvetica", 6.5)
        canvas.drawRightString(x + w - pad, ty, _score_text(node.get("score")))
        ty -= 10 if small else 11
        canvas.setFillColor(ink)
        canvas.setFont("Helvetica-Bold", 8 if small else 9.5)
        canvas.drawString(x + pad, ty, _shown(node)[:34])
        details = " · ".join(v for v in (node["name"], _sex(node["sex"]), str(node["year"] or "")) if v)
        lines = []
        if details:
            lines.append(("Helvetica", details))
        if not small:  # en los bisabuelos no cabe todo: mejor un resultado que el dueño
            lines.append(("Helvetica", node["owner"] or ""))
        status_color = ok if node["link_status"] == "verified" else warn
        lines.append(("status", _link(node["link_status"])))
        for row in node["best"]:
            lines.append(("result", _result_line(row)))
        size = 6.3 if small else 7
        lead = size + 1.6
        for kind, text in lines:
            if not text:
                continue
            font = "Helvetica-Oblique" if kind == "status" else "Helvetica"
            for part in simpleSplit(text, font, size, w - 2 * pad)[:2 if kind == "result" and not small else 1]:
                ty -= lead
                if ty < y + pad:
                    return
                canvas.setFont(font, size)
                canvas.setFillColor(status_color if kind == "status" else (ink if kind == "result" else muted))
                canvas.drawString(x + pad, ty, part)

    def later_pages(canvas, doc):
        canvas.saveState()
        footer(canvas)
        canvas.restoreState()

    buffer = io.BytesIO()
    doc = BaseDocTemplate(buffer, pagesize=(page_w, page_h), leftMargin=margin, rightMargin=margin,
                          topMargin=margin, bottomMargin=16 * mm, title=_("Pedigrí %(ring)s") % {"ring": _shown(subject)},
                          author="LoftProof", subject=code)
    frame = Frame(margin, 16 * mm, page_w - 2 * margin, page_h - margin - 16 * mm, id="body")
    doc.addPageTemplates([PageTemplate(id="tree", frames=[frame], onPage=draw_tree),
                          PageTemplate(id="list", frames=[frame], onPage=later_pages)])

    h1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=14, leading=18, textColor=ink, spaceAfter=4)
    h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=ink, spaceBefore=8,
                        spaceAfter=3)
    body = ParagraphStyle("body", fontName="Helvetica", fontSize=8.5, leading=11, textColor=muted)
    cell = ParagraphStyle("cell", fontName="Helvetica", fontSize=7.5, leading=9.5, textColor=ink)

    def table(rows, widths):
        t = Table(rows, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 7.5),
            ("FONT", (0, 1), (-1, -1), "Helvetica", 7.5),
            ("TEXTCOLOR", (0, 0), (-1, 0), muted),
            ("LINEBELOW", (0, 0), (-1, 0), 0.6, line),
            ("LINEBELOW", (0, 1), (-1, -1), 0.25, line),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]))
        return t

    def p(text):
        return Paragraph(escape(str(text)), cell)

    usable = page_w - 2 * margin
    story = [Spacer(1, 1), NextPageTemplate("list"), PageBreak()]
    story.append(Paragraph(escape(_("Resultados de %(name)s y su familia") % {"name": title}), h1))
    story.append(Paragraph(escape(_(
        "Puntuación familiar %(score)s / 100 · resultados usados: %(r)s · parientes con resultados: %(k)s. "
        "Solo se incluyen resultados de fuentes que permiten importarlos.") % {
        "score": _score_text(subject.get("score"), suffix=""), "r": data["score_results"], "k": data["score_relatives"]}), body))

    story.append(Paragraph(escape(_("Resultados de la paloma (%(n)s)") % {"n": data["n_results"]}), h2))
    if data["results"]:
        rows = [[_("Carrera"), _("Tipo"), _("País"), _("Fecha"), _("Puesto")]]
        rows += [[p(r["race"]), p(_tier(r["tier"])), r["country"], _date(r["date"]), _place(r)] for r in data["results"]]
        story.append(table(rows, [usable * 0.5, usable * 0.16, usable * 0.08, usable * 0.12, usable * 0.14]))
    else:
        story.append(Paragraph(escape(_("Sin resultados registrados todavía.")), body))

    story.append(Paragraph(escape(_("Parientes con resultados (%(n)s)") % {"n": data["n_relatives_with_results"]}), h2))
    if data["relatives"]:
        for rel in data["relatives"]:
            head = " · ".join(v for v in (
                str(relation_label(rel["relation"], rel["sex"])), _shown(rel), rel["name"],
                _("puntuación %(s)s") % {"s": _score_text(rel.get("score"), suffix="")}, _link(rel["link_status"])) if v)
            rows = [[_("Carrera"), _("Tipo"), _("Fecha"), _("Puesto")]]
            rows += [[p(r["race"]), p(_tier(r["tier"])), _date(r["date"]), _place(r)] for r in rel["results"]]
            more = rel["n_results"] - len(rel["results"])
            block = [Paragraph(f"<b>{escape(str(head))}</b>", cell),
                     table(rows, [usable * 0.56, usable * 0.16, usable * 0.12, usable * 0.16])]
            if more > 0:
                block.append(Paragraph(escape(_("y %(n)s resultados más") % {"n": more}), body))
            block.append(Spacer(1, 5))
            story.append(KeepTogether(block))
        hidden = data["n_relatives_with_results"] - len(data["relatives"])
        if hidden > 0:
            story.append(Paragraph(escape(_("y %(n)s parientes más con resultados.") % {"n": hidden}), body))
    else:
        story.append(Paragraph(escape(_("Todavía no hay parientes con resultados.")), body))

    story.append(Spacer(1, 8))
    story.append(Paragraph(escape(_(
        "Este documento recoge lo que LoftProof tenía registrado en la fecha indicada. LoftProof no garantiza la "
        "genealogía declarada por los criadores: los vínculos verificados tienen prueba; los demás, no. "
        "Para comprobar que este PDF no se alteró, abre el enlace del pie o escanea el código QR.")), body))
    doc.build(story)
    return buffer.getvalue()
