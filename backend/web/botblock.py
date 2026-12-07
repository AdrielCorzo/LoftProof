"""Rastreadores de entrenamiento de IA y de extracción masiva de datos.

La misma lista alimenta el robots.txt (que solo obedecen los honestos) y el middleware, que responde 403
a los que se presentan con su nombre aunque ignoren el robots.txt. Googlebot y Bingbot no están aquí."""

AI_TRAINING_AND_ASSISTANTS = [
    "GPTBot", "ChatGPT-User", "OAI-SearchBot", "ClaudeBot", "Claude-Web", "Claude-User", "Claude-SearchBot",
    "anthropic-ai", "PerplexityBot", "Perplexity-User", "Google-Extended", "GoogleOther", "Applebot-Extended",
    "CCBot", "Bytespider", "Amazonbot", "FacebookBot", "meta-externalagent", "meta-externalfetcher", "cohere-ai",
    "cohere-training-data-crawler", "Diffbot", "ImagesiftBot", "Omgilibot", "Omgili", "YouBot", "Timpibot",
    "DuckAssistBot", "MistralAI-User", "AI2Bot", "PanguBot", "Webzio-Extended", "Kangaroo Bot", "Scrapy",
]
SCRAPERS_AND_SEO_TOOLS = [
    "AhrefsBot", "SemrushBot", "MJ12bot", "DotBot", "DataForSeoBot", "BLEXBot", "PetalBot", "Barkrowler",
    "SeekportBot", "ZoominfoBot",
]
BLOCKED_AGENTS = AI_TRAINING_AND_ASSISTANTS + SCRAPERS_AND_SEO_TOOLS
_LOWER = [name.lower() for name in BLOCKED_AGENTS]


def is_blocked_agent(user_agent: str) -> bool:
    agent = (user_agent or "").lower()
    return any(name in agent for name in _LOWER)
