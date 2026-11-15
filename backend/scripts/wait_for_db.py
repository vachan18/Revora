"""Database readiness wait script for container startup."""

import asyncio
import logging
import os
import sys

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import check_db_connection

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("wait_for_db")


async def wait_for_database(max_retries: int = 30, delay_seconds: float = 2.0) -> bool:
    """Poll database connection until ready or timeout."""
    logger.info("Waiting for database connectivity...")
    for attempt in range(1, max_retries + 1):
        try:
            connected = await check_db_connection()
            if connected:
                logger.info(f"Database connection verified successfully on attempt {attempt}.")
                return True
        except Exception as e:
            logger.debug(f"Connection attempt {attempt} error: {e}")

        logger.info(f"Database not ready (attempt {attempt}/{max_retries}). Retrying in {delay_seconds}s...")
        await asyncio.sleep(delay_seconds)

    logger.error(f"Database connection could not be established after {max_retries} attempts.")
    return False


def main() -> None:
    max_retries = int(os.environ.get("DB_WAIT_MAX_RETRIES", "30"))
    delay = float(os.environ.get("DB_WAIT_DELAY", "2.0"))

    success = asyncio.run(wait_for_database(max_retries=max_retries, delay_seconds=delay))
    if not success:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
