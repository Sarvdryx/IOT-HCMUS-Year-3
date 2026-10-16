"""Block until the (external) database accepts connections, with a clear error otherwise.

Runs before migrations in entrypoint.sh, since the DB no longer starts in the same compose stack.
"""

import asyncio
import sys
import time

from sqlalchemy import text

from app.core.config import settings
from app.db.session import build_engine

TIMEOUT_SECONDS = 90


async def main() -> int:
    engine = build_engine(pooled=False)
    deadline = time.monotonic() + TIMEOUT_SECONDS
    attempt = 0
    last_error: Exception | None = None
    target = settings.SQLALCHEMY_DATABASE_URI.split("@")[-1].split("?")[0]  # host:port/db, no password
    while time.monotonic() < deadline:
        attempt += 1
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            print(f"Database reachable at {target} (ssl={settings.effective_ssl_mode})")
            await engine.dispose()
            return 0
        except Exception as exc:  # noqa: BLE001 - we want to report any connection failure
            last_error = exc
            print(f"[{attempt}] waiting for database at {target}: {type(exc).__name__}: {exc}", flush=True)
            await asyncio.sleep(min(2 * attempt, 10))
    await engine.dispose()
    print(f"ERROR: could not connect to database after {TIMEOUT_SECONDS}s: {last_error}", file=sys.stderr)
    print("Check DATABASE_URL / POSTGRES_* , DB_SSL_MODE and the database firewall.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
