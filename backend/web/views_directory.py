"""Directorio de one loft y clubes: las páginas públicas y lo que hace el organizador con su ficha."""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.utils.translation import gettext as _
from django.utils.translation import ngettext
from django.views.decorators.http import require_POST

from directory import entries, races, services
from directory.models import Listing
from notify import emails
from notify.services import email_user

from . import directory, seo, throttle
from .forms_directory import ClaimForm, EntriesForm, EventFormSet, ListingForm, ResultsForm, SetupForm


def _absolute(request, path):
    return request.build_absolute_uri(path)


# ---------------------------------------------------------------- páginas públicas
def index(request, kind, country="", region="", city=""):
    """El directorio de un lugar. Con el formulario (?pais=us&estado=fl&ciudad=ocala) se salta a su dirección."""
    if any(name in request.GET for name in ("pais", "estado", "ciudad")):
        pais, estado, ciudad = (request.GET.get(name, "").strip().lower()[:80] for name in ("pais", "estado", "ciudad"))
        if len(pais) == 2 and pais.isalpha():
            # El lugar más concreto que exista: si la ciudad no es de ese estado, se queda en el estado.
            for place in ((estado, ciudad), (estado, ""), ("", "")):
                if place[1] and not place[0]:
                    continue
                if directory.scope(kind, pais.upper(), *place) is not None:
                    return redirect(directory.index_url(kind, pais.upper(), *place))
        return redirect(directory.index_url(kind))
    data = directory.scope(kind, country, region, city)
    if data is None:
        raise Http404
    title, description, h1 = directory.meta(kind, data["place"])
    page = Paginator(data["listings"], directory.PAGE_SIZE).get_page(request.GET.get("p"))
    trail = directory.crumbs(kind, country, region, city, data)
    questions = directory.questions(kind) if not (country or request.GET) else []
    json_ld = ""
    if seo.is_indexable(request):
        items = [(_("Inicio"), _absolute(request, reverse("web:home")))]
        items += [(name, _absolute(request, url)) for name, url in trail]
        nodes = [seo.webpage(request, title, description, _modified(data["listings"]), breadcrumb=True),
                 seo.breadcrumb_list(request, items)]
        if questions:
            nodes.append(seo.faq_page(questions))
        json_ld = mark_safe(seo.graph(*nodes))
    totals = directory.published(kind)
    return render(request, "web/directory.html", {
        "seo_title": title, "seo_description": description, "h1": h1, "json_ld": json_ld,
        "kind": kind, "is_one_loft": kind == Listing.Kind.ONE_LOFT, "texts": directory.TEXTS[kind],
        "page": page, "trail": trail, "questions": questions, "modified": _modified(data["listings"]),
        "countries": data["countries"], "regions": data["regions"], "cities": data["cities"],
        "region_label": data["region_label"], "place": data["place"],
        "country": country.lower(), "region": region, "city": city,
        "total": totals.count(), "country_total": len(data["countries"]),
        "form_action": directory.index_url(kind),
    })


def _modified(listings):
    from django.db.models import Max
    from django.utils import timezone

    return listings.aggregate(d=Max("reviewed_at"))["d"] or timezone.localdate()


def listing_detail(request, kind, slug):
    listing = get_object_or_404(Listing, kind=kind, slug=slug, status=Listing.Status.PUBLISHED)
    events = list(listing.events.all())
    audit = listing.audits.filter(result="complete").order_by("-date", "-id").first()
    is_one_loft = listing.is_one_loft
    if is_one_loft:
        title = _("%(name)s: percha, activación y fechas (%(year)s)") % {"name": listing.name, "year": listing.season}
        description = _("%(name)s, derby one loft en %(place)s: palomas que acepta, percha, activación, premios y "
                        "calendario. Ficha revisada por LoftProof.") % {"name": listing.name, "place": listing.place}
    else:
        title = _("%(name)s: club de palomas mensajeras en %(place)s") % {"name": listing.name,
                                                                         "place": listing.city or listing.region_name}
        description = _("%(name)s, club de palomas mensajeras en %(place)s: dónde está, federación, combine y "
                        "calendario. Ficha revisada por LoftProof.") % {"name": listing.name, "place": listing.place}
    trail = directory.crumbs(kind, listing.country)
    if listing.region_slug:
        trail.append((listing.region_name, directory.index_url(kind, listing.country, listing.region_slug)))
    json_ld = ""
    if seo.is_indexable(request):
        items = [(_("Inicio"), _absolute(request, reverse("web:home")))]
        items += [(name, _absolute(request, url)) for name, url in trail]
        items.append((listing.name, _absolute(request, request.path)))
        json_ld = mark_safe(seo.graph(
            seo.webpage(request, title, description, listing.reviewed_at or listing.updated_at.date(),
                        breadcrumb=True),
            seo.breadcrumb_list(request, items), _organization(request, listing)))
    return render(request, "web/listing.html", {
        "seo_title": title, "seo_description": description[:300], "json_ld": json_ld,
        "listing": listing, "events": events, "audit": audit, "trail": trail, "kind": kind,
        "is_one_loft": is_one_loft, "profile": listing.profile, "can_edit": services.can_edit(request.user, listing),
        "deadline": services.pedigree_deadline(listing), "stats": races.pedigree_stats(listing),
        "ref_code": services.referral_code(listing),
        "top": races.TOP,
    })


