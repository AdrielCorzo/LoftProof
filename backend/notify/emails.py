"""Textos de los avisos y correos automáticos. Aquí en español; el inglés, en locale/en/LC_MESSAGES/django.po.

Cada función devuelve (asunto, texto). El asunto es también el título del aviso en la web. En el texto, una
línea en blanco separa párrafos. Las anillas se escriben tal como aparecen (Pigeon.ring_display).

Qué se envía en cada situación y desde dónde: docs/CORREOS.md.
"""
from django.conf import settings
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy, ngettext

# Texto del botón de cada correo. Perezosos: se traducen al idioma de la cuenta al escribir el correo.
BUTTON_ACTIVATE = gettext_lazy("Activar mi palomar")
BUTTON_LOFT = gettext_lazy("Ir a mi palomar")
BUTTON_NEW_PASSWORD = gettext_lazy("Elegir una contraseña nueva")
BUTTON_CREDITS = gettext_lazy("Ver mis créditos")
BUTTON_PIGEON = gettext_lazy("Ver la paloma")
BUTTON_CASE = gettext_lazy("Abrir el caso")
BUTTON_PASSWORD = gettext_lazy("Elegir mi contraseña")
BUTTON_LISTING = gettext_lazy("Abrir mi ficha")
BUTTON_DECLARE = gettext_lazy("Declarar mis parejas y pichones")
BUTTON_REVIEW_LOFT = gettext_lazy("Revisar mi palomar")


def credits_text(n) -> str:
    return ngettext("%(n)s crédito", "%(n)s créditos", n) % {"n": n}


def _contact() -> str:
    return settings.CONTACT_EMAIL


# ---------------------------------------------------------------- cuenta
def activation():
    return (_("Confirma tu email para activar tu palomar"),
            _("Solo falta confirmar que este email es tuyo para que puedas subir los pedigríes de tus palomas.\n\n"
              "El enlace caduca en %(days)s días. Si no creaste una cuenta en LoftProof, ignora este correo.")
            % {"days": settings.ACTIVATION_LINK_DAYS})


def welcome(gift=0):
    body = _("Tu cuenta está lista. Guardar tus palomas es gratis: organiza por años tus parejas reproductoras y "
             "sus pichones, y sube el pedigrí de cada paloma con una foto.")
    if gift:
        body += "\n\n" + _(
            "Te regalamos %(gift)s para que pruebes. Ver toda la información de una paloma de otro palomar cuesta "
            "%(lookup)s y descargar su pedigrí en PDF, %(pedigree)s.") % {
                "gift": credits_text(gift), "lookup": credits_text(settings.CREDITS_LOOKUP),
                "pedigree": credits_text(settings.CREDITS_PEDIGREE)}
    return _("Tu palomar ya está en LoftProof"), body


def password_reset():
    hours = settings.PASSWORD_RESET_TIMEOUT // 3600
    return (_("Restablece tu contraseña de LoftProof"),
            _("Recibimos una solicitud para cambiar la contraseña de tu cuenta. El enlace caduca en %(hours)s horas.\n\n"
              "Si no fuiste tú, ignora este correo: tu contraseña no cambia.") % {"hours": hours})


def organizer_access(listing_name):
    """El organizador de una ficha del directorio pide entrar: enlace para elegir su contraseña."""
    hours = settings.PASSWORD_RESET_TIMEOUT // 3600
    return (_("Elige tu contraseña para gestionar la ficha de %(name)s") % {"name": listing_name},
            _("Con este enlace eliges la contraseña de tu usuario de LoftProof. Después podrás corregir y actualizar "
              "la ficha de %(name)s en el directorio. El enlace caduca en %(hours)s horas.\n\n"
              "Si no lo pediste tú, ignora este correo: no cambia nada.") % {"name": listing_name, "hours": hours})


def results_received(race, rows):
    return (_("Recibimos los resultados de %(race)s") % {"race": race},
            _("Leímos %(rows)s palomas con anilla en el archivo. Lo revisamos y, cuando esté importado, te "
              "avisamos. Hasta entonces esos resultados no cuentan en LoftProof.") % {"rows": rows})


def results_imported(race, results):
    return (_("Los resultados de %(race)s ya están en LoftProof") % {"race": race},
            _("Importamos %(results)s resultados. Cada paloma tiene ya su puesto y cuenta para la puntuación de su "
              "familia. Tu ficha muestra la marca «Partner».") % {"results": results})


def results_rejected(race, reason):
    return (_("No pudimos importar los resultados de %(race)s") % {"race": race},
            _("Motivo: %(reason)s\n\nPuedes corregir el archivo y subirlo de nuevo desde tu ficha. Si necesitas "
              "ayuda, escríbenos a %(contact)s.") % {"reason": reason, "contact": _contact()})


def password_changed():
    return (_("Tu contraseña de LoftProof se cambió"),
            _("La contraseña de tu cuenta se acaba de cambiar.\n\n"
              "Si no fuiste tú, pide una contraseña nueva ahora y escríbenos a %(contact)s.") % {"contact": _contact()})


