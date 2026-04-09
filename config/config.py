"""
MediFlow Configuration Module
Loads all settings from environment variables (.env file).
Call config.validate() before any DB operation to fail fast on missing vars.
"""

import os
import logging
from dotenv import load_dotenv

# Load .env file from project root (two levels up from config/)
_env_path = os.path.join(os.path.dirname(__file__), '..', '.env')
load_dotenv(dotenv_path=_env_path, override=False)

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
DB_HOST: str = os.getenv('DB_HOST', 'localhost')
DB_PORT: int = int(os.getenv('DB_PORT', '5432'))
DB_NAME: str = os.getenv('DB_NAME', 'mediflow')
DB_USER: str = os.getenv('DB_USER', 'postgres')
DB_PASSWORD: str = os.getenv('DB_PASSWORD', '')

# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------
LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO').upper()
APP_ENV: str = os.getenv('APP_ENV', 'development')

# ---------------------------------------------------------------------------
# Derived helpers
# ---------------------------------------------------------------------------
DATABASE_URL: str = (
    f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}"
    f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

PSYCOPG2_DSN: str = (
    f"host={DB_HOST} port={DB_PORT} dbname={DB_NAME} "
    f"user={DB_USER} password={DB_PASSWORD}"
)

_REQUIRED_VARS = ['DB_HOST', 'DB_PORT', 'DB_NAME', 'DB_USER', 'DB_PASSWORD']


def validate() -> None:
    """
    Raise EnvironmentError if any required environment variable is missing
    or empty. Call this at application startup before any DB interaction.
    """
    missing = []
    for var in _REQUIRED_VARS:
        value = os.getenv(var)
        if not value:
            missing.append(var)

    if missing:
        raise EnvironmentError(
            f"Missing required environment variables: {', '.join(missing)}. "
            f"Copy .env.example to .env and fill in the values."
        )

    # Validate DB_PORT is a valid integer
    try:
        port = int(os.getenv('DB_PORT', '5432'))
        if not (1 <= port <= 65535):
            raise ValueError
    except ValueError:
        raise EnvironmentError(
            f"DB_PORT must be an integer between 1 and 65535, "
            f"got: {os.getenv('DB_PORT')}"
        )

    logging.getLogger(__name__).debug(
        "Configuration validated: ENV=%s, DB=%s@%s:%s/%s",
        APP_ENV, DB_USER, DB_HOST, DB_PORT, DB_NAME
    )
