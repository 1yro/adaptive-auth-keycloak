"""Phase 6 : comptes, mots de passe, sessions, jetons, second facteur.

Les comptes créés ici sont éphémères et supprimés en fin de test ; les réglages du realm modifiés
temporairement sont restaurés. Pile démarrée requise.

Usage, à la racine du dépôt :
    python3 tests/e2e/test_accounts_sessions.py -v
"""

import re
import secrets
import sys
import time
import unittest
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_oidc as base  # noqa: E402


def new_password():
    return secrets.token_urlsafe(24)


def hidden_fields(page):
    fields = {}
    for tag in re.findall(r"<input\b[^>]*>", page):
        name = re.search(r'\bname="([^"]*)"', tag)
        kind = re.search(r'\btype="([^"]*)"', tag)
        value = re.search(r'\bvalue="([^"]*)"', tag)
        if name and kind and kind.group(1) == "hidden":
            fields[name.group(1)] = base.html.unescape(value.group(1)) if value else ""
    return fields


class Accounts(unittest.TestCase):
    def make_user(self, required_actions=(), password=None, name=None):
        name = name or "t6-" + secrets.token_hex(5)
        base.admin_call("/users", "POST", body={
            "username": name, "enabled": True, "email": f"{name}@example.test", "emailVerified": True,
            "firstName": "Test", "lastName": "Phase6", "requiredActions": list(required_actions)})
        user_id = base.admin_call(f"/users?username={name}&exact=true")[0]["id"]
        self.addCleanup(lambda: base.admin_call(f"/users/{user_id}", "DELETE"))
        password = password or new_password()
        base.admin_call(f"/users/{user_id}/reset-password", "PUT",
                        body={"type": "password", "value": password, "temporary": False})
        return name, user_id, password

    def login(self, username, password, client="demo-app"):
        flow = base.Flow(client_id=client)
        return flow, flow.password_step(username, password)


class PasswordPolicy(Accounts):
    def reset(self, user_id, value):
        base.admin_call(f"/users/{user_id}/reset-password", "PUT", body={"type": "password", "value": value, "temporary": False})

    def test_realm_settings_match_the_design(self):
        realm = base.admin_call("")
        expected = {
            "accessTokenLifespan": 300, "ssoSessionIdleTimeout": 1800, "ssoSessionMaxLifespan": 36000,
            "accessCodeLifespan": 60, "revokeRefreshToken": True, "refreshTokenMaxReuse": 0,
            "bruteForceProtected": True, "permanentLockout": False, "failureFactor": 10,
            "registrationAllowed": False, "resetPasswordAllowed": False, "otpPolicyCodeReusable": False,
            "eventsEnabled": True, "sslRequired": "external",
        }
        for key, value in expected.items():
            self.assertEqual(realm[key], value, key)
        self.assertIn("length(15)", realm["passwordPolicy"])

    def test_fourteen_characters_are_refused_and_fifteen_accepted(self):
        _, user_id, _ = self.make_user()
        with self.assertRaises(base.AdminError) as refused:
            self.reset(user_id, "aB3dE6gH9jK2mN")
        self.assertEqual(refused.exception.status, 400)
        print(f"\n  message du refus : {refused.exception.body.strip()[:120]}", file=sys.stderr)
        self.reset(user_id, "aB3dE6gH9jK2mN5")

    def test_password_equal_to_the_username_is_refused(self):
        # Nom d'au moins 15 caractères : seule la règle « notUsername » peut refuser ce mot de passe.
        name, user_id, _ = self.make_user(name="t6-" + secrets.token_hex(9))
        self.assertGreaterEqual(len(name), 15)
        with self.assertRaises(base.AdminError):
            self.reset(user_id, name)

    def test_passwords_are_stored_hashed(self):
        _, user_id, password = self.make_user()
        credentials = base.admin_call(f"/users/{user_id}/credentials")
        stored = [c for c in credentials if c["type"] == "password"]
        self.assertEqual(len(stored), 1)
        text = base.json.dumps(stored[0])
        self.assertNotIn(password, text)
        algorithm = base.json.loads(stored[0]["credentialData"])["algorithm"]
        print(f"\n  algorithme de hachage : {algorithm}", file=sys.stderr)
        self.assertIn(algorithm, ("argon2", "pbkdf2-sha512", "pbkdf2-sha256"))


