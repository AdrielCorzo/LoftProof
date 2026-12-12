# Registro de auditorías del directorio

Cada ficha del directorio (one loft o club) se revisa contra lo que publica el organizador antes de publicarla.
Criterio: se publica solo si su web oficial confirma el lugar, un contacto público y, en un one loft, los costos de
la temporada. Lo que el organizador no publica se deja vacío. Solo se leen de forma automática las webs que lo
permiten en su robots.txt; las demás se cargan a mano desde el panel, leyendo la página en el navegador, o con lo
que envía el organizador.

Las fichas están en `backend/directory/listings.py` y cada una guarda su auditoría (fecha, fuentes y notas), que
también se ve en Panel → Directorio.

## Revisión del 2026-12-11

| Ficha | País | Web | Lugar | Costos | Fechas | Contacto | Estado |
|---|---|---|---|---|---|---|---|
| Victoria Falls World Challenge Pigeon Race | ZW | Sí | Sí (ciudad por el nombre y sus noticias) | Percha US$80, activación US$600 | Recepción y final; hot spots sin fecha | Email | **Publicada** |
| California Challenge Race | US (CA) | Sí | Sí | Percha desde $125, activación $250 | Recepción y distancias; carreras sin fecha | Teléfono y email | **Publicada** |
| Hoosier Classic | US (IN) | Sí | Sí | Percha $150, activación $650 (temporada 2026) | Recepción y distancias; carreras sin fecha | Teléfono y email | **Publicada** |
| Florida Pigeon Derby | US (FL) | Sí | Sí | En un folleto que no se pudo leer | No | Teléfono y email | En auditoría |
| Sooner Challenge | US (OK) | Sí | Sí | No los publica | No | Solo teléfono y formulario | En auditoría |
| Flying D Franchise Futurity | US (TX) | Sí | Sí | Solo $100 por equipo en una serie | No | Teléfono y email | En auditoría |
| Who Dares Wins | GB | Sí | Sí | £150 por paloma | Recepción y final sin fecha | No aparece | En auditoría |
| Tar Heel Classic One Loft Race | US (NC) | Solo en WinCompanion | Sí | Solo los de 2025 | No | No confirmado | En auditoría |
| AviRings Derby Pro | HU | Sí | Sin dirección | Convocatoria 2027 sin publicar | No | Dos emails distintos | En auditoría |
| Pattaya International Pigeon Race | TH | Sí | Sí | No están en la página | Sí | Teléfonos | En auditoría (falta su permiso) |

Lo que se encontró:

- **WinCompanion** (wincompanion.com) aloja las páginas de unos 65 one loft de Estados Unidos y 4 de Canadá, con
  sus reglas, percha y activación. Su robots.txt no permite la lectura automática, así que no se usa como fuente.
  Para esos derbies hay tres caminos: cargarlos a mano en el panel, que el organizador nos envíe los datos, o un
  acuerdo con WinCompanion que los cubra todos (y sus resultados).
- **Pattaya**: sus términos (sección 2) piden consentimiento por escrito para difundir su contenido. No se publica
  hasta tenerlo.
- **Webs que no respondieron** (no se pudo leer su robots.txt, así que no se leyeron): The Southern Belle, Trappers
  Loop Challenge, Golden Prairie OLR, Derby Arona Tenerife, Prince of Wales One Loft Classic y Adelaide Pigeon Club.
  Volver a intentarlo otro día.
- **Portadas sin costos**: la mayoría de las webs propias dan lugar y contacto en la portada, pero la percha y la
  activación están en un folleto o en otra página. Cada una necesita una segunda lectura.
- **Clubes**: todavía no hay ninguno auditado. Hace falta la web propia de cada club (no un listado de terceros con
  nombres y teléfonos de personas).

## Revisión del 2026-12-12

Segunda lectura: además de la portada se leyeron las páginas de reglas, programa, premios y contacto.

| Ficha | País | Lugar | Costos | Fechas | Contacto | Estado |
|---|---|---|---|---|---|---|
| Florida Pigeon Derby | US (FL) | Sí | Percha $150, activación $500 (reglas 2026) | Recepción y distancias; final «última semana de febrero» | Teléfono y email | **Publicada** |
| Flying D Franchise Futurity | US (TX) | Sí | Franquicia $1,500 + $500/año, percha $500 por equipo de 3, inscripción $1,000 | Recepción y distancias; final «último fin de semana de enero» | Teléfono y email | **Publicada** |
| Who Dares Wins | GB | Sí | £150 por paloma o £500 por 4 (temporada 2027) | Recepción y las 5 carreras con fecha | Email y teléfonos | **Publicada** |
| Sooner Challenge | US (OK) | Sí | Solo en WinCompanion | Solo en WinCompanion | Teléfono y formulario | En auditoría: avisar con el mensaje para fichas sin email |
| AviRings Derby Pro | HU | Sin dirección | Convocatoria 2027 sin publicar | No | Email y teléfono | En auditoría |
| Derby Internacional FCI Costa del Sol | ES | Sí | No publica el precio por paloma | Calendario con contradicciones | Email y teléfono | En auditoría (nueva) |

