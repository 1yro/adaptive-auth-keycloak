"""Migrations SQL versionnées : les fichiers migrations/NNNN_nom.sql sont appliqués une seule fois,
dans l'ordre, dans une transaction protégée par un verrou (plusieurs instances peuvent démarrer).

Choix : un exécuteur de 30 lignes plutôt qu'Alembic, qui imposerait SQLAlchemy pour quatre tables.
"""

from pathlib import Path

import psycopg

LOCK_ID = 727_001


def migrate(dsn, directory):
    """Renvoie la liste des migrations appliquées pendant cet appel."""
    files = sorted(Path(directory).glob("*.sql"))
    applied_now = []
    with psycopg.connect(dsn) as connection:
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
        connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        done = {row[0] for row in connection.execute("SELECT version FROM schema_migrations").fetchall()}
        for path in files:
            if path.stem in done:
                continue
            connection.execute(path.read_text(encoding="utf-8"))
            connection.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (path.stem,))
            applied_now.append(path.stem)
    return applied_now
