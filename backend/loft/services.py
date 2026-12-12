"""Reglas del palomar por años. Todo lo que cambia datos públicos queda sellado en el registro.

Qué es público y qué es privado:
- Privado (solo lo ve el criador): sus años, en qué apartado está cada paloma, sus notas y la
  situación (vendida, perdida…).
- Público: que una paloma nueva existe y quién es su dueño, los padres de un pichón y la
  declaración de pichones de una pareja. Por eso esas operaciones piden la casilla de
  declaración y se registran en el registro encadenado.

Protecciones:
- Una pareja solo cuenta como prueba (declaración de pichones) si la cuenta es dueña de los dos.
- Cada pareja se declara para una región (donde vuelan sus pichones). Para el ranking de esa región solo
  cuentan los pichones puestos en la pareja antes de que empiece allí la temporada de pichones: la fecha
  queda en SeasonBird.declared_at y cambia si el pichón pasa a otra pareja.
- Nadie cambia los padres de una paloma que ya los tiene ni de una paloma de otra cuenta.
- Una paloma importada de resultados (sin dueño) se reclama sola si el palomar coincide con el
  de la cuenta; si no coincide, queda un pedido para que lo decida un administrador.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, models, transaction
from django.db.models import Max
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from ledger.services import append
from legal.models import PolicyVersion
from pigeons.lookup import find_pigeon, own_match
from pigeons.models import BreedingDeclaration, DeclaredYoungster, PairScore, Pigeon, Region
from pigeons.rings import is_ring, ring_key, tidy_ring
from pigeons.scoring import refresh_family

from .models import LoftBird, OwnershipClaim, Pair, PigeonNote, RingSeries, Season, SeasonBird

MIN_YEAR = 1950


class LoftError(Exception):
    pass


# ---------------------------------------------------------------- utilidades
def max_year():
    return timezone.localdate().year + 1


def clean_ring(raw: str) -> str:
    """La anilla tal como la escribió el criador (estándar o personalizada), o LoftError si no parece una."""
    if not is_ring(raw):
        raise LoftError(_("«%(r)s» no parece una anilla: tiene que llevar algún número.") % {"r": str(raw or "")[:40]})
    return tidy_ring(raw)


def _fold(text: str) -> str:
    text = "".join(c for c in unicodedata.normalize("NFD", str(text or "")) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]", "", text.casefold())


GENERIC_LOFT_WORDS = ("loft", "lofts", "palomar", "duiven", "hok", "team", "racing", "pigeons")


def same_loft(label: str, user) -> bool:
    """¿El palomar que figura en los resultados es el de esta cuenta?"""
    target = _fold(label)
    for word in GENERIC_LOFT_WORDS:
        target = target.replace(word, "")
    if len(target) < 3:
        return False
    for mine in (user.loft_name, user.name):
        candidate = _fold(mine)
        for word in GENERIC_LOFT_WORDS:
            candidate = candidate.replace(word, "")
        if len(candidate) >= 3 and (candidate == target or candidate in target or target in candidate):
            return True
    return False


def ai_reads_left(user) -> int:
    """Lecturas con IA que le quedan hoy a la cuenta (pedigríes y registros comparten el límite)."""
    from pedigrees.models import PedigreeUpload

    from .models import RecordUpload

    since = timezone.now() - timedelta(days=1)
    used = (PedigreeUpload.objects.filter(user=user, ai_used=True, created_at__gte=since).count()
            + RecordUpload.objects.filter(user=user, ai_used=True, created_at__gte=since).count())
    return max(0, settings.AI_READS_PER_USER_PER_DAY - used)


def _terms_version():
    terms = PolicyVersion.current(PolicyVersion.Kind.TERMS)
    return terms.version if terms else None


def season_for(user, year: int, create=True) -> Season:
    if not (MIN_YEAR <= int(year) <= max_year()):
        raise LoftError(_("El año tiene que estar entre %(a)s y %(b)s.") % {"a": MIN_YEAR, "b": max_year()})
    if create:
        return Season.objects.get_or_create(user=user, year=int(year))[0]
    return Season.objects.get(user=user, year=int(year))


def track(user, pigeon) -> LoftBird:
    """Apunta la paloma en «todas las que han sido mías»."""
    return LoftBird.objects.get_or_create(user=user, pigeon=pigeon)[0]


def _check_parents(child: Pigeon):
    try:
        child.clean()
    except ValidationError as exc:
        messages = [m for msgs in exc.message_dict.values() for m in msgs]
        raise LoftError(" ".join(messages))


def _link_status_for(user, sire, dam):
    """El vínculo se verifica solo si la cuenta es dueña del padre y de la madre (como en verify_tree)."""
    if sire and dam and sire.owner_id == user.pk and dam.owner_id == user.pk:
        return Pigeon.LinkStatus.VERIFIED
    return Pigeon.LinkStatus.PENDING


# ---------------------------------------------------------------- palomas
@transaction.atomic
def register_pigeon(user, ring: str, *, sex: str = "", name: str = "") -> tuple[Pigeon, str]:
    """Busca o crea la paloma y decide quién figura como dueño.

    Devuelve (paloma, resultado): «new» (creada), «mine», «claimed» (era de resultados y ahora es
    de la cuenta), «request» (pedido de dueño para el administrador) u «other» (de otra cuenta:
    solo queda en el palomar privado)."""
    ring = clean_ring(ring)
    sex = sex if sex in ("M", "H") else ""
    name = (name or "").strip()[:120]
    pigeon = find_pigeon(ring, for_update=True)
    if pigeon is None or pigeon.owner_id != user.pk:
        # «015/26» en la libreta del criador es su «AU 26 015 Corzo Loft» si es la única que encaja.
        own = own_match(user, ring)
        if own is not None:
            pigeon = Pigeon.objects.select_for_update().get(pk=own.pk)
    now = timezone.now()
    if pigeon is None:
        pigeon = Pigeon.objects.create(
            ring=ring, name=name, sex=sex, owner=user, owner_label=user.loft_name.strip(),
            link_status=Pigeon.LinkStatus.PENDING, attested_by=user, attested_at=now,
            attested_terms_version=_terms_version(),
        )
        append(action="loft.register", actor=user, object_type=pigeon._meta.label, object_id=str(pigeon.pk),
               summary=f"{user.display_name} registró la paloma {pigeon.ring_display} en su palomar y declaró que es suya")
        return pigeon, "new"

    if not pigeon.ring_raw and ring != pigeon.ring and ring_key(ring) == pigeon.ring:
        # Solo si es la misma anilla escrita de otra forma, no una variante («AU-2026-CORZ-15») ni una corta.
        pigeon.ring_raw = ring
        pigeon.save(update_fields=["ring_raw"])

    if sex and pigeon.sex and pigeon.sex != sex:
        raise LoftError(_("La paloma %(r)s está registrada como %(s)s.") % {
            "r": pigeon.ring_display, "s": pigeon.get_sex_display().lower()})

    outcome = take_ownership(user, pigeon)
    if outcome in ("other", "request"):
        return pigeon, outcome

    fields = []
    if sex and not pigeon.sex:
        pigeon.sex = sex
        fields.append("sex")
    if name and not pigeon.name:
        pigeon.name = name
        fields.append("name")
    if fields:
        pigeon.save(update_fields=fields)
    return pigeon, outcome


def take_ownership(user, pigeon) -> str:
    """Decide si la cuenta figura como dueña de una paloma que ya existe.

    «mine» (ya era suya), «claimed» (sin dueño y el palomar de los resultados coincide o no hay ninguno:
    pasa a ser suya), «request» (figura a nombre de otro palomar en los resultados: pedido para el
    administrador) u «other» (es de otra cuenta: no se toca)."""
    if pigeon.owner_id == user.pk:
        return "mine"
    if pigeon.owner_id:
        return "other"
    if pigeon.owner_label and not same_loft(pigeon.owner_label, user):
        request_claim(user, pigeon)
        return "request"
    previous = pigeon.owner_label
    pigeon.owner = user
    pigeon.owner_label = user.loft_name.strip()
    pigeon.attested_by, pigeon.attested_at = user, timezone.now()
    pigeon.attested_terms_version = _terms_version()
    pigeon.save(update_fields=["owner", "owner_label", "attested_by", "attested_at", "attested_terms_version"])
    append(action="loft.claim", actor=user, object_type=pigeon._meta.label, object_id=str(pigeon.pk),
           summary=f"{user.display_name} reclamó la paloma {pigeon.ring}"
           + (f" (en los resultados figuraba «{previous}»)" if previous else ""))
    return "claimed"


def request_claim(user, pigeon) -> OwnershipClaim | None:
    """Pedido de dueño para una paloma importada cuyo palomar no coincide con el de la cuenta."""
    try:
        with transaction.atomic():
            return OwnershipClaim.objects.get_or_create(user=user, pigeon=pigeon, status=OwnershipClaim.Status.OPEN,
                                                        defaults={"results_label": pigeon.owner_label[:120]})[0]
    except IntegrityError:
        return OwnershipClaim.objects.filter(user=user, pigeon=pigeon, status=OwnershipClaim.Status.OPEN).first()


def _put_in_season(season, pigeon, category, pair=None) -> SeasonBird:
    now = timezone.now()
    entry, created = SeasonBird.objects.get_or_create(
        season=season, pigeon=pigeon, defaults={"category": category, "pair": pair,
                                                "declared_at": now if pair else None})
    if not created:
        changed = []
        if category == SeasonBird.Category.YOUNG or entry.category != SeasonBird.Category.YOUNG:
            if entry.category != category:
                entry.category = category
                changed.append("category")
        if pair and entry.pair_id != pair.pk:
            # Pasar a otra pareja es una declaración nueva: la fecha que cuenta es la de hoy.
            entry.pair, entry.declared_at = pair, now
            changed += ["pair", "declared_at"]
        if changed:
            entry.save(update_fields=changed)
    return entry


@transaction.atomic
def add_bird(season: Season, ring: str, *, category=SeasonBird.Category.LOFT, name="", sex="") -> tuple[SeasonBird, str]:
    if category not in SeasonBird.Category.values:
        category = SeasonBird.Category.LOFT
    pigeon, outcome = register_pigeon(season.user, ring, sex=sex, name=name)
    track(season.user, pigeon)
    return _put_in_season(season, pigeon, category), outcome


# ---------------------------------------------------------------- parejas
def next_pair_number(season: Season) -> int:
    return (season.pairs.aggregate(m=Max("number"))["m"] or 0) + 1


def pick_region(region=None, user=None) -> Region:
    """La región elegida (tiene que estar disponible) o, si no se elige, la habitual del criador."""
    if region is not None and not isinstance(region, Region):
        region = Region.available().filter(code=str(region)).first()
    if region is None:
        from .deadlines import home_region

        region = home_region(user)
    if region is None or not region.active:
        raise LoftError(_("Elige una región disponible para esta pareja."))
    return region


@transaction.atomic
def add_pair(season: Season, number: int | None, sire_ring: str, dam_ring: str, region=None) -> tuple[Pair, dict]:
    """Crea la pareja (o devuelve la que ya existe con esos dos). Devuelve (pareja, resultados por paloma).

    region: dónde vuelan sus pichones (código o Region); por defecto, la región habitual del criador."""
    region = pick_region(region, season.user)
    user = season.user
    if ring_key(clean_ring(sire_ring)) == ring_key(clean_ring(dam_ring)):
        raise LoftError(_("El macho y la hembra no pueden ser la misma paloma."))
    sire, sire_outcome = register_pigeon(user, sire_ring, sex="M")
    dam, dam_outcome = register_pigeon(user, dam_ring, sex="H")
    existing = Pair.objects.filter(season=season, sire=sire, dam=dam).first()
    if existing:
        return existing, {"sire": sire_outcome, "dam": dam_outcome}
    number = int(number or next_pair_number(season))
    if number < 1:
        raise LoftError(_("El número de pareja tiene que ser 1 o más."))
    if Pair.objects.filter(season=season, number=number).exists():
        raise LoftError(_("Ya tienes una pareja %(n)s en %(y)s.") % {"n": number, "y": season.year})
    for bird in (sire, dam):
        track(user, bird)
        _put_in_season(season, bird, SeasonBird.Category.LOFT)
    pair = Pair.objects.create(season=season, number=number, sire=sire, dam=dam, region=region)
    if sire.owner_id == user.pk and dam.owner_id == user.pk:
        declaration, _created = BreedingDeclaration.objects.get_or_create(
            breeder=user, season=season.year, sire=sire, dam=dam)
        if not Pair.objects.filter(declaration=declaration).exists():
            pair.declaration = declaration
            pair.save(update_fields=["declaration"])
        append(action="loft.pair", actor=user, object_type=pair._meta.label, object_id=str(pair.pk),
               summary=f"{user.display_name} declaró la pareja {number} de {season.year}: {sire.ring} × {dam.ring} "
               f"(región {region.code})")
    _refresh_pair_later(sire.pk, dam.pk)
    return pair, {"sire": sire_outcome, "dam": dam_outcome}


def _refresh_pair_later(sire_id, dam_id):
    from pigeons.pairs import touch_pair

    transaction.on_commit(lambda: touch_pair(sire_id, dam_id))


def split_rings(text: str) -> list[str]:
    parts = re.split(r"[\n,;]+", str(text or ""))
    return [p.strip() for p in parts if p.strip()]


@transaction.atomic
def add_youngster(pair: Pair, ring: str, *, name="", sex="") -> tuple[SeasonBird, str]:
    """Registra un pichón de la pareja. Pone los padres solo si la paloma no los tiene y es de la cuenta."""
    season, user = pair.season, pair.season.user
    pigeon, outcome = register_pigeon(user, ring, sex=sex, name=name)
    if pigeon.pk in (pair.sire_id, pair.dam_id):
        raise LoftError(_("Un pichón no puede ser su propio padre o madre."))
    has_other_parents = ((pigeon.sire_id and pigeon.sire_id != pair.sire_id)
                         or (pigeon.dam_id and pigeon.dam_id != pair.dam_id))
    if has_other_parents:
        raise LoftError(_("La anilla %(r)s ya tiene otros padres registrados en LoftProof. "
                          "Si están mal, ábrelo desde la ficha de la paloma.") % {"r": pigeon.ring_display})
    if pigeon.owner_id == user.pk and not (pigeon.sire_id and pigeon.dam_id):
        pigeon.sire, pigeon.dam = pair.sire, pair.dam
        _check_parents(pigeon)
        pigeon.link_status = _link_status_for(user, pair.sire, pair.dam)
        pigeon.save(update_fields=["sire", "dam", "link_status"])
        append(action="loft.youngster", actor=user, object_type=pigeon._meta.label, object_id=str(pigeon.pk),
               summary=f"{user.display_name} declaró que {pigeon.ring} es hijo de {pair.sire.ring} × {pair.dam.ring} "
               f"(pareja {pair.number} de {season.year})")
    else:
        probe = Pigeon(pk=pigeon.pk, ring=pigeon.ring, year=pigeon.year, sire=pair.sire, dam=pair.dam)
        _check_parents(probe)
    if pair.declaration_id:
        DeclaredYoungster.objects.get_or_create(declaration=pair.declaration, ring=pigeon.ring)
    track(user, pigeon)
    entry = _put_in_season(season, pigeon, SeasonBird.Category.YOUNG, pair=pair)
    update_coverage(season)
    transaction.on_commit(lambda: refresh_family(pigeon))
    return entry, outcome


@transaction.atomic
def remove_pair(pair: Pair):
    user = pair.season.user
    declaration = pair.declaration
    SeasonBird.objects.filter(pair=pair).update(pair=None)
    summary = f"{user.display_name} borró la pareja {pair.number} de {pair.season.year}: {pair.sire.ring} × {pair.dam.ring}"
    pair_id, season = pair.pk, pair.season
    pair.delete()
    if declaration:
        declaration.delete()
        append(action="loft.pair_removed", actor=user, object_type=Pair._meta.label, object_id=str(pair_id),
               summary=summary + " (y su declaración de pichones)")
    update_coverage(season)
    _refresh_pair_later(pair.sire_id, pair.dam_id)


@transaction.atomic
def remove_entry(entry: SeasonBird):
    """Quita la paloma de ese año (privado). Si era pichón de una pareja declarada, se retira de la declaración."""
    in_pair = Pair.objects.filter(season=entry.season).filter(
        models.Q(sire=entry.pigeon) | models.Q(dam=entry.pigeon)).exists()
    if in_pair:
        raise LoftError(_("Esta paloma está en una pareja de este año. Borra antes la pareja."))
    pair = entry.pair
    if pair and pair.declaration_id:
        DeclaredYoungster.objects.filter(declaration=pair.declaration, ring=entry.pigeon.ring).delete()
    season = entry.season
    entry.delete()
    if pair:
        update_coverage(season)
        _refresh_pair_later(pair.sire_id, pair.dam_id)


# ---------------------------------------------------------------- notas
def add_note(user, pigeon, category: str, body: str = "", happened_on=None) -> PigeonNote:
    record = LoftBird.objects.filter(user=user, pigeon=pigeon).first()
    if record is None:
        raise LoftError(_("Solo puedes anotar palomas que son o fueron tuyas."))
    if category not in PigeonNote.Category.values:
        raise LoftError(_("Elige una categoría."))
    body = (body or "").strip()[:1000]
    if category == PigeonNote.Category.OTHER and not body:
        raise LoftError(_("Escribe la nota."))
    note = PigeonNote.objects.create(user=user, pigeon=pigeon, category=category, body=body, happened_on=happened_on)
    status = PigeonNote.STATUS_FOR.get(category)
    if status:
        record.status = status
        record.status_at = happened_on or timezone.localdate()
        record.save(update_fields=["status", "status_at"])
        _refresh_parents_later(pigeon)  # perdida o muerta cuenta en el ranking si no tiene resultados
    return note


def set_active(user, pigeon):
    LoftBird.objects.filter(user=user, pigeon=pigeon).update(status=LoftBird.Status.ACTIVE, status_at=timezone.localdate())
    _refresh_parents_later(pigeon)


def _refresh_parents_later(pigeon):
    if pigeon.sire_id and pigeon.dam_id:
        _refresh_pair_later(pigeon.sire_id, pigeon.dam_id)


# ---------------------------------------------------------------- series de anillas y palomar completo
_TRAILING_NUMBER = re.compile(r"^(.*?)(\d+)$")


def _split_ring(key: str):
    """«US-27-AU-ARPU-00123» → («US-27-AU-ARPU-», 123). None si no termina en número."""
    match = _TRAILING_NUMBER.match(key or "")
    return (match.group(1), int(match.group(2))) if match else None


def series_base(prefix: str) -> str:
    """La parte fija de las anillas de una serie, con la misma clave interna que usan las palomas."""
    split = _split_ring(ring_key(f"{prefix} 1"))
    return split[0] if split else ""


def clean_series(prefix: str, first, last) -> tuple[str, int, int]:
    prefix = " ".join(str(prefix or "").split())[:30]
    if not prefix or not series_base(prefix):
        raise LoftError(_("Escribe el principio de la anilla tal como va impreso, por ejemplo «AU 2027 ARPU»."))
    try:
        first, last = int(first), int(last)
    except (TypeError, ValueError):
        raise LoftError(_("Los números de la serie tienen que ser números enteros."))
    if first < 0 or last < first:
        raise LoftError(_("El último número tiene que ser igual o mayor que el primero."))
    if last - first + 1 > RingSeries.MAX_SIZE:
        raise LoftError(_("Una serie puede tener como máximo %(n)s anillas. Divídela en varias.") % {
            "n": RingSeries.MAX_SIZE})
    return prefix, first, last


MAX_SERIES_PER_SEASON = 30


def complete_threshold() -> float:
    from pigeons.scoring import get_params

    return get_params().complete_coverage


@transaction.atomic
def add_ring_series(season: Season, prefix: str, first, last) -> RingSeries:
    prefix, first, last = clean_series(prefix, first, last)
    if season.ring_series.count() >= MAX_SERIES_PER_SEASON:
        raise LoftError(_("Como máximo %(n)s series por año.") % {"n": MAX_SERIES_PER_SEASON})
    base = series_base(prefix)
    for other in season.ring_series.all():
        if series_base(other.prefix) == base and first <= other.last and other.first <= last:
            raise LoftError(_("Esa serie se cruza con otra que ya diste: %(s)s.") % {"s": str(other)})
    series = RingSeries.objects.create(season=season, prefix=prefix, first=first, last=last)
    append(action="loft.ring_series", actor=season.user, object_type=RingSeries._meta.label, object_id=str(series.pk),
           summary=f"{season.user.display_name} declaró la serie de anillas {series} de {season.year}")
    update_coverage(season)
    return series


@transaction.atomic
def remove_ring_series(series: RingSeries) -> None:
    season = series.season
    append(action="loft.ring_series_removed", actor=season.user, object_type=RingSeries._meta.label,
           object_id=str(series.pk), summary=f"{season.user.display_name} borró la serie {series} de {season.year}")
    series.delete()
    update_coverage(season)


def update_coverage(season: Season) -> None:
    """Cuántas anillas compradas declaró como pichones de sus parejas. Si cambia, sus parejas se recalculan."""
    wanted = set()
    for series in season.ring_series.all():
        base = series_base(series.prefix)
        wanted.update((base, n) for n in range(series.first, series.last + 1))
    declared = 0
    if wanted:
        found = set()
        for ring in (SeasonBird.objects.filter(season=season, category=SeasonBird.Category.YOUNG, pair__isnull=False)
                     .values_list("pigeon__ring", flat=True)):
            split = _split_ring(ring)
            if split in wanted:
                found.add(split)
        declared = len(found)
    total = len(wanted)
    coverage = round(declared / total, 4) if total else None
    if (season.ring_total, season.ring_declared, season.ring_coverage) == (total, declared, coverage):
        return
    season.ring_total, season.ring_declared, season.ring_coverage = total, declared, coverage
    season.save(update_fields=["ring_total", "ring_declared", "ring_coverage"])
    pairs = list(season.pairs.values_list("sire_id", "dam_id"))
    if pairs:
        condition = models.Q()
        for sire_id, dam_id in pairs:
            condition |= models.Q(sire_id=sire_id, dam_id=dam_id)
        PairScore.objects.filter(condition).update(stale=True)  # el temporizador las recalcula


# ---------------------------------------------------------------- resumen
OUTCOME_MESSAGES = {
    "request": gettext_lazy("%(r)s figura en resultados a nombre de otro palomar. La guardamos en tu palomar y un "
                 "administrador revisará si puedes figurar como dueño."),
    "other": gettext_lazy("%(r)s es de otra cuenta. Queda solo en tu palomar privado; no cambia su ficha pública."),
}


def outcome_message(ring, outcome):
    template = OUTCOME_MESSAGES.get(outcome)
    return str(template) % {"r": ring} if template else ""


# ---------------------------------------------------------------- corregir datos de una paloma propia
@transaction.atomic
def edit_pigeon(user, pigeon, *, name: str, sex: str) -> list[str]:
    """El dueño corrige nombre y sexo. El sexo no se cambia si ya actúa como padre o madre en algún sitio."""
    pigeon = Pigeon.objects.select_for_update().get(pk=pigeon.pk)
    if pigeon.owner_id != user.pk:
        raise LoftError(_("Solo el dueño puede corregir los datos de esta paloma."))
    name = (name or "").strip()[:120]
    sex = sex if sex in ("M", "H") else ""
    changed = []
    if name != pigeon.name:
        changed.append("name")
    if sex != pigeon.sex:
        acts_as_parent = (
            Pigeon.objects.filter(models.Q(sire=pigeon) | models.Q(dam=pigeon)).exists()
            or Pair.objects.filter(models.Q(sire=pigeon) | models.Q(dam=pigeon)).exists()
            or BreedingDeclaration.objects.filter(models.Q(sire=pigeon) | models.Q(dam=pigeon)).exists()
        )
        if pigeon.sex and acts_as_parent:
            raise LoftError(_("No se puede cambiar el sexo: la paloma ya figura como padre o madre. "
                              "Si está mal, escríbenos."))
        changed.append("sex")
    if not changed:
        return []
    before = {"name": pigeon.name, "sex": pigeon.sex}
    pigeon.name, pigeon.sex = name, sex
    pigeon.save(update_fields=changed)
    append(action="pigeon.edit", actor=user, object_type=pigeon._meta.label, object_id=str(pigeon.pk),
           summary=f"{user.display_name} corrigió {', '.join(changed)} de {pigeon.ring}",
           data={"before": before, "after": {"name": name, "sex": sex}})
    return changed


# ---------------------------------------------------------------- exportar a CSV
_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def csv_cell(value) -> str:
    """Evita que una hoja de cálculo ejecute como fórmula un texto escrito por alguien."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(_FORMULA) else text


def save_bird_photo(record: LoftBird, jpeg: bytes) -> None:
    """Guarda la foto (ya reducida y sin metadatos) de una paloma del palomar y borra la anterior."""
    from django.core.files.base import ContentFile

    old = record.photo.name if record.photo else ""
    record.photo.save("foto.jpg", ContentFile(jpeg), save=False)  # el nombre real lo pone bird_photo_path
    record.save(update_fields=["photo"])
    if old and old != record.photo.name:
        record.photo.storage.delete(old)
