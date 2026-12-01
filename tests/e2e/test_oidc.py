"""Tests de bout en bout du realm « adaptive » : flux Authorization Code + PKCE et protections.

Un « navigateur » minimal (cookies, sans redirection automatique) joue le rôle de l'utilisateur
et du client confidentiel `demo-app`. Pile démarrée requise, comptes synthétiques uniquement.

Usage, à la racine du dépôt (bibliothèque standard seulement) :
    python3 tests/e2e/test_oidc.py -v
"""

import base64
import hashlib
import hmac
import html
import http.cookiejar
import json
import re
import secrets
import struct
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REALM = "adaptive"
CLIENT = "demo-app"
REDIRECT = "http://localhost:3000/callback"
GENERIC_ERROR = "Invalid username or password"


def load_env():
    values = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        name, separator, value = line.partition("=")
        if separator and not line.lstrip().startswith("#"):
            values[name.strip()] = value
    return values


ENV = load_env()
BASE = f"http://127.0.0.1:{ENV.get('KEYCLOAK_PORT', '8080')}"
REALM_URL = f"{BASE}/realms/{REALM}"


# ---------------------------------------------------------------- Outils


class Response:
    def __init__(self, status, headers, body):
        self.status, self.headers, self.body = status, headers, body

    @property
    def text(self):
        return self.body.decode("utf-8", "replace")

    @property
    def json(self):
        return json.loads(self.body)

    @property
    def location(self):
        return self.headers.get("Location")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Browser:
    """Cookies conservés, redirections jamais suivies automatiquement."""

    def __init__(self):
        # Keycloak pose des cookies « Secure » même sur http://127.0.0.1, que les navigateurs
        # acceptent pour localhost ; le client Python doit donc les renvoyer en http.
        policy = http.cookiejar.DefaultCookiePolicy(secure_protocols=("https", "wss", "http"))
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar(policy)), NoRedirect
        )

    def set_cookie(self, name, value, domain="127.0.0.1", path=f"/realms/{REALM}/"):
        """Dépose un cookie comme le ferait le navigateur de l'utilisateur."""
        jar = next(h for h in self.opener.handlers if isinstance(h, urllib.request.HTTPCookieProcessor)).cookiejar
        jar.set_cookie(http.cookiejar.Cookie(
            0, name, value, None, False, domain, True, False, path, True, True, None, False, None, None, {}))

    def request(self, url, data=None, headers=None):
        body = urllib.parse.urlencode(data).encode() if data is not None else None
        request = urllib.request.Request(url, data=body, headers=headers or {})
        try:
            with self.opener.open(request, timeout=20) as reply:
                return Response(reply.status, reply.headers, reply.read())
        except urllib.error.HTTPError as error:
            with error:
                return Response(error.code, error.headers, error.read())


