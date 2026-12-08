"""Robots que no son buscadores: qué pueden leer de LoftProof.

Tres grupos:
- Entrenamiento de IA y extracción masiva de datos: no leen nada. El robots.txt se lo prohíbe (solo lo obedecen los
  honestos) y el middleware responde 403 a los que se presentan con su nombre aunque ignoren el robots.txt.
- Buscadores con IA que citan la fuente con un enlace (la búsqueda de ChatGPT, Claude, Perplexity…): solo leen las
  páginas de contenido (inicio, ranking y preguntas frecuentes) y /llms.txt. Las fichas de paloma, las parejas y lo
  demás les dan 403: los datos de las palomas no salen de LoftProof.
- Googlebot, Bingbot y los navegadores normales no están en ninguna lista: los gobierna el robots.txt de «*».
  Las respuestas con IA de Google (AI Overviews) y de Bing (Copilot) usan esos mismos buscadores.
"""

AI_TRAINING = [
    "GPTBot", "ClaudeBot", "Claude-Web", "anthropic-ai", "Google-Extended", "GoogleOther", "Applebot-Extended",
    "CCBot", "Bytespider", "Amazonbot", "FacebookBot", "meta-externalagent", "meta-externalfetcher", "cohere-ai",
    "cohere-training-data-crawler", "Diffbot", "ImagesiftBot", "Omgilibot", "Omgili", "YouBot", "Timpibot",
    "AI2Bot", "PanguBot", "Webzio-Extended", "Kangaroo Bot", "Scrapy",
]
# Se activan cuando alguien pregunta algo al asistente y enlazan la página que citan.
AI_SEARCH = [
    "OAI-SearchBot", "ChatGPT-User", "Claude-SearchBot", "Claude-User", "PerplexityBot", "Perplexity-User",
    "DuckAssistBot", "MistralAI-User",
]
SCRAPERS_AND_SEO_TOOLS = [
    "AhrefsBot", "SemrushBot", "MJ12bot", "DotBot", "DataForSeoBot", "BLEXBot", "PetalBot", "Barkrowler",
    "SeekportBot", "ZoominfoBot",
]
BLOCKED_AGENTS = AI_TRAINING + SCRAPERS_AND_SEO_TOOLS

# Páginas que pueden leer los buscadores con IA (sin parámetros). Las demás les dan 403.
AI_SEARCH_PAGES = ["/", "/ranking/", "/preguntas/"]
AI_SEARCH_FILES = ["/llms.txt", "/robots.txt"]

_BLOCKED = [name.lower() for name in BLOCKED_AGENTS]
_AI_SEARCH = [name.lower() for name in AI_SEARCH]


def is_blocked_agent(user_agent: str) -> bool:
    agent = (user_agent or "").lower()
    return any(name in agent for name in _BLOCKED)


def is_ai_search_agent(user_agent: str) -> bool:
    agent = (user_agent or "").lower()
    return any(name in agent for name in _AI_SEARCH)


def ai_search_paths():
    """Direcciones abiertas a los buscadores con IA, en español (raíz) y en inglés (/en/)."""
    return AI_SEARCH_PAGES + ["/en" + path for path in AI_SEARCH_PAGES] + AI_SEARCH_FILES


def ai_search_may_read(request) -> bool:
    return request.method in ("GET", "HEAD") and not request.GET and request.path in ai_search_paths()
