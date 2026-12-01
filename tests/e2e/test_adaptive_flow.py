"""Prototype du flux adaptatif : le niveau de risque décide des contrôles.

Le niveau est fixé par la configuration de l'étape d'évaluation (le moteur de risque viendra plus
tard). Prérequis : pile démarrée, `python3 keycloak/provision_flows.py` exécuté.

Usage, à la racine du dépôt :
    python3 tests/e2e/test_adaptive_flow.py -v
"""

import re
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_oidc as base  # noqa: E402

LAB = "adaptive-lab"


def level_config():
    """Identifiant de la configuration de l'étape d'évaluation, dans le flux adaptive-forms."""
    token = base.admin_token()
    executions = base.admin_call("/authentication/flows/adaptive-forms/executions", token=token)
    execution = next(e for e in executions if e.get("providerId") == "adaptive-risk-evaluate")
    return token, execution["authenticationConfig"]


def set_level(value):
    token, config_id = level_config()
    config = base.admin_call(f"/authentication/config/{config_id}", token=token)
    config["config"]["level"] = value
    config["config"]["source"] = "fixed"  # ces essais testent le flux, pas le moteur
    request = base.urllib.request.Request(
        f"{base.BASE}/admin/realms/{base.REALM}/authentication/config/{config_id}",
        data=base.json.dumps(config).encode(),
        method="PUT",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    base.urllib.request.urlopen(request, timeout=20).close()


def set_source(source):
    """« engine » : le moteur de risque décide ; « fixed » : niveau de la configuration."""
    token, config_id = level_config()
    config = base.admin_call(f"/authentication/config/{config_id}", token=token)
    config["config"]["source"] = source
    request = base.urllib.request.Request(
        f"{base.BASE}/admin/realms/{base.REALM}/authentication/config/{config_id}",
        data=base.json.dumps(config).encode(),
        method="PUT",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    base.urllib.request.urlopen(request, timeout=20).close()


def tearDownModule():
    set_source("engine")  # état normal du flux : le moteur décide


def password_step(username, password_key):
    flow = base.Flow(client_id=LAB)
    reply = flow.password_step(username, base.ENV[password_key])
    return flow, reply


def device_cookie(reply):
    return [c for c in (reply.headers.get_all("Set-Cookie") or []) if c.startswith("ADAPTIVE_DEVICE=")]


class AdaptiveFlow(unittest.TestCase):
    def setUp(self):
        base.clear_lockouts("alice", "bob")

    def tearDown(self):
        set_level("high")

    def login_with_otp(self, username, password_key):
        flow, reply = password_step(username, password_key)
        self.assertIn('name="otp"', reply.text, "second facteur non demandé")
        self.assertEqual(device_cookie(reply), [], "cookie d'appareil posé avant la fin de l'authentification")
        final = flow.submit(reply, {"otp": base.fresh_totp(ENV_SECRET)})
        return flow, final

    # -- faible : aucun contrôle supplémentaire
    def test_low_risk_needs_only_the_password(self):
        set_level("low")
        for username, key in (("alice", "ALICE_PASSWORD"), ("bob", "BOB_PASSWORD")):
            flow, reply = password_step(username, key)
            self.assertIsNotNone(flow.code_from(reply), f"{username} : code non délivré à risque faible")
            cookies = device_cookie(reply)
            self.assertEqual(len(cookies), 1, "cookie d'appareil absent")
            self.assertIn("HttpOnly", cookies[0])
            self.assertIn("SameSite=Lax", cookies[0])

    # -- modéré et élevé : second facteur obligatoire
    def test_moderate_and_high_risk_require_the_second_factor(self):
        for level in ("moderate", "high"):
            set_level(level)
            flow, final = self.login_with_otp("alice", "ALICE_PASSWORD")
            self.assertIsNotNone(flow.code_from(final), f"{level} : TOTP correct refusé")
            if level == "moderate":
                self.assertEqual(len(device_cookie(final)), 1, "moderate : appareil non mémorisé après le second facteur")
            else:  # ADR-004 : à risque élevé, le second facteur est exigé mais l'appareil n'est pas mémorisé
                self.assertEqual(device_cookie(final), [], "high : appareil mémorisé alors qu'il ne doit pas l'être")

    def test_wrong_second_factor_gives_no_code_and_no_cookie(self):
        set_level("moderate")
        flow, reply = password_step("alice", "ALICE_PASSWORD")
        wrong = str((int(base.totp(ENV_SECRET)) + 7) % 10**6).zfill(6)
        refused = flow.submit(reply, {"otp": wrong})
        self.assertIsNone(flow.code_from(refused))
        self.assertEqual(device_cookie(refused), [])

    def test_account_without_second_factor_is_refused_not_enrolled(self):
        for level in ("moderate", "high"):
            set_level(level)
            flow, reply = password_step("bob", "BOB_PASSWORD")
            self.assertIsNone(flow.code_from(reply), f"{level} : code délivré sans second facteur")
            self.assertEqual(device_cookie(reply), [])
            page = base.visible_text(reply.text).lower()
            for forbidden in ("mobile authenticator setup", "scan barcode", "unable to scan", "secret key"):
                self.assertNotIn(forbidden, page, f"{level} : enrôlement proposé en pleine connexion ({forbidden})")

    # -- critique : refus même avec le bon mot de passe
    def test_critical_risk_is_refused_even_with_the_right_password(self):
        set_level("critical")
        for username, key in (("alice", "ALICE_PASSWORD"), ("bob", "BOB_PASSWORD")):
            flow, reply = password_step(username, key)
            self.assertIsNone(flow.code_from(reply), f"{username} : code délivré à risque critique")
            self.assertNotIn('name="otp"', reply.text, "un second facteur est proposé au lieu de refuser")
            self.assertEqual(device_cookie(reply), [])

    # -- dégradation sûre : niveau illisible => traité comme élevé
    def test_unreadable_level_fails_safe(self):
        set_level("banana")
        flow, reply = password_step("bob", "BOB_PASSWORD")
        self.assertIsNone(flow.code_from(reply), "niveau invalide traité comme faible")
        flow, final = self.login_with_otp("alice", "ALICE_PASSWORD")
        self.assertIsNotNone(flow.code_from(final))


@unittest.skipUnless(shutil.which("docker"), "docker indisponible : événements non vérifiables")
class ObservedEvents(unittest.TestCase):
    """Ce que le Event Listener voit réellement (points « à vérifier » de la phase 5)."""

    def logs(self, since):
        result = subprocess.run(
            ["docker", "compose", "logs", "--no-color", "--since", since, "keycloak"],
            cwd=base.ROOT, capture_output=True, text=True, timeout=60,
        )
        return [line for line in result.stdout.splitlines() if "adaptive-spike" in line]

    def test_wrong_password_emits_login_error_with_a_client_address(self):
        marker = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 1))
        flow = base.Flow(client_id=LAB)
        flow.password_step("bob", "mauvais-" + base.secrets.token_hex(6))
        time.sleep(1.5)
        lines = [l for l in self.logs(marker) if "type=LOGIN_ERROR" in l]
        self.assertTrue(lines, "aucun événement LOGIN_ERROR observé après un mauvais mot de passe")
        address = re.search(r"ip=(\S+)", lines[-1]).group(1)
        print(f"\n  LOGIN_ERROR observé ; adresse vue par Keycloak : {address}", file=sys.stderr)
        self.assertRegex(address, r"^\d+\.\d+\.\d+\.\d+$")
        base.clear_lockouts("bob")

    def test_evaluation_step_reads_context(self):
        marker = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 1))
        set_level("low")
        flow, reply = password_step("bob", "BOB_PASSWORD")
        self.assertIsNotNone(flow.code_from(reply))
        time.sleep(1.5)
        lines = [l for l in self.logs(marker) if "adaptive-spike evaluate" in l]
        self.assertTrue(lines, "l'étape d'évaluation n'a rien journalisé")
        self.assertRegex(lines[-1], r"ip=\d+\.\d+\.\d+\.\d+ userAgentLength=\d+ level=LOW")
        set_level("high")


ENV_SECRET = base.ENV["ALICE_TOTP_SECRET"].encode()

if __name__ == "__main__":
    unittest.main()