def b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def b64url_decode(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def pkce_pair():
    verifier = b64url(secrets.token_bytes(48))
    return verifier, b64url(hashlib.sha256(verifier.encode()).digest())


def totp(secret, at=None, step=30, digits=6):
    counter = int((at if at is not None else time.time()) // step)
    mac = hmac.new(secret, struct.pack(">Q", counter), "sha1").digest()
    offset = mac[-1] & 0x0F
    value = struct.unpack(">I", mac[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10**digits).zfill(digits)


STEP_FILE = Path(tempfile.gettempdir()) / "adaptive-e2e-totp-step"


def fresh_totp(secret):
    """Code TOTP d'un pas de temps jamais utilisé, y compris par les exécutions précédentes.

    Keycloak refuse un code déjà vu ; le dernier pas utilisé est donc mémorisé dans un fichier
    temporaire, et on n'emploie que des pas strictement plus récents (pas courant ou suivant,
    le look-around du realm étant de 1). Si les deux sont pris, on attend la fenêtre suivante.
    """
    while True:
        now = time.time()
        step = int(now // 30)
        try:
            last = int(STEP_FILE.read_text())
        except (OSError, ValueError):
            last = -1
        for candidate in (step, step + 1):
            if candidate > last:
                STEP_FILE.write_text(str(candidate))
                return totp(secret, candidate * 30)
        time.sleep(30 - now % 30 + 1)


def visible_text(page):
    """Texte affiché, sans scripts ni attributs (qui contiennent des jetons propres à la session)."""
    page = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.DOTALL)
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    text = re.sub(r"[A-Za-z0-9_\-=&?/.:%+]{25,}", " ", text)  # jetons et URL propres à la session
    return re.sub(r"\s+", " ", text).strip()


SHA256_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")


def verify_rs256(token, jwks):
    header_b64, payload_b64, signature_b64 = token.split(".")
    header = json.loads(b64url_decode(header_b64))
    if header["alg"] != "RS256":
        return False
    key = next(k for k in jwks["keys"] if k["kid"] == header["kid"])
    modulus = int.from_bytes(b64url_decode(key["n"]), "big")
    exponent = int.from_bytes(b64url_decode(key["e"]), "big")
    size = (modulus.bit_length() + 7) // 8
    signature = int.from_bytes(b64url_decode(signature_b64), "big")
    encoded = pow(signature, exponent, modulus).to_bytes(size, "big")
    digest = hashlib.sha256(f"{header_b64}.{payload_b64}".encode()).digest()
    padding = b"\x00\x01" + b"\xff" * (size - len(SHA256_PREFIX) - len(digest) - 3) + b"\x00"
    return encoded == padding + SHA256_PREFIX + digest


def claims(token):
    return json.loads(b64url_decode(token.split(".")[1]))


def form_action(page):
    match = re.search(r'<form[^>]*\baction="([^"]+)"', page)
    return html.unescape(match.group(1)) if match else None


def query_of(url):
    return dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))


class Flow:
    """Un parcours d'autorisation pour un utilisateur donné."""

    def __init__(self, headers=None, **overrides):
        """`headers` : en-têtes de chaque requête (X-Forwarded-For, User-Agent...)."""
        self.headers = headers or {}
        self.browser = Browser()
        self.verifier, challenge = pkce_pair()
        self.state, self.nonce = secrets.token_urlsafe(16), secrets.token_urlsafe(16)
        self.params = {
            "response_type": "code",
            "client_id": CLIENT,
            "redirect_uri": REDIRECT,
            "scope": "openid",
            "state": self.state,
            "nonce": self.nonce,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        self.params.update(overrides)
        self.params = {k: v for k, v in self.params.items() if v is not None}

    def authorize(self):
        return self.browser.request(
            f"{REALM_URL}/protocol/openid-connect/auth?" + urllib.parse.urlencode(self.params), headers=self.headers)

    def submit(self, page, data):
        return self.browser.request(form_action(page.text), data, headers=self.headers)

    def password_step(self, username, password):
        page = self.authorize()
        assert page.status == 200 and "kc-form-login" in page.text, f"page de connexion absente ({page.status})"
        return self.submit(page, {"username": username, "password": password, "credentialId": ""})

    def code_from(self, response):
        """Paramètres de la redirection vers le client s'ils contiennent un code, sinon None
        (une redirection portant une erreur n'est pas un succès)."""
        if response.status in (301, 302, 303) and response.location and response.location.startswith(REDIRECT):
            params = query_of(response.location)
            return params if "code" in params else None
        return None


def token_request_to(url, data):
    """Appel authentifié du client confidentiel demo-app (jeton, introspection...)."""
    body = {"client_id": CLIENT, "client_secret": ENV["DEMO_CLIENT_SECRET"], **data}
    return Browser().request(url, body)


def token_request(data):
    return token_request_to(f"{REALM_URL}/protocol/openid-connect/token", data)


def exchange(flow, code, verifier="auto"):
    data = {"grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT}
    if verifier == "auto":
        data["code_verifier"] = flow.verifier
    elif verifier is not None:
        data["code_verifier"] = verifier
    return token_request(data)


def login(username, password_key, otp=None):
    """Connexion complète ; renvoie (flow, paramètres de redirection) ou (flow, None)."""
    flow = Flow()
    reply = flow.password_step(username, ENV[password_key])
    if otp is not None and "name=\"otp\"" in reply.text:
        reply = flow.submit(reply, {"otp": otp})
    return flow, flow.code_from(reply)


class AdminError(Exception):
    def __init__(self, status, body):
        super().__init__(f"administration : HTTP {status} {body[:200]}")
        self.status, self.body = status, body


def admin_call(path, method="GET", token=None, body=None):
    """API d'administration du realm. `body` est envoyé en JSON ; une erreur HTTP lève AdminError."""
    headers = {"Authorization": f"Bearer {token or admin_token()}"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(f"{BASE}/admin/realms/{REALM}{path}", data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=20) as reply:
            raw = reply.read()
    except urllib.error.HTTPError as error:
        with error:
            raise AdminError(error.code, error.read().decode("utf-8", "replace")) from None
    return json.loads(raw) if raw else None


def clear_lockouts(*usernames):
    """Lève un éventuel verrouillage : deux échecs en moins d'une seconde bloquent un compte 60 s."""
    token = admin_token()
    for name in usernames:
        users = admin_call(f"/users?username={name}&exact=true", token=token)
        admin_call(f"/attack-detection/brute-force/users/{users[0]['id']}", method="DELETE", token=token)


def admin_token():
    reply = Browser().request(
        f"{BASE}/realms/master/protocol/openid-connect/token",
        {
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": ENV["KEYCLOAK_ADMIN_USERNAME"],
            "password": ENV["KEYCLOAK_ADMIN_PASSWORD"],
        },
    )
    return reply.json["access_token"]


# ---------------------------------------------------------------- Tests


class OidcFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.discovery = Browser().request(f"{REALM_URL}/.well-known/openid-configuration").json
        cls.jwks = Browser().request(cls.discovery["jwks_uri"]).json
        cls.alice_secret = ENV["ALICE_TOTP_SECRET"].encode()

    def setUp(self):
        clear_lockouts("alice", "bob")

    def test_discovery(self):
        self.assertEqual(self.discovery["issuer"], REALM_URL)
        self.assertIn("S256", self.discovery["code_challenge_methods_supported"])

    def test_code_flow_with_pkce_for_password_only_user(self):
        flow, result = login("bob", "BOB_PASSWORD")
        self.assertIsNotNone(result, "aucun code reçu")
        self.assertEqual(result["state"], flow.state, "state non restitué")
        reply = exchange(flow, result["code"])
        self.assertEqual(reply.status, 200, reply.text)
        tokens = reply.json
        self.assertTrue(verify_rs256(tokens["id_token"], self.jwks), "signature de l'ID Token invalide")
        identity = claims(tokens["id_token"])
        self.assertEqual(identity["iss"], REALM_URL)
        self.assertIn(CLIENT, [identity["aud"]] if isinstance(identity["aud"], str) else identity["aud"])
        self.assertEqual(identity["azp"], CLIENT)
        self.assertEqual(identity["nonce"], flow.nonce)
        self.assertEqual(identity["preferred_username"], "bob")
        self.assertGreater(identity["exp"], time.time())
        self.assertLessEqual(tokens["expires_in"], 300)
        self.assertTrue(verify_rs256(tokens["access_token"], self.jwks))

    def test_second_factor_required_for_enrolled_user(self):
        flow = Flow()
        reply = flow.password_step("alice", ENV["ALICE_PASSWORD"])
        self.assertIsNone(flow.code_from(reply), "code délivré sans second facteur")
        self.assertIn('name="otp"', reply.text)

    def test_wrong_otp_is_refused_and_right_otp_accepted(self):
        flow = Flow()
        reply = flow.password_step("alice", ENV["ALICE_PASSWORD"])
        good = fresh_totp(self.alice_secret)
        wrong = str((int(good) + 1) % 10**6).zfill(6)
        refused = flow.submit(reply, {"otp": wrong})
        self.assertIsNone(flow.code_from(refused))
        accepted = flow.submit(refused, {"otp": good})
        self.assertIsNotNone(flow.code_from(accepted), "TOTP correct refusé (secret ou horloge ?)")

    def test_totp_code_cannot_be_replayed(self):
        code = fresh_totp(self.alice_secret)
        flow, first = login("alice", "ALICE_PASSWORD", code)
        self.assertIsNotNone(first, "première connexion refusée")
        _, second = login("alice", "ALICE_PASSWORD", code)
        self.assertIsNone(second, "le même code TOTP a ouvert une seconde session")

    def test_pkce_is_enforced(self):
        flow, result = login("bob", "BOB_PASSWORD")
        self.assertEqual(exchange(flow, result["code"], verifier=None).status, 400, "échange sans code_verifier accepté")
        flow, result = login("bob", "BOB_PASSWORD")
        self.assertEqual(exchange(flow, result["code"], verifier=pkce_pair()[0]).status, 400, "mauvais code_verifier accepté")

    def test_authorization_request_without_pkce_or_with_plain_is_refused(self):
        for overrides in ({"code_challenge": None, "code_challenge_method": None}, {"code_challenge_method": "plain"}):
            flow = Flow(**overrides)
            page = flow.authorize()
            self.assertFalse(
                page.status == 200 and "kc-form-login" in page.text,
                f"requête acceptée avec {overrides}",
            )

    def test_redirect_uri_must_match_exactly(self):
        for evil in ("http://localhost:3000/callback/../evil", "http://evil.example/callback", "http://localhost:3000/"):
            page = Flow(redirect_uri=evil).authorize()
            self.assertFalse(page.location and page.location.startswith(evil), f"redirection vers {evil}")
            self.assertNotIn("kc-form-login", page.text, f"formulaire servi pour {evil}")

    def test_authorization_code_is_single_use(self):
        flow, result = login("bob", "BOB_PASSWORD")
        self.assertEqual(exchange(flow, result["code"]).status, 200)
        self.assertEqual(exchange(flow, result["code"]).status, 400, "le code a servi deux fois")

    def test_password_grant_is_disabled(self):
        reply = token_request({"grant_type": "password", "username": "bob", "password": ENV["BOB_PASSWORD"]})
        self.assertIn(reply.status, (400, 401, 403))
        self.assertNotIn("access_token", reply.text)

    def test_refresh_token_rotation(self):
        flow, result = login("bob", "BOB_PASSWORD")
        tokens = exchange(flow, result["code"]).json
        first = token_request({"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"]})
        self.assertEqual(first.status, 200, first.text)
        self.assertNotEqual(first.json["refresh_token"], tokens["refresh_token"], "pas de rotation")
        replay = token_request({"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"]})
        self.assertEqual(replay.status, 400, "ancien refresh token rejoué avec succès")

    def test_errors_do_not_reveal_whether_the_account_exists(self):
        messages = []
        for username in ("nobody-here", "bob"):
            flow = Flow()
            reply = flow.password_step(username, "x" * 20)
            self.assertIsNone(flow.code_from(reply))
            self.assertIn(GENERIC_ERROR, reply.text)
            messages.append(visible_text(reply.text))
            time.sleep(1.2)
        self.assertEqual(messages[0], messages[1], "les pages d'erreur diffèrent")


class BruteForce(unittest.TestCase):
    """Verrouillage temporaire de carol ; levé en fin de test pour pouvoir rejouer."""

    def setUp(self):
        self.token = admin_token()
        self.carol = admin_call("/users?username=carol&exact=true", token=self.token)[0]["id"]

    def tearDown(self):
        self.admin(f"/attack-detection/brute-force/users/{self.carol}", method="DELETE")

    def admin(self, path, method="GET"):
        return admin_call(path, method, self.token)

    def test_repeated_failures_lock_the_account_without_telling_the_attacker(self):
        locked_at = None
        for attempt in range(1, 16):
            flow = Flow()
            reply = flow.password_step("carol", f"mauvais-{attempt}-{secrets.token_hex(4)}")
            self.assertIsNone(flow.code_from(reply))
            self.assertIn(GENERIC_ERROR, reply.text)
            status = self.admin(f"/attack-detection/brute-force/users/{self.carol}")
            if status.get("disabled") and locked_at is None:
                locked_at = attempt
                break
        self.assertIsNotNone(locked_at, "aucun verrouillage après 15 échecs")
        print(f"\n  verrouillage constaté à l'échec n°{locked_at}", file=sys.stderr)

        flow = Flow()
        reply = flow.password_step("carol", ENV["CAROL_PASSWORD"])
        self.assertIsNone(flow.code_from(reply), "le bon mot de passe ouvre un compte verrouillé")
        self.assertIn(GENERIC_ERROR, reply.text, "le verrouillage est révélé à l'utilisateur")


if __name__ == "__main__":
    unittest.main()
