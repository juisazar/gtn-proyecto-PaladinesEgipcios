import os

import psycopg
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://gtn:gtn@localhost:5432/gtn",
)


def _seed_users():
    specs = (
        (
            "SEED_ADMIN_EMAIL",
            "SEED_ADMIN_PASSWORD",
            "Administrador",
            "admin",
        ),
        (
            "SEED_DOCENTE_EMAIL",
            "SEED_DOCENTE_PASSWORD",
            "Docente de prueba",
            "docente",
        ),
        (
            "SEED_ESTUDIANTE_EMAIL",
            "SEED_ESTUDIANTE_PASSWORD",
            "Estudiante de prueba",
            "estudiante",
        ),
    )

    created = 0
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            for email_var, password_var, full_name, role in specs:
                email = os.getenv(email_var, "").strip().lower()
                password = os.getenv(password_var, "")
                if not email or not password:
                    print(f"Omitido {role}: faltan {email_var} o {password_var}")
                    continue

                cur.execute(
                    "SELECT id FROM users WHERE lower(email) = lower(%s)",
                    (email,),
                )
                if cur.fetchone() is not None:
                    print(f"Ya existe: {email}")
                    continue

                cur.execute(
                    """
                    INSERT INTO users (email, full_name, role, password_hash)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        email,
                        full_name,
                        role,
                        generate_password_hash(password),
                    ),
                )
                created += 1
                print(f"Creado: {email} ({role})")

        conn.commit()

    print(f"Usuarios creados: {created}")


if __name__ == "__main__":
    _seed_users()
