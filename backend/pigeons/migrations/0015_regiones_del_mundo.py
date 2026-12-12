"""Abre el ranking a los países con colombofilia organizada: una región por país, con su temporada.

Cada fila lleva las fechas de cría, de pichones y de adultas. El cierre de declaraciones es el primer día
de la temporada de pichones. «confirmada» dice si ese primer día sale de una fuente (calendario de la
federación, prensa del país) o si es una estimación por el calendario habitual de la zona, que hay que
confirmar desde el panel («Regiones y temporadas»). La fuente o el motivo quedan en las notas internas.
"""
from django.core.cache import cache
from django.db import migrations

OESTE = (12, 1, -1, 5, 31)  # cría de invierno: del 1 dic del año anterior al 31 may
CENTRO = (1, 15, 0, 6, 30)
SUR = (8, 1, 0, 12, 31)  # hemisferio sur: se cría en primavera y vuelan al año siguiente
PATRON = "Estimado por el calendario habitual de la zona, sin fuente del país: confirmar con su federación."

# código, español, inglés, continente, confirmada,
# cría (mes, día, año, mes final, día final), pichones (mes, día, año, mes final, día final),
# adultas (mes, día, mes final, día final), notas
REGIONS = [
    # ---- América del Norte y el Caribe
    ("ca", "Canadá", "Canada", "na", True, (1, 15, 0, 5, 31), (8, 1, 0, 9, 30), (5, 1, 7, 15),
     "CBC (CRPU, Ontario): las adultas vuelan del primer fin de semana de mayo a mediados de julio, dos semanas "
     "de pausa y después los pichones; la temporada va de mayo a septiembre."),
    ("mx", "México", "Mexico", "na", False, (1, 1, 0, 6, 30), (10, 1, 0, 12, 31), (1, 15, 5, 15),
     "Chilango (Asociación Colombófila Azteca): se compite en primavera y en otoño. Se toma el otoño como "
     "temporada de pichones; el día exacto es una estimación."),
    ("cu", "Cuba", "Cuba", "na", False, (1, 1, 0, 6, 30), (11, 1, 0, 2, 28), (3, 1, 6, 15),
     "Estimado (pichones de noviembre a febrero y adultas después), sin fuente: confirmar con la FCC."),
    ("pr", "Puerto Rico", "Puerto Rico", "na", False, (1, 1, 0, 6, 30), (10, 1, 0, 12, 20), (1, 15, 6, 15), PATRON),
    ("do", "República Dominicana", "Dominican Republic", "na", False, (1, 1, 0, 6, 30), (10, 1, 0, 12, 20),
     (1, 15, 6, 15), PATRON),
    # ---- América del Sur
    ("ar", "Argentina", "Argentina", "sa", False, SUR, (4, 1, 1, 9, 30), (6, 1, 11, 30),
     "Prensa local (Asociación Colombófila San Francisco): campeonato de pichones de unas 22 fechas, dobles de "
     "adultas en junio y julio y Gran Concurso Nacional a primeros de noviembre. El inicio de los pichones es "
     "una estimación."),
    ("br", "Brasil", "Brazil", "sa", False, SUR, (5, 1, 1, 11, 15), (5, 1, 11, 15), PATRON),
    ("cl", "Chile", "Chile", "sa", False, SUR, (4, 1, 1, 9, 30), (6, 1, 11, 30), PATRON),
    ("uy", "Uruguay", "Uruguay", "sa", False, SUR, (4, 1, 1, 9, 30), (6, 1, 11, 30), PATRON),
    # ---- Europa
    ("be", "Bélgica", "Belgium", "eu", True, OESTE, (5, 15, 0, 9, 15), (4, 1, 8, 5),
     "KBDB 2026 (PE West-Vlaanderen): temporada del 29 de marzo al 13 de septiembre y nacionales de pichones "
     "del 1 de agosto al 12 de septiembre. Un reportaje de Herbots sitúa los primeros vuelos de pichones en la "
     "tercera semana de mayo."),
    ("nl", "Países Bajos", "Netherlands", "eu", True, OESTE, (6, 15, 0, 9, 15), (4, 5, 8, 5),
     "NPO, Nationaal Vliegprogramma 2026: jonge duiven desde la semana 25 (20 de junio) hasta el 5-12 de "
     "septiembre; vitesse de adultas desde el 11 de abril."),
    ("gb", "Reino Unido", "United Kingdom", "eu", True, (1, 1, 0, 5, 31), (7, 1, 0, 9, 20), (4, 10, 7, 20),
     "RPRA (guía para principiantes): pichones de julio a septiembre. West Cumbria 2026: adultas desde el 11 de "
     "abril y pichones desde el 4 de julio."),
    ("de", "Alemania", "Germany", "eu", False, CENTRO, (7, 25, 0, 9, 20), (4, 25, 7, 31),
     "Die Brieftaube (Verband): las adultas empiezan a finales de abril o primeros de mayo. El inicio de los "
     "pichones (finales de julio) es una estimación."),
    ("fr", "Francia", "France", "eu", False, OESTE, (6, 20, 0, 9, 10), (4, 1, 7, 31), PATRON),
    ("lu", "Luxemburgo", "Luxembourg", "eu", False, OESTE, (6, 1, 0, 9, 15), (4, 10, 8, 5), PATRON),
    ("ie", "Irlanda", "Ireland", "eu", False, (1, 1, 0, 5, 31), (7, 10, 0, 9, 20), (4, 10, 7, 31), PATRON),
    ("pt", "Portugal", "Portugal", "eu", False, (1, 1, 0, 5, 31), (7, 1, 0, 6, 30), (1, 15, 6, 30),
     "Postal (Algarve): la campaña va de enero a junio, y los borrachos del año la vuelan al año siguiente. "
     "Antes vuelan los columbódromos (Mira, final en septiembre): el cierre se pone el 1 de julio, que es una "
     "estimación."),
    ("es", "España", "Spain", "eu", False, (1, 1, 0, 6, 30), (10, 1, 0, 6, 30), (1, 10, 6, 30),
     "RFCE: los pichones vuelan el nacional de palomas jóvenes a final de año y después la campaña ordinaria, "
     "de enero a junio. El 1 de octubre es una estimación."),
    ("it", "Italia", "Italy", "eu", False, CENTRO, (9, 1, 0, 10, 31), (4, 1, 7, 15), PATRON),
    ("mt", "Malta", "Malta", "eu", False, (2, 1, 0, 6, 30), (11, 15, 0, 5, 31), (12, 1, 5, 31), PATRON),
    ("pl", "Polonia", "Poland", "eu", False, CENTRO, (8, 1, 0, 9, 30), (4, 25, 7, 31),
     "PZHGP (lista del Oddział Rybnik): vuelos de pichones en septiembre de 2024. El 1 de agosto como inicio "
     "es una estimación."),
    ("cz", "Chequia", "Czechia", "eu", False, CENTRO, (8, 1, 0, 9, 30), (4, 25, 7, 31), PATRON),
    ("sk", "Eslovaquia", "Slovakia", "eu", False, CENTRO, (8, 1, 0, 9, 30), (4, 25, 7, 31), PATRON),
    ("hu", "Hungría", "Hungary", "eu", False, CENTRO, (8, 1, 0, 9, 30), (4, 25, 7, 31), PATRON),
    ("at", "Austria", "Austria", "eu", False, CENTRO, (8, 1, 0, 9, 30), (4, 25, 7, 31), PATRON),
    ("ch", "Suiza", "Switzerland", "eu", False, CENTRO, (8, 1, 0, 9, 30), (4, 25, 7, 31), PATRON),
    ("si", "Eslovenia", "Slovenia", "eu", False, CENTRO, (8, 1, 0, 9, 30), (4, 25, 7, 31), PATRON),
    ("hr", "Croacia", "Croatia", "eu", False, CENTRO, (8, 1, 0, 9, 30), (4, 15, 7, 20), PATRON),
    ("rs", "Serbia", "Serbia", "eu", False, CENTRO, (8, 1, 0, 9, 30), (4, 15, 7, 20), PATRON),
    ("ba", "Bosnia y Herzegovina", "Bosnia and Herzegovina", "eu", False, CENTRO, (8, 1, 0, 9, 30), (4, 15, 7, 20),
     PATRON),
    ("mk", "Macedonia del Norte", "North Macedonia", "eu", False, CENTRO, (8, 1, 0, 9, 30), (4, 15, 7, 20), PATRON),
    ("ro", "Rumanía", "Romania", "eu", False, CENTRO, (8, 1, 0, 9, 30), (4, 15, 7, 20), PATRON),
    ("bg", "Bulgaria", "Bulgaria", "eu", False, CENTRO, (8, 1, 0, 9, 30), (4, 15, 7, 20), PATRON),
    ("md", "Moldavia", "Moldova", "eu", False, CENTRO, (8, 1, 0, 9, 30), (4, 25, 7, 31), PATRON),
    ("ua", "Ucrania", "Ukraine", "eu", False, CENTRO, (8, 1, 0, 9, 30), (5, 1, 7, 31), PATRON),
    ("ru", "Rusia", "Russia", "eu", False, (2, 1, 0, 6, 30), (8, 1, 0, 9, 30), (5, 1, 8, 15), PATRON),
    ("lt", "Lituania", "Lithuania", "eu", False, (2, 1, 0, 6, 30), (8, 1, 0, 9, 20), (5, 1, 7, 31), PATRON),
    ("lv", "Letonia", "Latvia", "eu", False, (2, 1, 0, 6, 30), (8, 1, 0, 9, 20), (5, 1, 7, 31), PATRON),
    ("dk", "Dinamarca", "Denmark", "eu", False, (2, 1, 0, 6, 30), (7, 20, 0, 9, 10), (5, 10, 8, 10), PATRON),
    ("se", "Suecia", "Sweden", "eu", False, (2, 1, 0, 6, 30), (7, 20, 0, 9, 10), (5, 10, 8, 10), PATRON),
    ("no", "Noruega", "Norway", "eu", False, (2, 1, 0, 6, 30), (7, 20, 0, 9, 10), (5, 10, 8, 10), PATRON),
    ("gr", "Grecia", "Greece", "eu", False, (1, 1, 0, 5, 31), (9, 15, 0, 11, 30), (3, 1, 6, 30), PATRON),
    ("cy", "Chipre", "Cyprus", "eu", False, (1, 1, 0, 5, 31), (9, 15, 0, 11, 30), (3, 1, 6, 30), PATRON),
    ("tr", "Turquía", "Türkiye", "eu", False, (1, 1, 0, 5, 31), (9, 15, 0, 11, 30), (4, 1, 6, 30), PATRON),
    # ---- Asia y Oriente Medio
    ("cn", "China", "China", "as", True, (2, 1, 0, 6, 30), (10, 1, 0, 12, 31), (3, 15, 5, 31),
     "Reportaje de CNN de 2019 con las asociaciones de Pekín: la temporada de carreras es en octubre y "
     "noviembre; The World of Chinese recoge otra de primavera con adultas. En el sur empieza más tarde."),
    ("tw", "Taiwán", "Taiwan", "as", False, (1, 1, 0, 12, 31), (6, 1, 0, 5, 31), (6, 1, 5, 31),
     "Estimado, sin fuente: en Taiwán hay varias temporadas al año con pichones muy jóvenes. Confirmar."),
    ("jp", "Japón", "Japan", "as", False, (1, 15, 0, 5, 31), (10, 1, 0, 11, 30), (3, 1, 5, 31), PATRON),
    ("kr", "Corea del Sur", "South Korea", "as", False, (1, 15, 0, 5, 31), (10, 1, 0, 11, 30), (3, 1, 5, 31), PATRON),
    ("ph", "Filipinas", "Philippines", "as", False, (3, 1, 0, 8, 31), (10, 1, 0, 12, 15), (1, 15, 4, 15),
     "Philstar y Animal Scene: carreras con categoría de pichones en octubre y noviembre; las del norte, de "
     "febrero a marzo. El 1 de octubre es una estimación."),
    ("th", "Tailandia", "Thailand", "as", False, (1, 1, 0, 6, 30), (11, 1, 0, 3, 31), (11, 1, 3, 31), PATRON),
    ("in", "India", "India", "as", False, (4, 1, 0, 9, 30), (12, 15, 0, 3, 31), (12, 15, 3, 31), PATRON),
    ("bd", "Bangladés", "Bangladesh", "as", False, (4, 1, 0, 9, 30), (12, 15, 0, 3, 31), (12, 15, 3, 31), PATRON),
    ("qa", "Catar", "Qatar", "as", True, (2, 1, 0, 5, 31), (12, 1, 0, 3, 31), (12, 1, 3, 31),
     "Qatar Tribune (QAHP): los torneos empiezan en diciembre y terminan a finales de marzo."),
    ("kw", "Kuwait", "Kuwait", "as", False, (2, 1, 0, 5, 31), (11, 15, 0, 3, 31), (11, 15, 3, 31), PATRON),
    ("sa", "Arabia Saudí", "Saudi Arabia", "as", False, (2, 1, 0, 5, 31), (11, 15, 0, 3, 31), (11, 15, 3, 31),
     PATRON),
    ("ae", "Emiratos Árabes Unidos", "United Arab Emirates", "as", False, (2, 1, 0, 5, 31), (11, 15, 0, 3, 31),
     (11, 15, 3, 31), "Gulf News: la temporada de carreras es a final de año. El día exacto es una estimación."),
    ("bh", "Baréin", "Bahrain", "as", False, (2, 1, 0, 5, 31), (11, 15, 0, 3, 31), (11, 15, 3, 31), PATRON),
    ("om", "Omán", "Oman", "as", False, (2, 1, 0, 5, 31), (11, 15, 0, 3, 31), (11, 15, 3, 31), PATRON),
    ("iq", "Irak", "Iraq", "as", False, (2, 1, 0, 5, 31), (11, 15, 0, 3, 31), (11, 15, 3, 31), PATRON),
    # ---- África
    ("za", "Sudáfrica", "South Africa", "af", True, SUR, (6, 1, 1, 10, 15), (6, 1, 10, 15),
     "Farmer's Weekly: la temporada va de la primera semana de junio a primeros o mediados de octubre, sobre "
     "todo con palomas de un año (anilla del año anterior). Los derbies one loft del país pueden empezar antes."),
    ("zw", "Zimbabue", "Zimbabwe", "af", False, (2, 1, 0, 6, 30), (3, 1, 1, 7, 31), (6, 1, 10, 15),
     "Victoria Falls WCPR: las palomas llegan desde julio del año anterior y la final es en junio o julio. El 1 "
     "de marzo como inicio de las carreras es una estimación."),
    ("ma", "Marruecos", "Morocco", "af", False, (1, 1, 0, 6, 30), (1, 10, 1, 6, 15), (1, 10, 6, 15), PATRON),
    ("tn", "Túnez", "Tunisia", "af", False, (1, 1, 0, 6, 30), (1, 10, 1, 6, 15), (1, 10, 6, 15), PATRON),
    ("eg", "Egipto", "Egypt", "af", False, (2, 1, 0, 6, 30), (12, 15, 0, 4, 15), (12, 15, 4, 15), PATRON),
    # ---- Oceanía
    ("au", "Australia", "Australia", "oc", True, (7, 1, 0, 10, 31), (3, 15, 1, 11, 30), (7, 1, 11, 30),
     "Animals Today (2003): se cría de julio a octubre, los pichones se anillan y vuelan al año siguiente, con "
     "su temporada desde mediados de marzo; la principal va de pleno invierno a noviembre."),
    ("nz", "Nueva Zelanda", "New Zealand", "oc", False, SUR, (2, 15, 1, 5, 31), (8, 15, 12, 15), PATRON),
]