def _organization(request, listing):
    """La ficha como organización deportiva para los buscadores. Solo lo que se ve en la página."""
    address = {"@type": "PostalAddress", "addressCountry": listing.country}
    for key, value in (("streetAddress", listing.address), ("addressLocality", listing.city),
                       ("addressRegion", listing.region_name), ("postalCode", listing.postal_code)):
        if value:
            address[key] = value
    data = {"@type": "SportsOrganization", "@id": _absolute(request, request.path) + "#org", "name": listing.name,
            "sport": "Pigeon racing", "address": address}
    if listing.website:
        data["url"] = listing.website
    return data


# ---------------------------------------------------------------- el organizador, desde el enlace de su correo
def _from_token(token, max_age=None):
    listing = services.listing_from_token(token, max_age=max_age)
    if listing is None:
        raise Http404
    return listing


def listing_manage(request, token):
    """La página del organizador. Si la ficha todavía no tiene email (se le avisó por teléfono, WhatsApp o su
    formulario de contacto), aquí escribe el suyo y le llega el enlace para crear la contraseña."""
    listing = _from_token(token)
    removed = listing.status == Listing.Status.REMOVED
    form = None
    if not removed and not listing.contact_email:
        form = ClaimForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            ident = f"listing-{listing.pk}"
            if throttle.is_blocked("dirclaim", ident, settings.DIRECTORY_ACCESS_EMAILS_PER_HOUR):
                messages.error(request, _("Demasiados intentos. Prueba dentro de una hora."))
                return redirect("web:listing_manage", token=token)
            throttle.hit("dirclaim", ident, 3600)
            services.claim_email(listing, form.cleaned_data["email"])
            user = services.ensure_account(listing)
            sent = email_user(user, lambda: emails.organizer_access(listing.name),
                              url=services.entry_path(listing, user), button=emails.BUTTON_PASSWORD, now=True)
            if sent:
                messages.success(request, _("Te enviamos un enlace a %(email)s para crear tu contraseña.")
                                 % {"email": _masked(user.email)})
            else:
                messages.error(request, _("No pudimos enviar el correo. Prueba más tarde o escríbenos a %(contact)s.")
                               % {"contact": settings.CONTACT_EMAIL})
            return redirect("web:listing_manage", token=token)
    return render(request, "web/listing_manage.html", {"listing": listing, "token": token, "removed": removed,
                                                       "claim_form": form})


def listing_password(request, token):
    """El enlace del correo de bienvenida: el organizador crea su contraseña, acepta las normas y entra a su
    ficha. Solo sirve mientras la cuenta no tenga contraseña."""
    listing, user, expired = services.read_setup_token(token)
    if listing is None:
        raise Http404
    edit = reverse("web:listing_edit", args=[listing.slug])
    if user.has_usable_password():
        messages.info(request, _("Ya creaste tu contraseña. Entra con tu email."))
        return redirect(f"{reverse('web:login')}?next={edit}")
    if expired:
        messages.warning(request, _("Este enlace caducó. Pide uno nuevo y te llega al mismo email."))
        return redirect(services.manage_path(listing))
    form = SetupForm(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        user.email_verified = True  # llegó por un enlace enviado a ese email
        user.save(update_fields=["email_verified"])
        services.accept_rules(user, ip=throttle.client_ip(request) or None,
                              user_agent=request.META.get("HTTP_USER_AGENT", "")[:300])
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, _("Contraseña creada. Esta es tu ficha: corrige lo que haga falta."))
        return redirect(edit)
    return render(request, "web/listing_password.html", {"listing": listing, "form": form, "username": user.email,
                                                         "listing_token": services.token_for(listing)})


@require_POST
def listing_access(request, token):
    """Envía al email de contacto de la ficha el enlace para elegir contraseña. Solo lo recibe quien lee ese buzón."""
    listing = _from_token(token, max_age=services.TOKEN_MAX_AGE)
    if listing.status == Listing.Status.REMOVED:
        raise Http404
    ident = f"listing-{listing.pk}"
    if throttle.is_blocked("diraccess", ident, settings.DIRECTORY_ACCESS_EMAILS_PER_HOUR):
        messages.error(request, _("Ya te enviamos el enlace varias veces. Prueba dentro de una hora."))
        return redirect("web:listing_manage", token=token)
    throttle.hit("diraccess", ident, 3600)
    try:
        user = services.ensure_account(listing)
    except services.DirectoryError:
        raise Http404
    sent = email_user(user, lambda: emails.organizer_access(listing.name), url=services.password_path(user),
                      button=emails.BUTTON_PASSWORD, now=True)
    if sent:
        messages.success(request, _("Te enviamos un enlace a %(email)s para elegir tu contraseña. Caduca en 2 horas.")
                         % {"email": _masked(user.email)})
    else:
        messages.error(request, _("No pudimos enviar el correo. Prueba más tarde o escríbenos a %(contact)s.")
                       % {"contact": settings.CONTACT_EMAIL})
    return redirect("web:listing_manage", token=token)


