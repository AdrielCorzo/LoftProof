"""Lectura de variables de entorno (en el servidor vienen de /etc/loftproof/loftproof.env)."""
import os


def env(key, default=None):
    value = os.environ.get(key)
    return default if value is None or value.strip() == "" else value.strip()


def env_bool(key, default=False):
    return env(key, "1" if default else "0").lower() in ("1", "true", "yes", "on")


def env_int(key, default):
    return int(env(key, str(default)))


def env_list(key, default=""):
    return [item.strip() for item in env(key, default).split(",") if item.strip()]
