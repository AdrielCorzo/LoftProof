# Fuentes de datos y verificación

Versión 18 · 11 de diciembre de 2026

## 1. De dónde viene la información
LoftProof combina dos tipos de información:
- Información pública de carreras y derbies.
- Información que suben los criadores y los organizadores, que es responsabilidad de quien la sube.

## 2. Cómo obtenemos la información pública
- Antes de importar datos de un sitio revisamos su archivo robots.txt y sus términos de uso. Si los términos prohíben la extracción automatizada, no importamos ese sitio salvo que firmemos un acuerdo con su titular.
- Solo accedemos a páginas públicas: nunca a áreas protegidas con contraseña, y no eludimos bloqueos ni límites técnicos.
- Nuestro importador se identifica como «LoftProofBot», limita la frecuencia de sus visitas (al menos 3 segundos entre páginas de un mismo sitio, o más si su robots.txt lo pide), solo lee páginas del sitio dado de alta y deja de acceder si el titular lo pide o si el robots.txt lo prohíbe.
- Cuando un sitio guarda la temporada elegida en una cookie de sesión, la usamos solo mientras leemos esas páginas y no la conservamos. Nunca iniciamos sesión en el sitio.
- De los derbies importamos solo carreras de más de 100 millas (160,9 km): la final, los hot spots y las demás carreras de esa distancia. Los vuelos de entrenamiento y las carreras más cortas no se importan ni cuentan para ninguna puntuación. El número de palomas de cada carrera es el de enjauladas que publica la fuente; si no lo publica, el de las palomas que aparecen en sus resultados. La distancia es la que publica la fuente.
- Los resultados de una carrera se vuelven a leer hasta 5 días después de su fecha, porque las fuentes los corrigen; después quedan cerrados y solo el equipo puede volver a importarlos.
- Si la misma carrera aparece en dos sitios (por ejemplo, la web del derby y un agregador de resultados), la reconocemos por la fecha, el nombre, la distancia, el número de palomas y, sobre todo, porque coinciden las palomas y sus puestos. Se guarda una sola vez para las puntuaciones; la copia queda marcada como duplicada.
- Los resultados solo los añade LoftProof. Los criadores no pueden subir ni modificar resultados. Si falta un resultado de una paloma o de un pichón, el criador puede escribir a contact@loftproof.com con la anilla, la carrera, la fecha y un enlace a los resultados publicados; el equipo lo comprueba y, si es correcto, lo añade a mano. Ese resultado cuenta igual que uno importado y queda en el registro encadenado.
- Si una paloma de los resultados no estaba en LoftProof, se crea «sin reclamar», con el palomar que figura en la fuente, hasta que su criador la reclame. Si el palomar de la fuente no coincide con el de la cuenta que la reclama, lo revisa un administrador.
- También recibimos resultados mediante acuerdos de datos o porque los propios organizadores los suben.
- Cada carrera muestra su estado de permiso: permite importar, acuerdo de datos, sube el organizador o no lo permite. Las carreras que no lo permiten no se importan ni cuentan para ninguna puntuación.

## 3. Público no significa libre de obligaciones
Que un resultado sea público no nos libera de proteger los datos personales que contiene, como el nombre de un criador. A esa información le aplicamos la Política de privacidad, y cualquier persona puede oponerse a su uso o pedir que se corrija.

