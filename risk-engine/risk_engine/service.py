"""Orchestration : entrées brutes -> contexte pseudonymisé -> historique -> décision.

Toutes les entrées de ce module viennent d'un appelant authentifié (Keycloak) mais relaient des
valeurs contrôlées par un tiers (adresse, User-Agent, cookie, nom de compte saisi) : elles sont
validées, tronquées et jamais interprétées. Une valeur illisible rend le signal « indisponible ».
"""

from datetime import datetime, timedelta, timezone

from . import useragent
from .engine import evaluate
from .geo import parse_ip
from .model import Context, History, SuccessRecord


class RiskService:
    def __init__(self, store, policy, geo, reputation, pseudonymizer, clock=None):
        self.store = store
        self.policy = policy
        self.geo = geo
        self.reputation = reputation
        self.pseudonymizer = pseudonymizer
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    # -- construction du contexte
    def _context(self, username, ip, user_agent, device_token, at):
        address = parse_ip(ip)
        geo = self.geo.lookup(address)
        browser, system = useragent.parse(user_agent)
        return Context(
            at=at,
            account_hash=self.pseudonymizer.account(username) if username is not None else None,
            ip_hash=self.pseudonymizer.ip(str(address)) if address is not None else None,
            country=geo.country if geo else None,
            lat=geo.lat if geo else None,
            lon=geo.lon if geo else None,
            browser=browser,
            os=system,
            device_hash=self.pseudonymizer.device(device_token),
            reputation_listed=self.reputation.contains(address) if address is not None else None,
        )

    def _at(self, timestamp):
        if timestamp is None:
            return self._clock()
        return timestamp if timestamp.tzinfo else timestamp.replace(tzinfo=timezone.utc)

    # -- décision
    def evaluate(self, username, ip, user_agent, device_token, timestamp=None):
        at = self._at(timestamp)
        context = self._context(username, ip, user_agent, device_token, at)
        policy, store = self.policy, self.store

        successes = ()
        account_failures = None
        if context.account_hash is not None:
            since = at - timedelta(days=policy.history_days)
            successes = tuple(store.successes(context.account_hash, since))
            # Les échecs d'avant la dernière réussite sont soldés : la fenêtre repart de là.
            failure_since = at - timedelta(minutes=policy.failures_account_minutes)
            if successes and successes[0].at > failure_since:
                failure_since = successes[0].at
            account_failures = store.count_failures(context.account_hash, failure_since)

        failed_accounts = None
        if context.ip_hash is not None:
            ip_since = at - timedelta(minutes=policy.failures_ip_minutes)
            failed_accounts = store.count_failed_accounts_for_ip(context.ip_hash, ip_since)

        known = (
            context.account_hash is not None
            and context.device_hash is not None
            and store.device_known(context.account_hash, context.device_hash)
        )
        history = History(successes, account_failures, failed_accounts, known)
        decision = evaluate(context, history, policy)
        store.record_decision(at, context.account_hash, decision)
        return decision

    # -- historique
    def record_success(self, username, ip, user_agent, device_token, timestamp=None):
        """À appeler seulement après une authentification complète (second facteur compris)."""
        at = self._at(timestamp)
        context = self._context(username, ip, user_agent, device_token, at)
        if context.account_hash is None:
            raise ValueError("un succès exige un nom de compte")
        record = SuccessRecord(at, context.ip_hash, context.country, context.lat, context.lon, context.browser, context.os)
        self.store.record_success(context.account_hash, record, context.device_hash)

    def record_failure(self, username, ip, user_agent, timestamp=None):
        at = self._at(timestamp)
        context = self._context(username, ip, user_agent, None, at)
        self.store.record_failure(at, context.account_hash, context.ip_hash, context.country, context.browser, context.os)

    def revoke_devices(self, username):
        account = self.pseudonymizer.account(username)
        return 0 if account is None else self.store.revoke_devices(account)

    def purge(self):
        before = self._clock() - timedelta(days=self.policy.retention_days)
        return self.store.purge(before)