def account_in_review(reason="admin", conflicts=0):
    """reason: «images» (fotos que no son pedigríes), «conflicts» (pedigríes que chocan con el registro) o «admin»."""
    if reason == "images":
        why = _("Subiste varias veces fotos que no son pedigríes de palomas.")
    elif reason == "conflicts":
        why = _("Subiste %(n)s pedigríes que no coinciden con vínculos ya verificados en el registro.") % {"n": conflicts}
    else:
        why = _("Un administrador puso tu cuenta en revisión.")
    return (_("Tu cuenta está en revisión"),
            why + "\n\n" + _("Mientras la revisamos no puedes subir pedigríes ni fotos de tus registros. Tus palomas y "
                             "tus datos siguen guardados. Si crees que es un error, escríbenos a %(contact)s.")
            % {"contact": _contact()})


def account_suspended():
    return (_("Tu cuenta de LoftProof está suspendida"),
            _("Un administrador suspendió tu cuenta. Si crees que es un error, escríbenos a %(contact)s.")
            % {"contact": _contact()})


def account_reactivated():
    return (_("Tu cuenta vuelve a estar activa"),
            _("Revisamos tu cuenta y ya puedes volver a subir pedigríes y fotos de tus registros."))


def uploads_paused():
    return (_("Subidas en pausa durante 1 hora"),
            _("Varias fotos seguidas no eran pedigríes de palomas. Podrás volver a subir dentro de una hora."))


# ---------------------------------------------------------------- cierre de declaraciones (loft/reminders.py)
def _deadline_why(region, when):
    return _("El %(when)s empieza la temporada de pichones en %(region)s. Las parejas reproductoras y los pichones "
             "que declares antes de ese día cuentan para el ranking de parejas de %(region)s; lo que declares "
             "después, no.") % {"when": when, "region": region}


def deadline_weekly(region, when, days):
    """Cada semana hasta el cierre, a quien todavía no subió nada a su palomar."""
    subject = ngettext("Queda %(days)s día para declarar tus parejas en %(region)s",
                       "Quedan %(days)s días para declarar tus parejas en %(region)s", days) % {
                           "days": days, "region": region}
    return subject, "\n\n".join([
        _deadline_why(region, when),
        _("Guardar tus palomas es gratis. Si tienes los apuntes en una libreta, hazles una foto y la IA los pasa a "
          "limpio; lo que no se lea bien queda en blanco para que lo confirmes tú."),
        _("Si vas a enviar pichones a un one loft, así llegan con su pedigrí real y, si ganan o se venden, con los "
          "resultados de su familia.")])


def deadline_last(region, when):
    """El último, el día antes del cierre, a quien todavía no subió nada."""
    return (_("Hoy es el último día para declarar tus parejas en %(region)s") % {"region": region},
            _deadline_why(region, when) + "\n\n" + _(
                "Hoy es el último día. Con una foto de tus apuntes basta: lo que no se lea bien lo completas después."))


def deadline_one_week(region, when):
    """El único que recibe quien ya subió algo: una semana antes del cierre."""
    return (_("Queda una semana para declarar tus pichones en %(region)s") % {"region": region},
            _deadline_why(region, when) + "\n\n" + _(
                "Revisa que estén todas tus parejas de este año y los pichones de cada una, con sus anillas. Si te "
                "falta alguna, súbela antes del cierre."))


def entry_without_parents(derby, rings, more=0, deadline=None):
    """Un one loft subió su lista de inscritos y aparecen palomas tuyas sin padre o madre en el registro."""
    from django.utils import formats

    listed = rings + (" " + _("y %(n)s más") % {"n": more} if more else "")
    body = _("%(derby)s subió a LoftProof su lista de inscritos y en ella están estas palomas tuyas sin padre o "
             "madre en el registro: %(rings)s.") % {"derby": derby, "rings": listed}
    when = ""
    if deadline:
        when = " " + _("Hazlo antes del %(date)s.") % {"date": formats.date_format(deadline, "DATE_FORMAT")}
    body += "\n\n" + _("Si declaras sus padres, cada una corre con su pedigrí real y, si gana o se subasta, ya están "
                        "los resultados de su familia. Basta con una foto del pedigrí o de tus apuntes.") + when
    return _("%(derby)s: declara los padres de tus palomas inscritas") % {"derby": derby}, body


# ---------------------------------------------------------------- créditos
def credits_added(amount, balance):
    return (_("Se añadieron %(credits)s a tu cuenta de LoftProof") % {"credits": credits_text(amount)},
            _("Tu saldo ahora es de %(balance)s. Con ellos puedes ver toda la información de palomas de otros "
              "palomares y descargar pedigríes en PDF.") % {"balance": credits_text(balance)})


def credits_removed(amount, balance):
    return (_("Ajuste en tus créditos de LoftProof"),
            _("Un administrador retiró %(credits)s de tu cuenta. Tu saldo ahora es de %(balance)s.\n\n"
              "Si tienes dudas, escríbenos a %(contact)s.")
            % {"credits": credits_text(amount), "balance": credits_text(balance), "contact": _contact()})


