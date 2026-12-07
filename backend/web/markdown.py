"""Texto de las políticas → HTML seguro. «## » = sección, «### » = subtítulo, «- » = viñeta."""
import re

from django.utils.html import escape
from django.utils.safestring import mark_safe

PLACEHOLDER = re.compile(r"\[[^\]\n]{3,}\]")


def _inline(text):
    return PLACEHOLDER.sub(lambda m: f"<mark>{m.group(0)}</mark>", escape(text))


def render_policy(body: str, prefix: str):
    out, toc, bullets, para = [], [], [], []

    def flush_para():
        if para:
            out.append(f"<p>{_inline(' '.join(para))}</p>")
            para.clear()

    def flush_list():
        if bullets:
            out.append("<ul>" + "".join(f"<li>{_inline(b)}</li>" for b in bullets) + "</ul>")
            bullets.clear()

    for raw in (body or "").splitlines():
        line = raw.strip()
        if not line:
            flush_para()
            flush_list()
        elif line.startswith("### "):
            flush_para()
            flush_list()
            out.append(f"<h3>{_inline(line[4:].strip())}</h3>")
        elif line.startswith("## "):
            flush_para()
            flush_list()
            anchor = f"{prefix}-{len(toc) + 1}"
            title = line[3:].strip()
            toc.append((anchor, re.sub(r"^\d+\.\s*", "", title)))
            out.append(f'<h2 id="{anchor}">{_inline(title)}</h2>')
        elif re.match(r"^[-•]\s", line):
            flush_para()
            bullets.append(re.sub(r"^[-•]\s+", "", line))
        else:
            flush_list()
            para.append(line)
    flush_para()
    flush_list()
    return mark_safe("".join(out)), toc
