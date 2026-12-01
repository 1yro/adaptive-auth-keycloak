"""Configuration par variables d'environnement. Aucune valeur secrète par défaut."""

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIN_SECRET_LENGTH = 32


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    database_url: str
    service_token: bytes
    pseudonym_key: bytes
    policy_path: Path
    geo_path: Path
    reputation_path: Path
    migrations_dir: Path

    @classmethod
    def from_env(cls, env=None):
        env = os.environ if env is None else env

        def required(name):
            value = env.get(name, "")
            if not value:
                raise ConfigError(f"variable d'environnement absente : {name}")
            return value

        def secret(name):
            value = required(name)
            if len(value.encode("utf-8")) < MIN_SECRET_LENGTH:
                # Le message ne reproduit jamais la valeur.
                raise ConfigError(f"{name} trop court (minimum {MIN_SECRET_LENGTH} octets)")
            return value.encode("utf-8")

        return cls(
            database_url=required("RISK_DATABASE_URL"),
            service_token=secret("RISK_SERVICE_TOKEN"),
            pseudonym_key=secret("RISK_PSEUDONYM_KEY"),
            policy_path=Path(env.get("RISK_POLICY_PATH", ROOT / "policy" / "default.json")),
            geo_path=Path(env.get("RISK_GEO_PATH", ROOT / "data" / "geo-lab.csv")),
            reputation_path=Path(env.get("RISK_REPUTATION_PATH", ROOT / "data" / "reputation-lab.txt")),
            migrations_dir=Path(env.get("RISK_MIGRATIONS_DIR", ROOT / "migrations")),
        )
