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
