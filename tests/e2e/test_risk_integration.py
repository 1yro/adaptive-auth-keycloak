"""Phase 8 : Keycloak décide avec le VRAI moteur de risque (source « engine »).

Les adresses sources sont simulées avec X-Forwarded-For (profil de laboratoire, plages privées
du simulateur : 10.10/16 = FR, 10.20/16 = US, 10.30/16 = JP, 10.30.128/17 listé comme abusif).
Chaque test crée son propre compte (avec second facteur) et son propre historique ; tout est
supprimé ensuite. Pile démarrée requise, dans WSL (accès à docker).

    python3 tests/e2e/test_risk_integration.py -v
"""

import json
import random
import secrets
import subprocess
import sys
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_oidc as base  # noqa: E402

LAB = "adaptive-lab"
CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
FIREFOX = "Mozilla/5.0 (X11; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0"
ENGINE_CALL = (
    "import json,os,sys,urllib.request\n"
    "r=urllib.request.Request('http://127.0.0.1:8000'+sys.argv[1],data=sys.argv[2].encode(),method='POST',"
    "headers={'Authorization':'Bearer '+os.environ['RISK_SERVICE_TOKEN'],'Content-Type':'application/json'})\n"
    "print(urllib.request.urlopen(r,timeout=10).read().decode())\n"
)


def setUpModule():
    import test_adaptive_flow  # noqa: PLC0415 : importé ici pour ne pas lancer ses tests

    test_adaptive_flow.set_source("engine")  # un autre essai a pu laisser le niveau fixé


def fresh_ip(second, first, last):
    """Adresse jamais utilisée par une exécution précédente (le moteur retient les échecs 10 minutes)."""
    return f"10.{second}.{random.randint(first, last)}.{random.randint(1, 250)}"


def compose(*arguments, stdin=None, timeout=120):
    return subprocess.run(["docker", "compose", *arguments], cwd=base.ROOT, capture_output=True, text=True,
                          input=stdin, timeout=timeout)


def engine(path, body):
    """Appelle le moteur depuis son propre conteneur (il n'est pas publié sur l'hôte)."""
    result = compose("exec", "-T", "risk-engine", "python", "-c", ENGINE_CALL, path, json.dumps(body))
    if result.returncode:
        raise AssertionError(f"appel du moteur échoué : {result.stderr[-300:]}")
    return json.loads(result.stdout) if result.stdout.strip() else None


def wait_for(condition, seconds=8.0, pause=0.4):
    deadline = time.time() + seconds
    while time.time() < deadline:
        value = condition()
        if value:
            return value
        time.sleep(pause)
    return None


def keycloak_logs(since="60s"):
    return compose("logs", "--no-color", "--since", since, "keycloak").stdout.splitlines()


class Account(unittest.TestCase):
    def setUp(self):
        self.name = "r8-" + secrets.token_hex(5)
        self.password = base.secrets.token_urlsafe(24)
        self.secret = secrets.token_hex(10).encode().decode()
        base.admin_call("/users", "POST", body={
            "username": self.name, "enabled": True, "email": f"{self.name}@example.test", "emailVerified": True,
            "firstName": "Test", "lastName": "Phase8",
            "credentials": [
                {"type": "password", "value": self.password, "temporary": False},
                {"type": "otp", "userLabel": "test",
                 "secretData": json.dumps({"value": self.secret}),
                 "credentialData": json.dumps({"subType": "totp", "digits": 6, "period": 30, "algorithm": "HmacSHA1", "counter": 0})},
            ]})
        user_id = base.admin_call(f"/users?username={self.name}&exact=true")[0]["id"]
        self.addCleanup(lambda: base.admin_call(f"/users/{user_id}", "DELETE"))
        self.now = datetime.now(timezone.utc).replace(microsecond=0)
        self.device = "D" + secrets.token_hex(20)
        self.home_ip = fresh_ip(10, 1, 250)  # « France »
        self.far_ip = fresh_ip(30, 1, 120)  # « Japon », non listé

    # -- historique
    def seed(self, ip=None, agent=CHROME, device=None, extra_recent_hours=None):
        """Quatre connexions complètes, une par jour à la même heure, plus une récente facultative."""
        times = [self.now - timedelta(days=days) for days in (4, 3, 2, 1)]
        if extra_recent_hours is not None:
            times.append(self.now - timedelta(hours=extra_recent_hours))
        for moment in times:
            body = {"type": "success", "username": self.name, "ip": ip or self.home_ip, "user_agent": agent,
                    "timestamp": moment.isoformat()}
            if device:
                body["device_token"] = device
            engine("/v1/events", body)

    def decision(self, ip=None, agent=CHROME, device=None):
        body = {"username": self.name, "ip": ip or self.home_ip, "user_agent": agent}
        if device:
            body["device_token"] = device
        return engine("/v1/evaluate", body)

    # -- connexion réelle par Keycloak
    def flow(self, ip, agent, device=None):
        flow = base.Flow(headers={"X-Forwarded-For": ip, "User-Agent": agent}, client_id=LAB)
        if device:
            flow.browser.set_cookie("ADAPTIVE_DEVICE", device)
        return flow

    def password_step(self, flow, password=None):
        return flow.password_step(self.name, password or self.password)

    def finish_with_otp(self, flow, reply):
        self.assertIn('name="otp"', reply.text, "second facteur non demandé")
        return flow.submit(reply, {"otp": base.totp(self.secret.encode())})

    @staticmethod
    def device_cookie(reply):
        return [c for c in (reply.headers.get_all("Set-Cookie") or []) if c.startswith("ADAPTIVE_DEVICE=")]


