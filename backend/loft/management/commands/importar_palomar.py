"""Importa el palomar de un criador desde un archivo JSON revisado (formato «loftproof-palomar-1»).

Uso (en el servidor):

    python manage.py importar_palomar --email criador@ejemplo.com --archivo palomar.json            # simulación
    python manage.py importar_palomar --email criador@ejemplo.com --archivo palomar.json --aplicar  # guarda

Sin --aplicar no guarda nada: hace todo dentro de una transacción, enseña el resumen y la deshace.

Qué hace, con las mismas reglas que el panel del criador (loft/services.py):
- Crea los años, las parejas numeradas (región del archivo) y sus pichones.
- Todo entra «sin verificar»: los pichones quedan con el vínculo pendiente de prueba aunque la cuenta sea dueña
  del padre y de la madre.
- Guarda las otras formas de escribir cada anilla como variantes (solo las completas; ver pigeons/lookup.py),
  para que los resultados de Benzing o de los derbies encuentren la paloma.
- Apunta la situación (regalada, perdida, muerta, vendida) y una nota privada con color, línea, nacimiento y
  las grafías de la libreta.
- No toca palomas de otras cuentas ni cambia padres ya registrados: lo informa como error y sigue.
- Se puede repetir: lo que ya existe no se duplica.

Las secciones «para_corregir» y «por_confirmar» del archivo no se importan.
"""
import json
from collections import Counter
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from loft import services
from loft.models import PigeonNote, SeasonBird
from loft.services import LoftError
from pigeons.lookup import add_alias
from pigeons.models import Pigeon

FORMAT = "loftproof-palomar-1"
SITUATIONS = {
    "regalada": PigeonNote.Category.GIFTED,
    "vendida": PigeonNote.Category.SOLD,
    "perdida": PigeonNote.Category.LOST,
    "muerta": PigeonNote.Category.DEAD,
}
SEX = {"M": "M", "H": "H", "MACHO": "M", "HEMBRA": "H"}


class Rollback(Exception):
    pass


def info_note(item: dict, source: str) -> str:
    parts = [f"Importado de tu registro ({source})."] if source else ["Importado de tu registro."]
    for label, key in (("Color", "color"), ("Línea u origen", "linea"), ("Nació", "nacio")):
        if item.get(key):
            parts.append(f"{label}: {item[key]}.")
    if item.get("variantes"):
        parts.append("Otras formas de escribir la anilla: " + ", ".join(item["variantes"]) + ".")
    if item.get("nota"):
        parts.append(item["nota"])
    return " ".join(parts)[:1000]


