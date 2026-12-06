# LoftProof

**Prove your pedigree.** Plataforma para verificar pedigríes de palomas mensajeras con lo que hace cada familia en carreras y derbies one loft.

Estado: **prototipo v0.11** (solo frontend, datos de ejemplo ficticios).

## Qué hay en este repositorio

| Carpeta | Contenido |
|---|---|
| `prototype/` | Prototipo navegable en un solo `index.html` (ES/EN), con sus imágenes en `img/`. |
| `docs/legal/` | Términos de uso, Política de privacidad y Fuentes de datos y verificación, en español e inglés. Borradores pendientes de revisión legal. |
| `deploy/` | `setup-server.sh`: prepara un VPS Ubuntu 24.04 (PostgreSQL, Redis, Nginx, firewall, Fail2ban, swap, base de datos y credenciales fuera del repositorio). |

## Cómo verlo

Abre `prototype/index.html` en el navegador. Botones de demo en la pantalla de acceso:

- **Entrar con la cuenta de demostración**: usuario criador.
- **Entrar como administrador**: panel con discrepancias, cuentas, palomas, carreras, registro y políticas.

## Límites del prototipo

- Todo vive en el navegador: las cuentas, los cambios y las políticas editadas se guardan en `sessionStorage` y se pierden al cerrar la pestaña.
- La lectura de fotos de pedigrí con IA usa el entorno de artefactos de Claude (`window.claude`). Fuera de ese entorno el botón de leer la foto no funciona. En producción esa llamada la hace el backend con la API de Anthropic y la clave en el servidor.
- Las contraseñas de demostración se comparan en el cliente. No sirve como autenticación real.
- Los textos legales tienen datos entre corchetes por completar (nombre legal, dirección, emails, agente DMCA).

## Arquitectura propuesta para producción

| Pieza | Elección | Para qué |
|---|---|---|
| Servidor | VPS (2 vCPU, 8 GB de RAM para empezar) | Control total: workers, cron, motor de búsqueda |
| Backend | Django + Django REST Framework | API, cuentas, panel de administración |
| Base de datos | PostgreSQL | Palomas, vínculos, resultados, registro encadenado |
| Tareas en segundo plano | Celery + Redis | Importar resultados, leer pedigríes con IA, recalcular puntuaciones |
| Búsqueda | Meilisearch (o búsqueda de texto de PostgreSQL al inicio) | Buscar entre millones de anillas con filtros |
| Archivos | Almacenamiento de objetos compatible con S3 | Fotos de pedigrí, privadas por defecto |
| IA | API de Anthropic desde el backend | Leer pedigríes y resumir casos para el administrador |
| Frontend | El prototipo como referencia de diseño | Se migra a plantillas o a un frontend separado |

## Pendientes antes de abrir al público

1. Completar los datos entre corchetes de `docs/legal/` y pasar los textos a un abogado.
2. Registrar el agente designado DMCA en la Oficina de Copyright de EE. UU.
3. Construir el backend y mover la verificación, la puntuación y el registro al servidor.
4. Guardar cada aceptación de políticas en el servidor con fecha, IP, versión y huella del texto.