## 4. Información que suben los usuarios
- Los pedigríes, las anillas, los registros del palomar por años (parejas numeradas, pichones y palomas), las declaraciones de pichones, las ventas y las fotos los sube cada criador u organizador bajo su responsabilidad.
- Las anillas se muestran tal como aparecen en la fuente, en el pedigrí o como las escribe el criador, sin abreviarlas. También se aceptan anillas personalizadas que no siguen el formato país-año-número. Los códigos provisionales que algunos derbies ponen a las palomas sin anilla publicada (letras y cifras sin año, como KW020) no son anillas y no se importan. Cuando volvemos a importar una carrera, sus resultados quedan exactamente como los publica la fuente en ese momento. Para reconocer la misma paloma aunque cada fuente escriba su anilla distinto, LoftProof usa además una clave interna que no cambia lo que se muestra.
- Al leer una foto, la inteligencia artificial copia solo lo que está escrito y deja en blanco lo que no se lee claro; nunca completa anillas. Si la foto no se ve bien, pedimos otra. El criador completa, comprueba y confirma con una casilla antes de guardar.
- Una pareja formada por dos palomas del mismo criador cuenta como declaración de pichones y sirve de evidencia para verificar a sus hijos. Si alguna de las dos palomas no figura a su nombre, la pareja queda solo en su palomar privado y no prueba nada.
- Cada pareja se declara para una región: la zona donde vuelan sus pichones, que puede ser distinta del país donde vive el criador (por ejemplo, si sus pichones van a un derby one loft de otro país). Guardamos la fecha y la hora en que cada pichón se declaró en su pareja; si se cambia de pareja, cuenta la fecha del cambio.
- El criador puede indicar las series de anillas que compró para cada año. Solo sirven para calcular qué parte de esas anillas declaró como pichones («palomar completo»).
- Antes de guardar un pedigrí, quien lo sube revisa los datos y declara que son verdaderos. Esa declaración queda registrada con la fecha, la versión de los Términos y la huella en el registro encadenado.

## 5. Cómo verificamos
- Un vínculo se marca como verificado cuando hay evidencia en el sistema: un vínculo verificado previamente, la declaración de pichones del criador o una prueba de ADN.
- Sin evidencia, el vínculo queda «sin prueba todavía» y cuenta a la mitad en las puntuaciones.
- Si la información contradice un registro, el vínculo queda «en disputa» y no cuenta. Estar en disputa no significa que alguien mienta.
- La inteligencia artificial lee documentos y sugiere resoluciones; las decisiones sobre disputas y cuentas las toma una persona.

## 6. Puntuación familiar
La puntuación de 0 a 100 se calcula con un método publicado en la plataforma («Preguntas frecuentes»), a partir de los resultados propios y de los parientes (padres, hijos, hermanos, medios hermanos, abuelos, nietos, tíos, sobrinos y primos), ponderados por parentesco, tipo de carrera, tamaño del lote, antigüedad y verificación. Se guarda con 4 decimales y se muestra con 2. Es una estimación estadística, no una garantía de rendimiento.
- Solo cuentan para las puntuaciones las carreras con al menos 100 palomas. Las carreras más pequeñas se muestran en los resultados, pero no puntúan.
- Una carrera en la que la paloma se perdió cuenta en su media con un rendimiento bajo (por debajo del último en llegar): con 4 carreras y una perdida, se promedian las 4. Si la web de un derby solo publica las palomas que llegaron, una paloma que corrió una carrera del derby y no aparece en ninguna de las siguientes se da por perdida en la siguiente; si la web publica sus perdidas, usamos las que publica.
- Una paloma tiene puntuación si corrió al menos 2 carreras que cuentan (perderse también cuenta) o si al menos 2 de sus hijos corrieron. Si no, se muestra «sin puntuación» y no entra en los rankings.
- Si dos palomas o dos parejas empatan en puntuación y confianza, decide el resultado de carrera: si compitieron juntas, la que quedó mejor en la última carrera que corrieron las dos; si no, la de mejor resultado en su última carrera según las palomas que compitieron. La anilla nunca desempata.
- El tamaño del lote no tiene tope: un derby con más palomas cuenta más (por ejemplo, 10.000 palomas cuentan más que 1.000). El valor crece cada vez más despacio según el número de palomas.
- Cada paloma tiene una puntuación general, con todas sus carreras, y otra para cada distancia: velocidad, medio fondo y fondo. Los cortes siguen a la AU (American Racing Pigeon Union): medio fondo desde 250 millas, fondo desde 350 millas y velocidad por debajo de 250 millas. La distancia es la que publica la fuente; las carreras sin distancia publicada solo cuentan en la general.