class RiskLevelsWithTheRealEngine(Account):
    def test_everything_familiar_needs_only_the_password_and_keeps_the_device(self):
        self.seed(device=self.device)
        flow = self.flow(self.home_ip, CHROME, self.device)
        reply = self.password_step(flow)
        self.assertIsNotNone(flow.code_from(reply), "mot de passe seul refusé pour un contexte familier")
        cookies = self.device_cookie(reply)
        self.assertEqual(len(cookies), 1)
        self.assertTrue(cookies[0].startswith(f"ADAPTIVE_DEVICE={self.device};"), "cookie d'appareil renouvelé sans raison")

    def test_unknown_device_asks_for_a_second_factor_then_is_remembered(self):
        self.seed(device=self.device)
        flow = self.flow(self.home_ip, CHROME)
        reply = self.password_step(flow)
        self.assertIsNone(flow.code_from(reply))
        self.assertEqual(self.device_cookie(reply), [], "cookie posé avant le second facteur")

        wrong = flow.submit(reply, {"otp": str((int(base.totp(self.secret.encode())) + 3) % 10**6).zfill(6)})
        self.assertIsNone(flow.code_from(wrong))
        self.assertEqual(self.device_cookie(wrong), [])

        final = flow.submit(wrong, {"otp": base.totp(self.secret.encode())})
        self.assertIsNotNone(flow.code_from(final), "second facteur correct refusé")
        cookies = self.device_cookie(final)
        self.assertEqual(len(cookies), 1)
        token = cookies[0].split("=", 1)[1].split(";", 1)[0]

        known = wait_for(lambda: "S1" not in [s["id"] for s in self.decision(device=token)["signals"] if s["fired"]])
        self.assertTrue(known, "l'appareil n'a pas été enregistré par le moteur après la connexion")

    def test_impossible_travel_requires_the_second_factor_and_does_not_remember_the_device(self):
        self.seed(device=self.device, extra_recent_hours=1)
        # Décision attendue, relevée avant la connexion : celle-ci entrera ensuite dans l'historique.
        expected = self.decision(self.far_ip, FIREFOX)
        self.assertEqual(expected["level"], "high")
        self.assertIn("S4", [s["id"] for s in expected["signals"] if s["fired"]])

        flow = self.flow(self.far_ip, FIREFOX)
        reply = self.password_step(flow)
        self.assertIsNone(flow.code_from(reply))
        final = self.finish_with_otp(flow, reply)
        self.assertIsNotNone(flow.code_from(final))
        self.assertEqual(self.device_cookie(final), [], "appareil mémorisé à risque élevé")

    def assert_denied(self, ip):
        flow = self.flow(ip, FIREFOX)
        reply = self.password_step(flow)
        self.assertIsNone(flow.code_from(reply), "connexion acceptée depuis une adresse d'attaque")
        self.assertNotIn('name="otp"', reply.text, "un second facteur est proposé au lieu de refuser")
        self.assertEqual(self.device_cookie(reply), [])

    def test_credential_stuffing_is_denied_even_with_the_right_password(self):
        """Adresse NON listée : seul le signal S7 (échecs sur plusieurs comptes) peut bloquer."""
        self.seed(device=self.device)
        attacker_ip = fresh_ip(30, 1, 120)  # plage japonaise non listée
        for index in range(5):
            attacker = self.flow(attacker_ip, FIREFOX)
            attacker.password_step(f"victim-{secrets.token_hex(6)}-{index}", "x" * 20)
        fired = wait_for(lambda: self.decision(attacker_ip, FIREFOX)["signals"][6]["fired"], seconds=10)
        self.assertTrue(fired, "les échecs n'ont pas atteint le moteur (S7)")
        decision = self.decision(attacker_ip, FIREFOX)
        self.assertFalse(decision["signals"][7]["fired"], "adresse listée : le test ne vérifie plus S7")
        self.assertEqual(decision["level"], "critical")
        self.assert_denied(attacker_ip)

    def test_a_listed_address_is_denied_even_with_the_right_password(self):
        """Adresse listée, aucun échec préalable : seul le signal S8 peut bloquer."""
        self.seed(device=self.device)
        listed_ip = fresh_ip(30, 129, 250)  # moitié haute de la plage japonaise : listée
        decision = self.decision(listed_ip, FIREFOX)
        self.assertTrue(decision["signals"][7]["fired"])
        self.assertFalse(decision["signals"][6]["fired"])
        self.assertEqual(decision["level"], "critical")
        self.assert_denied(listed_ip)

    def test_failed_logins_are_reported_to_the_engine(self):
        self.seed(device=self.device)
        flow = self.flow(self.home_ip, CHROME, self.device)
        reply = self.password_step(flow, password="mauvais-" + secrets.token_hex(8))
        self.assertIsNone(flow.code_from(reply))
        seen = wait_for(lambda: self.decision(device=self.device)["signals"][5]["fired"])
        self.assertTrue(seen, "l'échec n'est pas arrivé jusqu'au moteur (S6)")

    def test_a_device_token_belongs_to_its_account(self):
        self.seed(device=self.device)
        other = self.name
        self.name = "r8-other-" + secrets.token_hex(4)  # un second compte, sans historique ni cet appareil
        try:
            decision = self.decision(device=self.device)
        finally:
            self.name = other
        self.assertIn("S1", [s["id"] for s in decision["signals"] if s["fired"]])


