"""
config.py
=========
Centralized configuration loader for the Guild Glory Bot.

Loads all runtime configuration from environment variables (via python-dotenv
for local development). No secrets are ever hardcoded here — everything is
pulled from the environment so the same codebase works identically on a
local machine and on Railway.

Import the singleton `settings` object anywhere you need configuration:

    from config import settings
    print(settings.BOT_TOKEN)
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from typing import List

from dotenv import load_dotenv

# Load a local .env file if present. On Railway, real environment variables
# are injected directly and this call is a harmless no-op.
load_dotenv()


def _get_env(name: str, default: str | None = None, required: bool = False) -> str:
    """
    Fetch an environment variable with optional required-ness validation.

    Args:
        name: Environment variable name.
        default: Value to use if the variable is not set.
        required: If True and the variable is missing, the process exits
            with a clear error instead of failing later with a confusing
            traceback.

    Returns:
        The resolved string value.
    """
    value = os.getenv(name, default)
    if required and (value is None or value == ""):
        sys.stderr.write(
            f"[config] FATAL: required environment variable '{name}' is not set.\n"
            f"Copy .env.example to .env and fill it in, or set it in your "
            f"Railway service variables.\n"
        )
        sys.exit(1)
    return value  # type: ignore[return-value]


def _get_env_list(name: str, default: str = "") -> List[int]:
    """Parse a comma-separated list of Telegram user IDs from the environment."""
    raw = os.getenv(name, default)
    if not raw:
        return []
    result = []
    for chunk in raw.split(","):
        chunk = chunk.strip()
        if chunk:
            try:
                result.append(int(chunk))
            except ValueError:
                sys.stderr.write(f"[config] WARNING: ignoring invalid ID '{chunk}' in {name}\n")
    return result


@dataclass(frozen=True)
class Settings:
    """Immutable application settings, populated once at import time."""

    # --- Telegram ---
    BOT_TOKEN: str = field(default_factory=lambda: _get_env("BOT_TOKEN", required=True))
    OWNER_IDS: List[int] = field(default_factory=lambda: _get_env_list("OWNER_IDS"))

    # --- Database ---
    DATABASE_URL: str = field(default_factory=lambda: _get_env("DATABASE_URL", required=True))

    # --- Guild defaults (overridable later via /settings) ---
    DEFAULT_GUILD_NAME: str = field(default_factory=lambda: _get_env("GUILD_NAME", "My Guild"))
    DEFAULT_TIMEZONE: str = field(default_factory=lambda: _get_env("GUILD_TIMEZONE", "UTC"))
    DEFAULT_LANGUAGE: str = field(default_factory=lambda: _get_env("GUILD_LANGUAGE", "en"))

    # --- Behaviour ---
    LOG_LEVEL: str = field(default_factory=lambda: _get_env("LOG_LEVEL", "INFO"))
    RATE_LIMIT_MAX_CALLS: int = field(
        default_factory=lambda: int(_get_env("RATE_LIMIT_MAX_CALLS", "8"))
    )
    RATE_LIMIT_WINDOW_SECONDS: int = field(
        default_factory=lambda: int(_get_env("RATE_LIMIT_WINDOW_SECONDS", "10"))
    )
    PAGE_SIZE: int = field(default_factory=lambda: int(_get_env("PAGE_SIZE", "8")))

    # --- Deployment ---
    ENVIRONMENT: str = field(default_factory=lambda: _get_env("ENVIRONMENT", "production"))


settings = Settings()