def defaults(row):
    code, name_es, name_en, continent, verified, breeding, young, old, notes = row
    return dict(
        name_es=name_es, name_en=name_en, countries=code.upper(), continent=continent, dates_verified=verified,
        active=True, position=50,
        breeding_start_month=breeding[0], breeding_start_day=breeding[1], breeding_start_offset=breeding[2],
        breeding_end_month=breeding[3], breeding_end_day=breeding[4],
        young_start_month=young[0], young_start_day=young[1], young_start_offset=young[2],
        young_end_month=young[3], young_end_day=young[4],
        old_start_month=old[0], old_start_day=old[1], old_end_month=old[2], old_end_day=old[3], notes=notes,
    )


def abrir_regiones(apps, schema_editor):
    """Crea las regiones que falten. Las que ya existen no se tocan: sus fechas las manda el panel."""
    Region = apps.get_model("pigeons", "Region")
    Region.objects.filter(code="us", continent="").update(continent="na", dates_verified=True)
    for row in REGIONS:
        Region.objects.get_or_create(code=row[0], defaults=defaults(row))
    cache.delete("loftproof:ranking-regions")  # el desplegable del ranking guarda la lista 5 minutos


def cerrar_regiones(apps, schema_editor):
    """Al deshacer solo se quitan las regiones nuevas que nadie usó; las usadas se desactivan."""
    Region = apps.get_model("pigeons", "Region")
    Pair = apps.get_model("loft", "Pair")
    codes = [row[0] for row in REGIONS]
    used = set(Pair.objects.filter(region__code__in=codes).values_list("region__code", flat=True))
    Region.objects.filter(code__in=used).update(active=False)
    Region.objects.filter(code__in=set(codes) - used).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("pigeons", "0014_region_continente_y_fechas_confirmadas"),
        ("loft", "0005_region_y_series_de_anillas"),
    ]

    operations = [
        migrations.RunPython(abrir_regiones, cerrar_regiones),
    ]
