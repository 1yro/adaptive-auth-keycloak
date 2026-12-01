"""Point d'entrée : uvicorn risk_engine.main:app"""

import logging
import sys

from .api import create_app
from .geo import GeoTable
from .migrate import migrate
from .policy import PolicyError, load_policy
from .pseudonym import Pseudonymizer
from .reputation import ReputationList
from .service import RiskService
from .settings import ConfigError, Settings
from .store_postgres import PostgresStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def build_app():
    try:
        settings = Settings.from_env()
        policy = load_policy(settings.policy_path)
    except (ConfigError, PolicyError) as error:
        sys.exit(f"configuration invalide : {error}")

    applied = migrate(settings.database_url, settings.migrations_dir)
    logging.getLogger("risk").info("migrations appliquées : %s", ", ".join(applied) or "aucune")

    service = RiskService(
        PostgresStore(settings.database_url),
        policy,
        GeoTable.from_csv(settings.geo_path),
        ReputationList.from_file(settings.reputation_path),
        Pseudonymizer(settings.pseudonym_key),
    )
    return create_app(service, settings.service_token)


app = build_app()
