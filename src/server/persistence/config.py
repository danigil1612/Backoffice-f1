"""Database configuration read from environment variables."""

from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

DATABASE_VARIABLES = {
    "test": "DB_URL_TEST",
    "development": "DB_URL_DEVELOPMENT",
    "production": "DB_URL_PRODUCTION",
}


def get_database_url() -> str:
    environment = os.getenv("ENVIRONMENT", "test").lower()
    if environment not in DATABASE_VARIABLES:
        raise ValueError(f"ENVIRONMENT must be one of {list(DATABASE_VARIABLES)}")

    variable = DATABASE_VARIABLES[environment]
    url = os.getenv(variable)
    if url:
        return url
    if environment == "test":
        return "sqlite:///./f1_test.db"
    raise RuntimeError(f"Missing environment variable {variable}")


DB_URL = get_database_url()