class DegradedModes(Account):
    def setUp(self):
        super().setUp()
        self.seed(device=self.device)
        self.addCleanup(self.restore_engine)

    @staticmethod
    def restore_engine():
        compose("unpause", "risk-engine")
        compose("start", "risk-engine")
        wait_for(lambda: "healthy" in compose("ps", "risk-engine").stdout, seconds=60, pause=2)

    def assert_second_factor_asked(self):
        flow = self.flow(self.home_ip, CHROME, self.device)
        started = time.time()
        reply = self.password_step(flow)
        elapsed = time.time() - started
        self.assertIsNone(flow.code_from(reply), "mot de passe seul accepté alors que le moteur est indisponible")
        self.assertIn('name="otp"', reply.text, "pas de second facteur en mode dégradé")
        final = self.finish_with_otp(flow, reply)
        self.assertIsNotNone(flow.code_from(final), "connexion impossible même avec le second facteur")
        return elapsed

    def test_engine_stopped_means_second_factor_not_open_access(self):
        compose("stop", "risk-engine")
        elapsed = self.assert_second_factor_asked()
        print(f"\n  moteur arrêté : connexion avec second facteur, mot de passe en {elapsed:.2f} s", file=sys.stderr)
        self.assertTrue(any("source=fallback" in line for line in keycloak_logs("60s")))

    def test_engine_frozen_is_cut_by_the_timeout(self):
        compose("pause", "risk-engine")
        elapsed = self.assert_second_factor_asked()
        print(f"\n  moteur figé : réponse de Keycloak en {elapsed:.2f} s (délai fixé à 500 ms)", file=sys.stderr)
        self.assertLess(elapsed, 4.0, "le délai du moteur ne coupe pas la connexion")


class AddressTrust(unittest.TestCase):
    SCRIPT = """
import http.cookiejar, re, html, sys, urllib.parse, urllib.request
class Stop(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
jar = http.cookiejar.CookieJar(http.cookiejar.DefaultCookiePolicy(secure_protocols=("https", "http")))
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), Stop)
H = {"X-Forwarded-For": "10.10.0.99"}
def call(url, data=None):
    r = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None, headers=H)
    try:
        return opener.open(r, timeout=15).read().decode()
    except urllib.error.HTTPError as e:
        return e.read().decode()
q = urllib.parse.urlencode({"response_type": "code", "client_id": "adaptive-lab", "redirect_uri": "http://localhost:3000/callback",
     "scope": "openid", "code_challenge": "x" * 43, "code_challenge_method": "S256"})
page = call("http://keycloak:8080/realms/adaptive/protocol/openid-connect/auth?" + q)
action = html.unescape(re.search(r'<form[^>]*action="([^"]+)"', page).group(1))
call(action, {"username": "spoof-test", "password": "x" * 20, "credentialId": ""})
"""

    def test_a_forged_forwarding_header_from_an_untrusted_host_is_ignored(self):
        before = len(keycloak_logs("5m"))
        result = compose("exec", "-T", "risk-engine", "python", "-", stdin=self.SCRIPT)
        self.assertEqual(result.returncode, 0, result.stderr[-300:])
        time.sleep(1.5)
        errors = [l for l in keycloak_logs("30s") if "adaptive-spike event type=LOGIN_ERROR" in l]
        self.assertTrue(errors, "aucun échec observé")
        address = errors[-1].split("ip=")[1].split()[0]
        print(f"\n  adresse retenue pour la requête falsifiée : {address}", file=sys.stderr)
        self.assertNotEqual(address, "10.10.0.99", "l'en-tête falsifié a été cru")
        self.assertTrue(address.startswith("172.29.250."), address)
        self.assertGreaterEqual(len(keycloak_logs("5m")), before)


if __name__ == "__main__":
    unittest.main()