class Command(BaseCommand):
    help = "Importa el palomar de un criador desde un JSON revisado. Sin --aplicar, solo simula."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True, help="Email de la cuenta del criador.")
        parser.add_argument("--archivo", required=True, help="Ruta del JSON (formato loftproof-palomar-1).")
        parser.add_argument("--aplicar", action="store_true", help="Guardar de verdad. Sin esto, solo simula.")

    def handle(self, *args, **opts):
        path = Path(opts["archivo"])
        if not path.is_file():
            raise CommandError(f"No encuentro el archivo {path}.")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CommandError(f"El archivo no es un JSON válido: {exc}")
        if data.get("formato") != FORMAT:
            raise CommandError(f"El archivo no tiene el formato «{FORMAT}».")
        user = get_user_model().objects.filter(email__iexact=opts["email"].strip()).first()
        if user is None:
            raise CommandError("No hay ninguna cuenta con ese email.")

        self.user = user
        self.region = data.get("region") or None
        self.source = str(data.get("fuente") or "")[:200]
        self.stats = Counter()
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.done: set[int] = set()

        try:
            with transaction.atomic():
                for season_data in data.get("temporadas", []):
                    self.import_season(season_data)
                if not opts["aplicar"]:
                    raise Rollback
        except Rollback:
            pass
        self.report(applied=opts["aplicar"])

    # ------------------------------------------------------------ años, parejas y pichones
    def import_season(self, season_data):
        try:
            season = services.season_for(self.user, int(season_data["ano"]))
        except (KeyError, TypeError, ValueError, LoftError) as exc:
            self.errors.append(f"Año {season_data.get('ano')!r}: {exc}")
            return
        for pair_data in season_data.get("parejas", []):
            self.import_pair(season, pair_data)
        for other in season_data.get("otras", []):
            self.step(f"{season.year} · {other.get('anilla')}", self.import_other, season, other)

    def step(self, label, func, *args):
        """Cada paso en su propio punto de guardado: si falla, se informa y se sigue con lo demás."""
        try:
            with transaction.atomic():
                return func(*args)
        except LoftError as exc:
            self.errors.append(f"{label}: {exc}")
        return None

    def import_pair(self, season, pair_data):
        sire, dam = pair_data.get("macho") or {}, pair_data.get("hembra") or {}
        label = f"{season.year} · pareja {pair_data.get('numero')}"
        result = self.step(label, services.add_pair, season, pair_data.get("numero"), sire.get("anilla", ""),
                           dam.get("anilla", ""), self.region)
        if result is None:
            return
        pair, outcomes = result
        self.stats["parejas"] += 1
        for role, item, pigeon in (("sire", sire, pair.sire), ("dam", dam, pair.dam)):
            self.count_outcome(outcomes[role], pigeon)
            self.describe(pigeon, item)
        for kid in pair_data.get("pichones", []):
            self.step(f"{label} · {kid.get('anilla')}", self.import_youngster, pair, kid)

    def import_youngster(self, pair, kid):
        entry, outcome = services.add_youngster(pair, kid.get("anilla", ""), name=kid.get("nombre", ""),
                                                sex=SEX.get(str(kid.get("sexo", "")).upper(), ""))
        pigeon = entry.pigeon
        if pigeon.owner_id == self.user.pk and pigeon.link_status == Pigeon.LinkStatus.VERIFIED:
            # Lo importado entra sin verificar, aunque la pareja sea de la misma cuenta.
            Pigeon.objects.filter(pk=pigeon.pk).update(link_status=Pigeon.LinkStatus.PENDING)
        self.stats["pichones"] += 1
        self.count_outcome(outcome, pigeon)
        self.describe(pigeon, kid)

    def import_other(self, season, item):
        category = item.get("apartado") if item.get("apartado") in SeasonBird.Category.values else SeasonBird.Category.OTHER
        entry, outcome = services.add_bird(season, item.get("anilla", ""), category=category,
                                           name=item.get("nombre", ""), sex=SEX.get(str(item.get("sexo", "")).upper(), ""))
        self.stats["otras"] += 1
        self.count_outcome(outcome, entry.pigeon)
        self.describe(entry.pigeon, item)

    # ------------------------------------------------------------ variantes, notas y situación
    def describe(self, pigeon, item):
        if pigeon.pk in self.done:
            return
        self.done.add(pigeon.pk)
        if pigeon.owner_id == self.user.pk:
            for variant in item.get("variantes", []):
                self.stats[f"variantes_{add_alias(pigeon, variant, source=self.source)}"] += 1
        body = info_note(item, self.source)
        if not PigeonNote.objects.filter(user=self.user, pigeon=pigeon, category=PigeonNote.Category.OTHER,
                                         body=body).exists():
            services.add_note(self.user, pigeon, PigeonNote.Category.OTHER, body)
            self.stats["notas"] += 1
        situation = SITUATIONS.get(str(item.get("situacion", "")).lower())
        if situation and not PigeonNote.objects.filter(user=self.user, pigeon=pigeon, category=situation).exists():
            services.add_note(self.user, pigeon, situation, item.get("nota_situacion", ""))
            self.stats[f"situacion_{situation}"] += 1

    def count_outcome(self, outcome, pigeon):
        self.stats[f"palomas_{outcome}"] += 1
        if outcome == "other":
            self.warnings.append(f"{pigeon.ring_display} es de otra cuenta: quedó solo en el palomar privado.")
        elif outcome == "request":
            self.warnings.append(f"{pigeon.ring_display} figura en resultados de otro palomar: queda un pedido de "
                                 "dueño para el administrador.")

    # ------------------------------------------------------------ resumen
    def report(self, applied):
        s = self.stats
        out = self.stdout
        out.write(self.style.SUCCESS("GUARDADO") if applied else self.style.WARNING(
            "SIMULACIÓN: no se guardó nada. Repite con --aplicar para guardar."))
        out.write(f"Cuenta: {self.user.display_name}")
        out.write(f"Parejas: {s['parejas']} · pichones: {s['pichones']} · otras palomas: {s['otras']}")
        out.write(f"Palomas nuevas: {s['palomas_new']} · ya eran de la cuenta: {s['palomas_mine']} · "
                  f"reclamadas de resultados: {s['palomas_claimed']} · de otra cuenta: {s['palomas_other']} · "
                  f"pedido de dueño: {s['palomas_request']}")
        out.write(f"Variantes de anilla guardadas: {s['variantes_added']} (ya estaban: {s['variantes_exists']}; "
                  f"cortas, solo dentro del palomar: {s['variantes_short']}; de otra paloma, no se guardan: "
                  f"{s['variantes_taken']})")
        out.write(f"Notas privadas: {s['notas']} · regaladas: {s['situacion_gifted']} · vendidas: {s['situacion_sold']} · "
                  f"perdidas: {s['situacion_lost']} · muertas: {s['situacion_dead']}")
        for line in self.warnings:
            out.write(self.style.WARNING(f"Aviso: {line}"))
        for line in self.errors:
            out.write(self.style.ERROR(f"No se importó: {line}"))
        if not self.errors and not self.warnings:
            out.write("Sin errores ni avisos.")
