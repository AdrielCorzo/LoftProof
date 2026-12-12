"""Da de alta (o actualiza) las fichas auditadas de directory/listings.py.

  python manage.py cargar_directorio             # carga y publica las que tienen la auditoría completa
  python manage.py cargar_directorio --simular   # enseña lo que haría, sin guardar nada

Es seguro ejecutarlo varias veces. No toca una ficha que el organizador ya confirmó o cambió (manda lo suyo), ni
vuelve a dar de alta una que pidió eliminar. No envía ningún correo.
"""
from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from directory import services
from directory.listings import LISTINGS
from directory.models import Audit, Listing, ListingEvent

MILE = Decimal("1.609344")
DATES = ("intake_from", "intake_to", "replacements_until", "partner_since")
MONEY = ("perch_fee", "activation_fee", "prize_total", "dues")
CHECKS = ("site_ok", "place_ok", "fees_ok", "calendar_ok", "contact_ok")


def _date(value):
    return date.fromisoformat(value) if isinstance(value, str) else value


def _km(event):
    if event.get("distance_miles") is not None:
        return (Decimal(str(event["distance_miles"])) * MILE).quantize(Decimal("0.1"))
    if event.get("distance_km") is not None:
        return Decimal(str(event["distance_km"]))
    return None


class Command(BaseCommand):
    help = "Carga las fichas auditadas del directorio (one loft y clubes) y publica las completas."

    def add_arguments(self, parser):
        parser.add_argument("--simular", action="store_true", help="No guardar nada.")

    def handle(self, *args, **options):
        counts = {"creadas": 0, "actualizadas": 0, "publicadas": 0, "sin tocar": 0}
        for item in LISTINGS:
            item = dict(item)
            events, audit = item.pop("events", []), item.pop("audit")
            existing = Listing.objects.filter(slug=item["slug"]).first()
            if existing and existing.status == Listing.Status.REMOVED:
                self.stdout.write(f"- {item['name']}: el organizador pidió eliminarla; no se vuelve a cargar.")
                counts["sin tocar"] += 1
                continue
            if existing and existing.confirmed_at:
                self.stdout.write(f"- {item['name']}: el organizador ya la actualizó; se respeta lo suyo.")
                counts["sin tocar"] += 1
                continue
            if options["simular"]:
                self.stdout.write(f"- {item['name']}: se {'actualizaría' if existing else 'crearía'}.")
                continue
            with transaction.atomic():
                listing = self._save(existing, item, events)
                complete = self._audit(listing, audit)
                counts["actualizadas" if existing else "creadas"] += 1
                if complete and listing.status != Listing.Status.PUBLISHED:
                    services.publish(listing)
                    counts["publicadas"] += 1
                elif complete:
                    listing.reviewed_at = listing.latest_audit.date
                    listing.save(update_fields=["reviewed_at", "updated_at"])
            state = "publicada" if listing.status == Listing.Status.PUBLISHED else "en auditoría (incompleta)"
            self.stdout.write(f"- {listing.name}: {state}.")
        self.stdout.write(", ".join(f"{n} {label}" for label, n in counts.items()) + ".")

    def _save(self, existing, item, events):
        listing = existing or Listing()
        for name, value in item.items():
            if name in DATES:
                value = _date(value)
            elif name in MONEY and value is not None:
                value = Decimal(str(value))
            setattr(listing, name, value)
        listing.full_clean(exclude=["account"])
        listing.save()
        listing.events.all().delete()
        ListingEvent.objects.bulk_create([
            ListingEvent(listing=listing, position=position, kind=event.get("kind", "race"),
                         name=event.get("name", ""), date=_date(event.get("date")), date_to=_date(event.get("date_to")),
                         when=event.get("when", ""), distance_km=_km(event), note=event.get("note", ""))
            for position, event in enumerate(events, start=1)])
        return listing

    def _audit(self, listing, audit):
        """Añade la auditoría si no está ya (misma fecha). Devuelve si la última está completa.

        Si ya hay una de ese día cargada desde este archivo (sin auditor), se actualiza con lo que diga ahora: así
        entran las correcciones del mismo día (p. ej. los emails verificados). Las hechas a mano en el panel no se
        tocan.
        """
        day = _date(audit["date"])
        fields = {
            "sources": "\n".join(audit["sources"]), "notes": audit.get("notes", ""),
            "result": Audit.Result.COMPLETE if audit.get("complete") else Audit.Result.INCOMPLETE,
            **{name: bool(audit.get(name)) for name in CHECKS},
        }
        same_day = listing.audits.filter(date=day)
        if not same_day.exists():
            services.record_audit(listing, date=day, **fields)
        else:
            loaded = same_day.filter(auditor__isnull=True).first()
            if loaded and any(getattr(loaded, name) != value for name, value in fields.items()):
                for name, value in fields.items():
                    setattr(loaded, name, value)
                loaded.full_clean()
                loaded.save()
        latest = listing.latest_audit
        return latest is not None and latest.is_complete