class Totp(Accounts):
    def enrolment_page(self, flow, reply):
        self.assertIn(reply.status, (302, 303), "pas de redirection vers l'action requise")
        page = flow.browser.request(reply.location)
        self.assertIn("totpSecret", page.text, "page d'enrôlement absente")
        return page

    def test_enrolment_requires_a_valid_code_and_then_protects_the_account(self):
        name, user_id, password = self.make_user(required_actions=["CONFIGURE_TOTP"])
        flow, reply = self.login(name, password)
        page = self.enrolment_page(flow, reply)
        fields = hidden_fields(page.text)
        secret = fields["totpSecret"].encode()
        action = base.form_action(page.text)

        wrong = flow.browser.request(action, {**fields, "totp": "000000", "userLabel": "essai", "saveTOTPBtn": ""})
        self.assertIsNone(flow.code_from(wrong), "enrôlement accepté avec un mauvais code")
        otp_credentials = [c for c in base.admin_call(f"/users/{user_id}/credentials") if c["type"] == "otp"]
        self.assertEqual(otp_credentials, [], "second facteur créé malgré un mauvais code")

        # Keycloak réaffiche le formulaire avec une erreur ; on le soumet avec le bon code.
        retry_action = base.form_action(wrong.text) or action
        retry_fields = {**fields, **hidden_fields(wrong.text)}
        done = flow.browser.request(retry_action, {**retry_fields, "totp": base.fresh_totp(secret),
                                                   "userLabel": "essai", "saveTOTPBtn": ""})
        self.assertIsNotNone(flow.code_from(done), "enrôlement refusé avec un code correct")
        otp_credentials = [c for c in base.admin_call(f"/users/{user_id}/credentials") if c["type"] == "otp"]
        self.assertEqual(len(otp_credentials), 1)

        flow2, reply2 = self.login(name, password)
        self.assertIsNone(flow2.code_from(reply2), "connexion sans second facteur après enrôlement")
        self.assertIn('name="otp"', reply2.text)
        final = flow2.submit(reply2, {"otp": base.fresh_totp(secret)})
        self.assertIsNotNone(flow2.code_from(final), "TOTP enrôlé refusé à la connexion")


