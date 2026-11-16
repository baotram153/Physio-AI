"""Procrastinate worker entrypoint (plan §1, §2, §8).

Runs the same backend image as the API, as a Procrastinate consumer:

    python -m app.jobs.worker        # or: physio-worker (console script)
"""

import asyncio

from procrastinate import App

from app.core.config import get_settings
from app.jobs.app import create_procrastinate_app, procrastinate_conninfo


def main() -> None:
    settings = get_settings()
    app = create_procrastinate_app(
        procrastinate_conninfo(settings.database_url),
        # The worker holds a real pool: 2 idle connections, bursts to 8.
        pool_min=2,
        pool_max=8,
    )
    asyncio.run(_run(app))


async def _run(app: App) -> None:
    async with app.open_async():
        await app.run_worker_async()


if __name__ == "__main__":
    main()