def _masked(email):
    name, _at, domain = email.partition("@")
    return f"{name[:1]}•••@{domain}"


def listing_optout(request, token):
    listing = _from_token(token)
    done = listing.email_opt_out
    if request.method == "POST" and not done:
        services.opt_out(listing)
        done = True
    return render(request, "web/listing_optout.html", {"listing": listing, "done": done, "token": token})


def listing_remove(request, token):
    listing = _from_token(token, max_age=services.TOKEN_MAX_AGE)
    removed = listing.status == Listing.Status.REMOVED
    outcome = ""
    name = listing.name
    if request.method == "POST" and not removed:
        mine = request.user.is_authenticated and listing.account_id == request.user.pk
        outcome = services.remove(listing)
        removed = True
        if mine and outcome in ("deleted", "closed"):
            logout(request)
    return render(request, "web/listing_remove.html", {"listing": listing, "name": name, "removed": removed,
                                                       "outcome": outcome, "token": token})


# ---------------------------------------------------------------- el organizador, con su cuenta
@login_required
def listing_edit(request, slug):
    from django.conf import settings as conf

    from directory import results

    listing = get_object_or_404(Listing.objects.exclude(status=Listing.Status.REMOVED), slug=slug,
                                account=request.user)
    miles = listing.profile.miles
    here = reverse("web:listing_edit", args=[listing.slug])
    posted = request.method == "POST"
    if posted and "confirm" in request.POST:
        services.confirm(listing, request.user)
        messages.success(request, _("Gracias: quedó anotado que la ficha está al día."))
        return redirect(here)
    sending_entries = posted and "entries" in request.POST and listing.is_one_loft
    entries_form = EntriesForm(request.POST if sending_entries else None, request.FILES if sending_entries else None,
                               listing=listing) if listing.is_one_loft else None
    if sending_entries and entries_form.is_valid():
        entry_list = entries.save_list(listing, request.user, entries_form.cleaned_data["season"],
                                       entries_form.parsed, entries_form.cleaned_data["file"].name)
        text = _("Recibimos la lista con %(rows)s palomas.") % {"rows": entry_list.rows}
        if entry_list.owners_notified:
            text += " " + ngettext(
                "Avisamos a %(n)s palomero con cuenta que tiene palomas inscritas sin padres.",
                "Avisamos a %(n)s palomeros con cuenta que tienen palomas inscritas sin padres.",
                entry_list.owners_notified) % {"n": entry_list.owners_notified}
        messages.success(request, text)
        return redirect(here + "#inscritos")
    uploading = posted and "results" in request.POST
    results_form = ResultsForm(request.POST if uploading else None, request.FILES if uploading else None,
                               listing=listing)
    if uploading and results_form.is_valid():
        data = results_form.cleaned_data
        results.save_upload(listing, request.user, race_name=data["race_name"].strip(), race_date=data["race_date"],
                            tier=data["tier"], distance_km=data["distance"], birds_sent=data["birds_sent"],
                            data=results_form.data_bytes, filename=data["file"].name, rows=results_form.rows,
                            release_point=data["release_point"].strip(), temperature_c=data["temperature"],
                            conditions=data["conditions"].strip())
        messages.success(request, _("Recibimos el archivo con %(rows)s palomas. Lo revisamos y te avisamos cuando "
                                    "esté importado.") % {"rows": results_form.rows})
        return redirect(here + "#resultados")
    editing = posted and not uploading and not sending_entries
    form = ListingForm(request.POST if editing else None, instance=listing)
    events = EventFormSet(request.POST if editing else None, instance=listing, form_kwargs={"miles": miles})
    if editing and form.is_valid() and events.is_valid():
        changed = set(form.changed_data)
        form.save()
        if events.has_changed():
            events.save()
            changed.add("calendario")
        services.organizer_saved(listing, request.user, changed)
        messages.success(request, _("Ficha guardada. Los palomeros ya ven los cambios."))
        return redirect(here)
    message_es, message_en = services.participants_texts(listing)
    latest = listing.entry_lists.first() if listing.is_one_loft else None
    return render(request, "web/listing_edit.html", {
        "listing": listing, "form": form, "events": events, "is_one_loft": listing.is_one_loft,
        "deadline": services.pedigree_deadline(listing), "message_es": message_es, "message_en": message_en,
        "referral_credits": conf.CREDITS_REFERRAL, "referrals_per_month": conf.REFERRALS_PER_MONTH,
        "entries_form": entries_form, "sending_entries": sending_entries, "entry_list": latest,
        "entry_report": entries.report(latest) if latest else None,
        "token": services.token_for(listing), "results_form": results_form,
        "uploads": list(listing.results_uploads.all()[:300]), "uploading": uploading,
        "min_miles": round(conf.RACE_MIN_DISTANCE_KM / 1.609344),
        "public_url": reverse("web:listing", args=[listing.kind, listing.slug]) if listing.is_public else "",
    })