### Ranking de parejas reproductoras
- El ranking es por regiones. Cada región tiene publicadas en la plataforma sus fechas de cría, de temporada de pichones y de temporada de adultas. Hay una región por país. En algunas el inicio de la temporada de pichones es una estimación por el calendario habitual del país: se muestra como «fecha provisional» y puede cambiar cuando la confirmemos con el calendario de su federación o de sus clubes.
- Una pareja entra en el ranking de la región donde un criador la declaró. Solo cuentan las palomas declaradas como pichón de su pareja (con los mismos padres que figuran en LoftProof) antes del primer día de la temporada de pichones de esa región, y solo sus carreras posteriores a la declaración. Una paloma adulta cuenta si se declaró a tiempo cuando era pichón; si no, no cuenta nunca. Lo declarado después queda en el palomar del criador, pero no suma al ranking.
- Un pichón declarado a tiempo que su criador marca como perdido o muerto, y que no tiene resultados, cuenta como paloma perdida en la puntuación «todos los hijos» de su pareja.
- Su puntuación sale de los resultados de esa familia: los hijos de la pareja son los que más cuentan; después, los hijos de uno solo, los hermanos, los padres y los resultados propios; y con menos peso, nietos, sobrinos, medios hermanos, abuelos, tíos y primos.
- Cada resultado vale según el puesto y las palomas que compitieron. Un pariente con muchos resultados pesa más que uno con un solo resultado.
- Cada pareja tiene dos puntuaciones generales: una con todos los hijos, en la que la carrera en que una paloma se perdió cuenta con un rendimiento bajo, y otra «sin perdidas», que quita las carreras en que cada paloma se perdió. Un pichón perdido en la final sigue aportando sus carreras anteriores en las dos: su rendimiento es la media de sus carreras, ponderada por el tipo y el lote de cada una. El ranking se puede ordenar por cualquiera de las dos.
- Para entrar en el ranking hacen falta al menos 2 pichones de la pareja declarados a tiempo y con resultados (y, en el orden «sin perdidas», al menos 2 que no se hayan perdido). Junto a la puntuación mostramos cuántos pichones y cuántas temporadas hay detrás.
- Hay un ranking principal y uno abierto. En el principal solo entran las parejas cuyos pichones son de años con «palomar completo»: el criador declaró como pichones al menos el 90 % de las anillas que dijo haber comprado ese año. El abierto incluye a todas las parejas con datos suficientes.
- El ranking actual cuenta las carreras de la temporada en curso y de las 2 anteriores; cada temporada atrás un resultado pesa un 10 % menos, y los pichones de hace 3 temporadas o más ya no aportan a los reproductores. El ranking de cada año usa solo los resultados de las carreras de ese año y queda como historial. También se puede ver con todas las carreras, solo como pichones (su primera temporada en la región) o solo como adultas.
- Los valores exactos están publicados en «Preguntas frecuentes» y pueden cambiar; cada cambio queda registrado.

### Ajustes manuales
El equipo puede sumar o restar un número limitado de puntos para corregir un error de datos comprobado (por ejemplo, un resultado duplicado en la fuente) y puede sacar una paloma o una pareja del ranking mientras revisa un posible error o fraude. El ajuste y su motivo se muestran en la ficha y quedan en el registro encadenado.

### Consanguinidad de una pareja («Emparejar»)
- Quien tiene cuenta puede probar una pareja antes de juntarla. Calculamos la consanguinidad del pichón que saldría con el coeficiente de Wright: por cada antepasado que comparten el macho y la hembra, y por cada par de caminos hasta él que no repita paloma, se suma (½) elevado a las generaciones recorridas más una, multiplicado por 1 más la consanguinidad de ese antepasado.
- Se usan los padres que figuran en LoftProof, hasta 10 generaciones del pichón. Los vínculos rechazados no cuentan; los que están sin verificar o en disputa sí, y por eso mostramos aparte el resultado solo con vínculos verificados cuando es distinto.
- Un antepasado que falta cuenta como si no fuera pariente de nadie, así que el resultado es un mínimo. Junto al número mostramos cuánto pedigrí conocemos en cada generación.
- Solo funciona con palomas que la cuenta puede ver completas: las suyas, las de su palomar y las que tenga desbloqueadas. No guardamos las parejas que se prueban.
- Es una estimación, no una garantía sobre la ascendencia, la salud ni el rendimiento de ningún pichón.