def purchase_paid(amount, dollars, balance):
    return (_("Pago recibido: %(credits)s en tu cuenta") % {"credits": credits_text(amount)},
            _("Recibimos tu pago de %(dollars)s con tarjeta y los créditos ya están en tu cuenta. "
              "Tu saldo ahora es de %(balance)s.") % {"dollars": dollars, "balance": credits_text(balance)})


def referral(amount, loft):
    return (_("Ganaste %(credits)s por invitar a %(loft)s") % {"credits": credits_text(amount), "loft": loft},
            _("%(loft)s creó su cuenta con tu código de invitación y los créditos ya están en tu saldo.")
            % {"loft": loft})


# ---------------------------------------------------------------- dueño de una paloma
def claim_approved(ring):
    return (_("Ya figuras como dueño de %(ring)s") % {"ring": ring},
            _("Revisamos tu pedido y la paloma ya aparece a nombre de tu palomar."))


def claim_rejected(ring):
    return (_("No pudimos confirmar que %(ring)s sea tuya") % {"ring": ring},
            _("Revisamos tu pedido de figurar como dueño y no pudimos comprobarlo. Si tienes pruebas, escríbenos "
              "a %(contact)s.") % {"contact": _contact()})


# ---------------------------------------------------------------- casos (disputas de un pedigrí)
def case_opened(ring, declared, is_sire, doubtful_ring=False):
    days = settings.DISPUTE_STAFF_AFTER_DAYS
    values = {"ring": ring, "declared": declared, "days": days}
    if doubtful_ring:
        subject = _("%(ring)s: revisa una anilla dudosa en su pedigrí") % values
        what = (_("Otro palomar subió un pedigrí con %(declared)s como padre de %(ring)s. La anilla se parece a una que "
                  "ya está en el registro y puede ser un error al copiarla.") if is_sire else
                _("Otro palomar subió un pedigrí con %(declared)s como madre de %(ring)s. La anilla se parece a una que "
                  "ya está en el registro y puede ser un error al copiarla.")) % values
        todo = _("Entra en el caso y confirma cuál es la anilla correcta.")
    else:
        subject = (_("%(ring)s: otro palomar declaró un padre distinto") if is_sire else
                   _("%(ring)s: otro palomar declaró una madre distinta")) % values
        what = (_("Otro palomar subió un pedigrí con %(declared)s como padre de %(ring)s, y no coincide con el registro.")
                if is_sire else
                _("Otro palomar subió un pedigrí con %(declared)s como madre de %(ring)s, y no coincide con el registro.")
                ) % values
        todo = _("Entra en el caso para confirmarlo o explicar tu versión.")
    rule = _("El caso lo resuelven los dos palomeros. Si pasan %(days)s días sin acuerdo, decide LoftProof.") % values
    return subject, f"{what}\n\n{todo} {rule}"


def case_message(ring):
    return (_("Nuevo mensaje en el caso de %(ring)s") % {"ring": ring},
            _("Hay un mensaje nuevo en el caso de %(ring)s. Entra para leerlo y responder.") % {"ring": ring})


def case_dna(ring, who):
    return (_("Pidieron una prueba de ADN en el caso de %(ring)s") % {"ring": ring},
            _("%(who)s solicitó una prueba de ADN para resolver el caso. El coste lo asume quien la solicita, salvo "
              "que acuerden otra cosa.") % {"who": who})


def case_no_agreement(ring, who):
    return (_("Sin acuerdo en el caso de %(ring)s") % {"ring": ring},
            _("%(who)s indicó que no hay acuerdo. Si tú indicas lo mismo, el caso pasa al equipo de LoftProof, "
              "que decidirá.") % {"who": who})


def case_escalated(ring):
    return (_("Caso de %(ring)s: decide LoftProof") % {"ring": ring},
            _("Las dos partes indicaron que no hay acuerdo. El equipo de LoftProof revisará el caso y decidirá. "
              "Te avisaremos del resultado."))


def case_closed(ring, declared, outcome, is_sire):
    """outcome: valor de Dispute.Outcome."""
    values = {"ring": ring, "declared": declared}
    bodies = {
        "withdrawn": _("Quien declaró %(declared)s retiró su declaración. El registro queda como estaba."),
        "corrected": _("Se confirmó que %(declared)s era un error de anilla. El registro ya tenía la correcta."),
        "applied": (_("Se aceptó el vínculo declarado: %(declared)s queda registrado como padre de %(ring)s.") if is_sire
                    else _("Se aceptó el vínculo declarado: %(declared)s queda registrada como madre de %(ring)s.")),
        "rejected": _("LoftProof rechazó el vínculo declarado. El registro queda como estaba."),
        "closed": _("LoftProof cerró el caso sin cambios en el registro."),
    }
    return _("Caso cerrado: %(ring)s") % values, bodies[outcome] % values