class Sessions(Accounts):
    @classmethod
    def setUpClass(cls):
        cls.discovery = base.Browser().request(f"{base.REALM_URL}/.well-known/openid-configuration").json
        realm = base.admin_call("")
        cls.saved = {key: realm[key] for key in ("accessTokenLifespan", "accessCodeLifespan")}

    @classmethod
    def tearDownClass(cls):
        base.admin_call("", "PUT", body=cls.saved)

    def tokens_for(self, username, password):
        flow, reply = self.login(username, password)
        code = flow.code_from(reply)
        self.assertIsNotNone(code, "pas de code")
        answer = base.exchange(flow, code["code"])
        self.assertEqual(answer.status, 200, answer.text)
        return answer.json

    def introspect(self, token):
        return base.token_request_to(f"{base.REALM_URL}/protocol/openid-connect/token/introspect", {"token": token}).json

    def test_token_response_carries_the_configured_lifetimes(self):
        name, _, password = self.make_user()
        tokens = self.tokens_for(name, password)
        self.assertLessEqual(tokens["expires_in"], 300)
        self.assertLessEqual(tokens["refresh_expires_in"], 1800)
        self.assertTrue(self.introspect(tokens["access_token"])["active"])

    def test_access_token_expires(self):
        name, _, password = self.make_user()
        base.admin_call("", "PUT", body={"accessTokenLifespan": 3})
        tokens = self.tokens_for(name, password)
        self.assertLessEqual(tokens["expires_in"], 3)
        self.assertTrue(self.introspect(tokens["access_token"])["active"])
        time.sleep(4.5)
        self.assertFalse(self.introspect(tokens["access_token"])["active"], "jeton d'accès encore actif après expiration")
        userinfo = base.Browser().request(self.discovery["userinfo_endpoint"], headers={"Authorization": "Bearer " + tokens["access_token"]})
        self.assertEqual(userinfo.status, 401)

    def test_authorization_code_expires(self):
        name, _, password = self.make_user()
        base.admin_call("", "PUT", body={"accessCodeLifespan": 3})
        flow, reply = self.login(name, password)
        code = flow.code_from(reply)["code"]
        time.sleep(4.5)
        self.assertEqual(base.exchange(flow, code).status, 400, "code d'autorisation accepté après expiration")

    def test_admin_logout_kills_the_refresh_token(self):
        name, user_id, password = self.make_user()
        tokens = self.tokens_for(name, password)
        base.admin_call(f"/users/{user_id}/logout", "POST")
        reply = base.token_request({"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"]})
        self.assertEqual(reply.status, 400, "refresh token valable après fermeture des sessions")
        print(f"\n  jeton d'accès après fermeture des sessions : active={self.introspect(tokens['access_token'])['active']}", file=sys.stderr)

    def test_user_logout_kills_the_refresh_token(self):
        name, _, password = self.make_user()
        tokens = self.tokens_for(name, password)
        logout = base.Browser().request(
            self.discovery["end_session_endpoint"] + "?" + urllib.parse.urlencode(
                {"id_token_hint": tokens["id_token"], "client_id": base.CLIENT, "post_logout_redirect_uri": "http://localhost:3000/"}))
        self.assertIn(logout.status, (200, 302, 303))
        reply = base.token_request({"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"]})
        self.assertEqual(reply.status, 400, "refresh token valable après déconnexion")

    def test_a_disabled_account_loses_its_sessions_and_cannot_log_in(self):
        name, user_id, password = self.make_user()
        tokens = self.tokens_for(name, password)
        base.admin_call(f"/users/{user_id}", "PUT", body={"enabled": False})
        self.assertEqual(base.token_request({"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"]}).status, 400)
        flow, reply = self.login(name, password)
        self.assertIsNone(flow.code_from(reply))


class Cookies(Accounts):
    def test_forged_session_code_is_rejected(self):
        name, _, password = self.make_user()
        flow = base.Flow()
        action = base.form_action(flow.authorize().text)
        tampered = re.sub(r"session_code=[^&]+", "session_code=forged", action)
        forged = flow.browser.request(tampered, {"username": name, "password": password, "credentialId": ""})
        self.assertIsNone(flow.code_from(forged), "session_code falsifié accepté")

    def test_session_cookies_are_httponly_and_form_actions_are_single_use(self):
        name, _, password = self.make_user()
        flow = base.Flow()
        page = flow.authorize()
        cookies = list(page.headers.get_all("Set-Cookie") or [])
        action = base.form_action(page.text)
        data = {"username": name, "password": password, "credentialId": ""}

        final = flow.browser.request(action, data)
        self.assertIsNotNone(flow.code_from(final), "connexion légitime refusée")
        cookies += list(final.headers.get_all("Set-Cookie") or [])
        names = {c.split("=", 1)[0]: c for c in cookies}
        print(f"\n  cookies posés : {sorted(names)}", file=sys.stderr)
        for essential in ("AUTH_SESSION_ID", "KEYCLOAK_IDENTITY"):
            self.assertIn(essential, names)
            self.assertIn("HttpOnly", names[essential], f"{essential} lisible par JavaScript")

        replay = flow.browser.request(action, data)
        self.assertIsNone(flow.code_from(replay), "formulaire rejoué : second code délivré")


if __name__ == "__main__":
    unittest.main()