Lo que se encontró:

- **Who Dares Wins**: la portada sigue con los datos de 2026; las reglas y el programa ya son de 2027 y son los
  que se usan.
- **Flying D**: es un futurity por franquicias. Sus costos no encajan en percha y activación, así que van en la
  nota de costos (la activación guarda la inscripción de $1,000 por paloma).
- **Costa del Sol**: falta el precio de inscripción y activación de 2027, y la web se contradice en fechas. Hay
  que preguntar al organizador.
- **Sin respuesta otra vez**: Derby Costa de la Luz (robots.txt no se pudo leer). Las seis webs pendientes del día
  anterior siguen sin revisar.
- **Clubes**: ninguno todavía. La búsqueda solo devuelve noticias, fichas de ayuntamientos o directorios con
  teléfonos de socios. Las webs propias que aparecieron (Calgary Racing Pigeon Club) no se pudieron leer. Se
  preparó un prompt para que ChatGPT o Muse hagan el inventario por país; lo que traigan se verifica aquí antes de
  cargarlo.

## Inventario externo (ChatGPT/Muse) del 2026-12-12

El usuario pasó inventarios hechos con ChatGPT y Muse para EE. UU. (dos versiones), China, Polonia y Taiwán. Se
usan solo como pistas: cada ficha publicada se volvió a leer en la web oficial del organizador.

**Publicadas tras verificar** (EE. UU.): Tar Heel Classic (ahora con web propia, en Enfield, NC), Naples Pigeon
Derby, Texas Dash for Cash, Alabama Slammer (2027), Kankakee Perch (2027), Crooked River Challenge (2027), Garden
State Classic, Lucky 17 Challenge (2027), CBR One Loft Race y Blue Bucket Stampede. Taiwán: el club 屏榮信鴿聯誼會
(Pingrong), primer club del directorio. Hoosier Classic se actualizó (capacidad de 4500 palomas y teléfono de su
página de contacto).

**Correcciones sobre el inventario**: Lucky 17 ya publica las reglas de 2027 (6 palomas por $500, no 11); la
dirección de Pingrong es el n.º 85 de Xinpu Road (no el 315); Jerry's no publica el importe de la activación (el
inventario decía $300).

**En auditoría**: Jerry's One Loft Race, Golden Valley, Royal Cup, USA Pigeon Derby, Savers, Orlando Golden
Classic, Big Andy's y Beaver Creek; clubes Gulfcoast, Greater Atlanta, Indianapolis, West San Jose y Denver
International (sin contacto propio del club o con solo teléfonos personales de socios, que no se cargan);
Polonia: MWG Giewont (contacto confirmado, costos sin leer), Enduro y MWG Mazury.

**No se cargó**: China (74 fichas). Ninguna trae web oficial, email ni costos: casi todo sale de un agregador
(chinaxinge.com). Polonia: los 135 oddziały del PZHGP tienen web, pero solo 3 publican email y 2 teléfono; quedan
pendientes de un contacto del club. Las demás pistas que solo salen en WinCompanion, TOPigeon, SpeedFancier o
registros mercantiles tampoco se cargan.

**Duplicados encontrados en los archivos**:

- La versión 2 de EE. UU. contiene las 15 fichas de la versión 1 sin cambios; se usó solo la v2.
- «Flying D Pigeon Futurity» (pendientes) es la ficha ya publicada «Flying D Franchise Futurity».
- «Pacific Northwest Classic» y «Pacific Northwest Challenge» pueden ser la misma carrera; «Golden Valley One Loft
  Race», «Golden Valley Late Hatch Race» y «North Golden Valley OLR» pueden ser del mismo organizador.
- Calendario de Polonia: los eventos de Enduro salen dos veces (en polaco y en español), igual que la recepción de
  MWG Kaszuby; los vuelos de Bruselas (27-06) y Sogel (19-07) de Włoszczowa salen con dos nombres del oddział.
- Calendario de China: 孝感 (13-11-2025), 莒南 (05-10-2026) y 长沙南湖 (28-10-2025) tienen la misma carrera
  dos veces.
- Pendientes de Polonia: siete one loft repetidos (Kiełczew, Małopolska, Carpatia, Derby Kamionka, Rogowo, Roztocze
  y SuperGolab); Champions Area OLR y MWG Giewont están a la vez en fichas y en pendientes.
- Pendientes de China: varias asociaciones provinciales salen en dos filas (por ejemplo 青海, 江西/南昌, 甘肃/兰州,
  贵州/贵阳) y 10 entidades están en fichas y en pendientes.
- No son duplicados, aunque lo parezcan: las carreras «Race» y «B Race» del Gulfcoast del mismo día, los dos
  sprints de 56 millas de Texas Dash y los de 103 millas de Crooked River, y los palomares de primavera y otoño
  (春棚/秋棚) de un mismo organizador chino.

