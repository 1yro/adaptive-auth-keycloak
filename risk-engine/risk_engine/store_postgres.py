"""Stockage PostgreSQL de l'historique (pilote psycopg 3, pool de connexions)."""

import json

from psycopg_pool import ConnectionPool

from .model import SuccessRecord
from .store import Store


class PostgresStore(Store):
    def __init__(self, dsn, min_size=1, max_size=4):
        self._pool = ConnectionPool(dsn, min_size=min_size, max_size=max_size, timeout=5, open=True)
        self._pool.wait(timeout=30)

    def close(self):
        self._pool.close()

    def _rows(self, sql, params):
        with self._pool.connection() as connection:
            return connection.execute(sql, params).fetchall()

    def _execute(self, sql, params=()):
        with self._pool.connection() as connection:
            return connection.execute(sql, params).rowcount

    def successes(self, account_hash, since, limit=200):
        rows = self._rows(
            "SELECT occurred_at, ip_hash, country, lat, lon, browser, os FROM login_events "
            "WHERE outcome = 'success' AND account_hash = %s AND occurred_at >= %s "
            "ORDER BY occurred_at DESC LIMIT %s",
            (account_hash, since, limit),
        )
        return [SuccessRecord(*row) for row in rows]

    def count_failures(self, account_hash, since):
        return self._rows(
            "SELECT count(*) FROM login_events WHERE outcome = 'failure' AND account_hash = %s AND occurred_at > %s",
            (account_hash, since),
        )[0][0]

    def count_failed_accounts_for_ip(self, ip_hash, since):
        return self._rows(
            "SELECT count(DISTINCT account_hash) FROM login_events "
            "WHERE outcome = 'failure' AND ip_hash = %s AND occurred_at > %s AND account_hash IS NOT NULL",
            (ip_hash, since),
        )[0][0]

    def device_known(self, account_hash, device_hash):
        return bool(self._rows(
            "SELECT 1 FROM devices WHERE account_hash = %s AND device_hash = %s AND NOT revoked",
            (account_hash, device_hash),
        ))

    def record_success(self, account_hash, record: SuccessRecord, device_hash):
        with self._pool.connection() as connection:  # une seule transaction : événement et appareil
            connection.execute(
                "INSERT INTO login_events (occurred_at, outcome, account_hash, ip_hash, country, lat, lon, browser, os) "
                "VALUES (%s, 'success', %s, %s, %s, %s, %s, %s, %s)",
                (record.at, account_hash, record.ip_hash, record.country, record.lat, record.lon, record.browser, record.os),
            )
            if device_hash is not None:
                connection.execute(
                    "INSERT INTO devices (account_hash, device_hash, first_seen, last_seen) VALUES (%s, %s, %s, %s) "
                    "ON CONFLICT (account_hash, device_hash) DO UPDATE "
                    "SET last_seen = GREATEST(devices.last_seen, EXCLUDED.last_seen) WHERE NOT devices.revoked",
                    (account_hash, device_hash, record.at, record.at),
                )

    def record_failure(self, at, account_hash, ip_hash, country, browser, os):
        self._execute(
            "INSERT INTO login_events (occurred_at, outcome, account_hash, ip_hash, country, browser, os) "
            "VALUES (%s, 'failure', %s, %s, %s, %s, %s)",
            (at, account_hash, ip_hash, country, browser, os),
        )

    def record_decision(self, at, account_hash, decision):
        self._execute(
            "INSERT INTO decisions (decided_at, account_hash, level, score, cold_start, policy_version, signals) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)",
            (at, account_hash, decision.level, decision.score, decision.cold_start, decision.policy_version,
             json.dumps([signal.as_dict() for signal in decision.signals])),
        )

    def revoke_devices(self, account_hash):
        return self._execute("UPDATE devices SET revoked = true WHERE account_hash = %s AND NOT revoked", (account_hash,))

    def purge(self, before):
        with self._pool.connection() as connection:
            removed = 0
            for table, column in (("login_events", "occurred_at"), ("decisions", "decided_at"), ("devices", "last_seen")):
                removed += connection.execute(f"DELETE FROM {table} WHERE {column} < %s", (before,)).rowcount
            return removed

    def ping(self):
        try:
            return self._rows("SELECT 1", ())[0][0] == 1
        except Exception:
            return False
