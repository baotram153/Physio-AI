"""Procrastinate app factory (plan §2, §4).

Both the API (enqueue) and the worker (execute) build their Procrastinate
`App` here and register the shared task blueprint (`app.jobs.tasks`), so there
is exactly one task registry. The queue is Postgres-backed — no Redis — and
lives in the same database as the domain data.
"""

from procrastinate import App
from procrastinate.psycopg_connector import PsycopgConnector
from sqlalchemy.engine import make_url

from app.jobs import tasks


def procrastinate_conninfo(database_url: str) -> str:
    """`postgresql+asyncpg://…` (SQLAlchemy/asyncpg) → `postgresql://…`
    (psycopg conninfo) pointing at the same server/database."""
    url = make_url(database_url)
    if url.get_driver_name() == "asyncpg":
        url = url.set(drivername="postgresql")
    return url.render_as_string(hide_password=False)


def create_procrastinate_app(conninfo: str, *, pool_min: int = 0, pool_max: int = 2) -> App:
    """A Procrastinate app with all known tasks registered.

    `pool_min=0` keeps the pool lazy: short-lived callers (the API's enqueue
    path) only open a connection when they actually defer a job.
    """
    app = App(
        connector=PsycopgConnector(
            conninfo=conninfo,
            min_size=pool_min,
            max_size=pool_max,
        ),
    )
    app.add_tasks_from(tasks.blueprint, namespace="")
    return app