## Alemania, Reino Unido, Bélgica y Países Bajos (2026-12-12)

Inventarios de ChatGPT/Muse de DE, GB, BE y NL revisados contra la web oficial de cada uno.

Publicados:

- Northern Premier One Loft Race (Salford): reglas 2027, £1.000 por paloma, 250 plazas, £120.000 según inscripciones.
- Internationales Upland-Derby (Willingen): 2027, 120 € por paloma, cupo lleno. El teléfono del presidente no se guarda.
- Sans Peur Herent, Land van Aalst (Lede) y Union 1506 (Mont-Saint-Guibert): local o ciudad y email del club.
- Federaciones con oficina propia: NPO (Arnhem), RPRA (Stonehouse) y VDB (Essen). Se listan como club porque son el contacto oficial del país.

En auditoría: Frankenderby (la Ausschreibung publicada es de 2025), Bremen Masters, UK Premier, Autumn Ace, SNFC, NRCC, British Barcelona Club, KBDB, Afdeling Zuidwest y De Luchtpost Boxtel. El motivo de cada uno está en la nota de su auditoría.

Sin cargar:

- Unos 160 Regionalverbände y RV alemanes, 269 sociedades belgas y 476 entradas neerlandesas sin email propio del club. Van a la segunda vuelta de búsqueda de emails.
- RV Wattenscheid 1919: solo publica la dirección y el teléfono privados del presidente.
- Filipinas: 12 one loft y 12 clubes, todos sacados de Topigeon o YonaPro, sin web, email, sede ni costos. No hay perfil de país ni moneda PHP todavía; se cargarán cuando haya un dato oficial.
- Ninguno de los inventarios de BE y NL trae one lofts activos (Chase the Ace, ONE LOFT ASBL y los históricos neerlandeses quedan fuera).

## España y Cuba (2026-12-12)

Publicados:

- Parra Negra Canarias O.L.C. (Arucas): bases 2026-27, equipo de 8 por 500 €, activación 100 €, premios según activadas. La web es inconsistente con el total de premios; está en la nota.
- Federaciones con sede y email propios: RFCE (Madrid), Federació Catalana (Barcelona), Comunidad Valenciana (Paterna) y Federación Canaria (Las Palmas).

En auditoría: Europa Master Winter Race (no dice dónde está el palomar de invierno), Federación Andaluza (sin email ni teléfono), Reial Club Columbòfil de Catalunya, Mensaxeiras de Cambre y Federación Galega.

Cuba: ningún derby ni delegación tiene web o email propios. Todo viene de PAMPA.live, Facebook o directorios sin fecha. Se cargan en auditoría la FCC y siete derbis con actividad 2026 (Yayabo, Sancti Spíritus, Ciego de Ávila, Bayamo Granma, Holguín OLR, La Villa del Undoso y Del Toro). Los teléfonos personales de operadores que da PAMPA no se guardan.

España sin cargar: unos 90 clubes que solo aparecen en clasificaciones federativas, sin ciudad ni contacto. Van a la búsqueda de emails.

## Emails verificados (2026-12-12)

Muse revisó el email de contacto de las 55 fichas de la primera y la segunda tanda, con la URL donde lo publica el
organizador (web oficial, Facebook oficial, su federación o un PDF oficial). Resultado: 44 confirmados, 1 cambiado,
8 sin email y 2 con emails contradictorios. Cada ficha guarda la fuente y una nota en su auditoría.

Qué se cargó:

- 16 emails públicos nuevos y 18 de contacto (a quién escribimos). Upland-Derby cambia al email del presidente que da
  la convocatoria 2027 (info@upland-derby.de ya no aparece). Pingrong pierde service@prxg.org: ya no está en su web.
- RPRA: se muestra racingsupport@rpra.org y se escribe a chrissutton@rpra.org (director ejecutivo), los dos del
  reglamento oficial 2026.
- Clubes con emails personales de socios (Gulfcoast, Indianapolis): solo como email de contacto, no se muestran,
  igual que los teléfonos personales.
- Royal Cup Race da dos emails en su web: se usa ccsdrace@yahoo.com, el de la portada, que es la fuente más
  reciente (el del formulario de 2024 era calclassic.olr@gmail.com).
- MWG Mazury, sin cargar: da dos emails con personas distintas. Hasta confirmar, entra por el aviso a fichas sin
  email.
- Sin email publicado: Blue Bucket Stampede, Pingrong, Sooner Challenge, Greater Atlanta, Savers, West San Jose,
  Denver ICA y Enduro.
- AviRings publica su dirección en Odranci (Eslovenia); la ficha sigue en Hungría, donde vuela el derby, y queda
  pendiente de actualizar cuando salga la convocatoria 2027.

El cargador (`cargar_directorio`) ahora actualiza la auditoría del mismo día que cargó él mismo, para que entren
estas correcciones; las auditorías hechas a mano en el panel no se tocan. Ninguna ficha cambia de estado: la
verificación de emails no cambia la web, el lugar ni los costos auditados.
