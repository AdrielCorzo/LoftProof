"""Organización del panel de administración.

PARA AÑADIR ALGO NUEVO AL PANEL:
1. Registra el modelo en el admin.py de su app, como siempre.
2. Añade aquí una línea ("app.Modelo", "para qué sirve") en la categoría que toque,
   o crea una categoría nueva copiando un bloque.
Si se te olvida, el modelo aparece igualmente en la categoría «Otros»: nada se pierde.

`soon` son funciones previstas: salen en la portada como «Próximamente», sin enlace.
Esto solo ordena la pantalla. Los permisos los sigue decidiendo Django por usuario y grupo.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Category:
    key: str
    title: str
    icon: str
    description: str
    models: tuple = ()
    soon: tuple = field(default=())


CATEGORIES = (
    Category(
        key="revision", title="Revisión", icon="📥",
        description="Lo que espera una decisión tuya.",
        models=(
            ("pedigrees.Dispute", "Las resuelven los palomeros; a ti te llegan tras 3 meses o si no hay acuerdo."),
            ("pedigrees.PedigreeUpload", "Cada pedigrí subido: foto, lectura de la IA y tokens gastados."),
            ("loft.OwnershipClaim", "Criadores que piden figurar como dueños de palomas importadas de resultados."),
            ("directory.ResultsUpload", "Resultados que suben los one loft y clubes (Excel o CSV). Descarga el "
                                        "archivo, compruébalo e impórtalo o recházalo con un motivo."),
            ("loft.CoherenceReview", "Pichones declarados después de correr, demasiados por pareja, anillas de otro "
                                     "año, pichones en dos parejas y padres que no coinciden."),
        ),
    ),
    Category(
        key="palomas", title="Palomas y pedigríes", icon="🕊️",
        description="El árbol: palomas, padres y lo que declara cada criador.",
        models=(
            ("pigeons.Pigeon", "Anilla, dueño, padres, estado del vínculo y puntuación."),
            ("pigeons.BreedingDeclaration", "«Esta temporada, esta pareja tuvo estos pichones.»"),
            ("pigeons.PairScore", "Ranking de parejas por región: ajuste manual o sacar una pareja del ranking."),
            ("pigeons.Region", "Regiones del ranking: fechas de cría, de pichones (cierre de declaraciones) y de "
                               "adultas. Activa una región para que se pueda elegir."),
            ("pigeons.ScoringConfig", "Cómo se calcula la puntuación y el ranking: pesos, carreras, tiempo, ajustes."),
        ),
    ),
    Category(
        key="palomar", title="Palomar por años", icon="📅",
        description="Lo que cada criador organiza por años: parejas, pichones, palomas y notas privadas.",
        models=(
            ("loft.Season", "Años de cada palomar, con sus parejas."),
            ("loft.Pair", "Parejas numeradas con su región. Las de palomas propias cuentan como declaración de pichones."),
            ("loft.RingSeries", "Series de anillas que compró cada criador por año (palomar completo)."),
            ("loft.SeasonBird", "Cada paloma en cada año: del palomar, pichón u otra."),
            ("loft.LoftBird", "Todas las palomas que tuvo cada criador y su situación."),
            ("loft.PigeonNote", "Notas privadas de los criadores (vendida, regalada, perdida…). Solo para soporte."),
            ("loft.RecordUpload", "Fotos de registros: qué se leyó, fotos rechazadas y tokens gastados."),
        ),
    ),
    Category(
        key="carreras", title="Carreras y resultados", icon="🏁",
        description="Derbies y carreras, con el permiso de cada fuente.",
        models=(
            ("races.Race", "Fecha, tipo, tamaño del lote y permiso de la fuente."),
            ("races.Result", "Puesto de cada paloma en cada carrera."),
            ("races.ImportJob", "Páginas de resultados para importar: se procesan solas cada 5 minutos."),
            ("races.ResultSource", "Webs de resultados, su permiso y su robots.txt."),
        ),
        soon=("Descubrir solas las carreras nuevas de cada web",),
    ),
    Category(
        key="directorio", title="Directorio", icon="📍",
        description="One loft y clubes por país, estado y ciudad: cada ficha se audita antes de publicarla.",
        models=(
            ("directory.Listing", "Fichas de one loft y clubes: costos, fechas, calendario, auditorías y organizador. "
                                  "Se publican con la acción «Publicar» de la lista."),
            ("directory.Audit", "Cada revisión de una ficha: qué se confirmó, con qué fuentes y cuándo."),
            ("directory.ListingRace", "Qué carreras corrieron en cada ficha. Se unen solas las del mismo organizador; "
                                      "las demás, aquí a mano."),
            ("directory.EntryList", "Listas de inscritos que suben los one loft, con cuántas palomas tienen padres en "
                                    "LoftProof."),
        ),
    ),
    Category(
        key="cuentas", title="Cuentas", icon="👤",
        description="Criadores, estado de la cuenta y permisos del equipo.",
        models=(
            ("accounts.User", "Busca por email, teléfono o palomar. En cada cuenta: su saldo, «Créditos» para "
                              "ponerle o quitarle, y «Actividad» con todo lo que hizo."),
            ("auth.Group", "Grupos de permisos para el equipo (moderadores, etc.)."),
        ),
    ),
    Category(
        key="creditos", title="Créditos y pagos", icon="💳",
        description="Saldo de cada cuenta, compras con tarjeta y lo que se pagó con créditos.",
        models=(
            ("credits.ManualAdjustment", "A quién le pusiste o quitaste créditos a mano: cuántos, cuándo, por qué "
                                         "y quién lo hizo."),
            ("credits.CreditTransaction", "Cada movimiento: compras, ajustes tuyos, consultas y pedigríes."),
            ("credits.Purchase", "Pagos con tarjeta (Stripe). El mismo pago nunca suma dos veces."),
            ("credits.PigeonAccess", "Palomas desbloqueadas con 1 crédito y hasta cuándo."),
            ("credits.PedigreeDownload", "Pedigríes descargados con su código de verificación."),
        ),
    ),
    Category(
        key="marketing", title="Marketing y avisos", icon="📣",
        description="Campañas por email y avisos en la web a los dueños de palomas.",
        models=(
            ("notify.Campaign", "Escribir una campaña (ES/EN), probarla y enviarla."),
            ("directory.OutreachEmail", "Correos a los organizadores de las fichas del directorio: aviso de ficha "
                                        "publicada, invitaciones y recordatorio anual. Desactivados hasta que los "
                                        "actives."),
            ("notify.AutoEmail", "Correos automáticos a palomeros, como el recordatorio del cierre de declaraciones. "
                                 "Apagados hasta que los enciendas."),
            ("notify.EmailJob", "Cola de correos: enviados, pendientes y errores."),
            ("notify.Notification", "Avisos que ve cada cuenta en su campana."),
        ),
    ),
    Category(
        key="politicas", title="Políticas", icon="📄",
        description="Términos, privacidad y fuentes de datos, por versiones.",
        models=(
            ("legal.PolicyVersion", "Crear una versión nueva y publicarla."),
            ("legal.PolicyAcceptance", "Quién aceptó qué versión, cuándo y desde qué IP."),
        ),
    ),
    Category(
        key="registro", title="Registro y seguridad", icon="🔗",
        description="El historial sellado de todo lo que pasa.",
        models=(
            ("ledger.LedgerEntry", "Registro encadenado: solo lectura, con verificación de la cadena."),
            ("accounts.SecurityEvent", "Lo que detectan las protecciones: fotos no válidas, bloqueos, revisiones y "
                                       "contraseñas incorrectas al ajustar créditos."),
            ("accounts.SearchLog", "Qué buscó cada cuenta en el buscador de palomas. Se borran solas al año."),
        ),
    ),
)

OTHER = Category(key="otros", title="Otros", icon="🗂️",
                 description="Modelos registrados que aún no tienen categoría (ver core/admin_categories.py).")