## 7. Pedigrí en PDF y código de verificación
- El pedigrí en PDF recoge lo que LoftProof tenía registrado el día de la descarga: árbol de 4 generaciones con la puntuación, el estado del vínculo y los mejores resultados de cada paloma, y después los resultados de la paloma y de sus parientes. Solo incluye resultados de fuentes que permiten importarlos.
- Aparecen las palomas con vínculo verificado y las que aún no lo tienen. Cada una lleva su estado («verificada», «sin prueba todavía», «en disputa» o «vínculo rechazado») y el PDF explica en la primera página qué significa cada uno y cuánto cuenta en la puntuación.
- Cada PDF lleva un código de verificación y un código QR. Guardamos una copia de los datos impresos y su huella digital (SHA-256). En loftproof.com/verificar cualquiera puede comprobar que el PDF lo generó LoftProof y que el registro no se alteró, comparando los datos con los del papel.
- Si los datos cambian después (un resultado nuevo, un vínculo verificado o una disputa), el PDF ya descargado no cambia: para ver lo último, consulta la ficha actual de la paloma.

## 8. Disputas
- Cuando dos declaraciones chocan, avisamos a las partes y pedimos evidencia: confirmación del criador, factura, traspaso de la anilla o prueba de ADN.
- Las disputas las resuelven las partes entre ellas, en el chat del caso: quien declaró puede retirar su declaración y el criador avisado puede aceptarla.
- Si pasan 3 meses sin acuerdo, o si las dos partes indican que no hay acuerdo, decide el equipo de LoftProof con la evidencia disponible.
- El coste de una prueba de ADN lo asume quien la solicita, salvo que el administrador decida otra cosa.

## 9. Prevención de fraude
Si una cuenta suma tres pedigríes en conflicto con registros verificados, se detiene la subida de nuevos pedigríes y se abre una revisión. Informamos del motivo y de cómo reclamar, y un administrador revisa el caso antes de cualquier decisión definitiva.

La inteligencia artificial comprueba que cada foto subida sea un pedigrí o un registro de palomas. Tres fotos seguidas que no lo sean pausan las subidas durante una hora; si se repite varias veces, la cuenta pasa a revisión de un administrador. Una foto borrosa u oscura no cuenta como infracción.

Revisamos de forma automática la coherencia de lo que declaran los criadores: pichones declarados después de su primera carrera, parejas con más pichones de los habituales en un año, anillas de un año distinto al del palomar, el mismo pichón declarado en dos parejas y padres que no coinciden con los registrados. Son señales para que una persona las revise, no decisiones automáticas.

Limitamos las búsquedas y las consultas por cuenta y por conexión para impedir la extracción masiva de datos.

## 10. Correcciones y retiradas
Si eres titular de una fuente, criador o persona mencionada y quieres corregir o retirar información, escribe a contact@loftproof.com indicando la carrera, la anilla o el dato concreto.

## 11. Directorio de one loft y clubes
- Cada ficha se arma con información pública del organizador (su web oficial o las páginas donde anuncia sus carreras): lugar, costos, fechas, carreras y contacto. Anotamos las fuentes y la fecha de la revisión, que se ven en la ficha.
- Una ficha solo se publica si la revisión está completa: la web oficial confirma el lugar, un contacto público y, en un one loft, los costos de la temporada. Lo que el organizador no publica se deja vacío; no estimamos nada.
- Solo leemos de forma automática las webs que lo permiten en su robots.txt. Si una web no lo permite, la ficha se completa a mano o con lo que nos envía el organizador.
- El organizador puede corregir y actualizar su ficha con su usuario. Mostramos cuándo la confirmó y la volvemos a revisar.
- El organizador puede subir los resultados de sus carreras en Excel o CSV, un archivo por carrera de 100 millas o más. Declara que son los oficiales, el equipo revisa cada archivo y solo entonces se importa; hasta ese momento no cuenta para ninguna puntuación. Esas carreras figuran como «sube el organizador».
- «Partner» es el organizador que comparte sus resultados con LoftProof.
- Si el organizador pide eliminar su ficha, la retiramos y borramos sus datos; puede hacerlo él mismo desde el enlace de nuestros correos o escribirnos. Las reglas completas están en las Normas para one loft y clubes.
