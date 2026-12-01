import psycopg
from flask import current_app, g
from psycopg.rows import dict_row


def get_db():
    if not hasattr(g, "db"):
        g.db = psycopg.connect(
            current_app.config["DATABASE_URL"],
            row_factory=dict_row,
            connect_timeout=3,
        )
    return g.db


def close_db(_exception=None):
    conn = getattr(g, "db", None)
    if conn is not None:
        conn.close()
        del g.db


def set_actor(conn, user_id):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT set_config('app.user_id', %s, true)",
            (str(user_id),),
        )
