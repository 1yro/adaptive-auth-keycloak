"""Démonstration commentée de l'authentification adaptative, sur la pile réelle.

Six scènes jouées contre Keycloak et le vrai moteur de risque, avec un compte jetable créé puis
supprimé. À lancer dans WSL, pile démarrée, à la racine du dépôt :

    python3 scripts/demo.py            # d'un trait
    python3 scripts/demo.py --pause    # attend la touche Entrée entre les scènes (soutenance)

Ce qui est réel : Keycloak, ses extensions, le moteur, PostgreSQL, les décisions affichées.
Ce qui est simulé : les adresses sources (en-tête X-Forwarded-For du profil de laboratoire, plages
privées : 10.10 = « France », 10.30 = « Japon », moitié haute de 10.30 = adresses « abusives »
d'une liste de laboratoire) et l'historique de la victime (quatre connexions des quatre derniers
jours, injectées dans le moteur pour ne pas attendre quatre jours).
"""

import argparse
import json
import random
import secrets
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests" / "e2e"))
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
PAUSE = False


def say(text="", indent=0):
    print(" " * indent + text, flush=True)


def scene(number, title, why):
    if PAUSE:
        input("\n[Entrée pour la scène suivante] ")
    say(f"\n=== Scène {number} : {title} ===")
    say(why)


def compose(*arguments, timeout=180):
    return subprocess.run(["docker", "compose", *arguments], cwd=ROOT, capture_output=True, text=True,
                          timeout=timeout)


def engine(path, body):
    result = compose("exec", "-T", "risk-engine", "python", "-c", ENGINE_CALL, path, json.dumps(body))
    if result.returncode:
        raise SystemExit(f"appel du moteur échoué : {result.stderr[-300:]}")
    return json.loads(result.stdout) if result.stdout.strip() else None


def address(second, first, last):
    return f"10.{second}.{random.randint(first, last)}.{random.randint(1, 250)}"


def show_decision(decision, indent=2):
    fired = [s for s in decision["signals"] if s["fired"]]
    say(f"Moteur : niveau {decision['level'].upper()}, score {decision['score']} "
        f"(heuristique additive, pas une probabilité)", indent)
    for signal in fired:
        say(f"+{signal['points']:<3} {signal['id']} {signal['name']} : {signal['reason']}", indent + 2)
    if not fired:
        say("aucun signal déclenché", indent + 2)


class Demo:
    def __init__(self):
        self.name = "demo-" + secrets.token_hex(4)
        self.password = secrets.token_urlsafe(24)
        self.secret = secrets.token_hex(10)
        self.device = "D" + secrets.token_hex(20)
        self.home = address(10, 1, 250)
        self.user_id = None
        self.now = datetime.now(timezone.utc).replace(microsecond=0)

    def create_account(self):
        base.admin_call("/users", "POST", body={
            "username": self.name, "enabled": True, "email": f"{self.name}@example.test", "emailVerified": True,
            "firstName": "Alice", "lastName": "Démo",
            "credentials": [
                {"type": "password", "value": self.password, "temporary": False},
                {"type": "otp", "userLabel": "demo", "secretData": json.dumps({"value": self.secret}),
                 "credentialData": json.dumps({"subType": "totp", "digits": 6, "period": 30,
                                               "algorithm": "HmacSHA1", "counter": 0})}]})
        self.user_id = base.admin_call(f"/users?username={self.name}&exact=true")[0]["id"]
        for days in (4, 3, 2, 1):
            engine("/v1/events", {"type": "success", "username": self.name, "ip": self.home, "user_agent": CHROME,
                                  "device_token": self.device, "timestamp": (self.now - timedelta(days=days)).isoformat()})

    def delete_account(self):
        if self.user_id:
            base.admin_call(f"/users/{self.user_id}", "DELETE")

    def decision(self, ip, agent, device=None):
        body = {"username": self.name, "ip": ip, "user_agent": agent}
        if device:
            body["device_token"] = device
        return engine("/v1/evaluate", body)

    def flow(self, ip, agent, device=None):
        flow = base.Flow(headers={"X-Forwarded-For": ip, "User-Agent": agent}, client_id=LAB)
        if device:
            flow.browser.set_cookie("ADAPTIVE_DEVICE", device)
        return flow

    @staticmethod
    def device_cookie(reply):
        found = [c for c in (reply.headers.get_all("Set-Cookie") or []) if c.startswith("ADAPTIVE_DEVICE=")]
        return found[0].split("=", 1)[1].split(";", 1)[0] if found else None

    def otp(self):
        return base.fresh_totp(self.secret.encode())

    @staticmethod
    def wrong(code):
        return str((int(code) + 3) % 10**6).zfill(6)

    # ---------------------------------------------------------------- scènes
    def scene_familiar(self):
        scene(1, "Alice chez elle", "Même appareil, même adresse, même navigateur : le contexte est familier.")
        show_decision(self.decision(self.home, CHROME, self.device))
        flow = self.flow(self.home, CHROME, self.device)
        reply = flow.password_step(self.name, self.password)
        ok = flow.code_from(reply) is not None
        say(f"Keycloak : {'accès avec le mot de passe seul, sans second facteur' if ok else 'ÉCHEC INATTENDU'}", 2)
        return ok

    def scene_new_device(self):
        scene(2, "Alice sur un nouvel appareil", "Même adresse et même navigateur, mais le cookie d'appareil est absent.")
        show_decision(self.decision(self.home, CHROME))
        flow = self.flow(self.home, CHROME)
        reply = flow.password_step(self.name, self.password)
        if 'name="otp"' not in reply.text:
            say("Keycloak : second facteur NON demandé (inattendu)", 2)
            return False
        say("Keycloak : mot de passe correct, mais un code TOTP est demandé", 2)
        wrong = flow.submit(reply, {"otp": self.wrong(self.otp())})
        say(f"Faux code : {'refusé' if flow.code_from(wrong) is None else 'ACCEPTÉ (inattendu)'}", 2)
        final = flow.submit(wrong, {"otp": self.otp()})
        token = self.device_cookie(final)
        ok = flow.code_from(final) is not None and token is not None
        say(f"Bon code : {'accès accordé, appareil mémorisé' if ok else 'ÉCHEC INATTENDU'}", 2)
        if ok:
            time.sleep(1.5)  # l'événement de succès part de façon asynchrone vers le moteur
            again = self.flow(self.home, CHROME, token)
            direct = again.code_from(again.password_step(self.name, self.password)) is not None
            say(f"Connexion suivante avec cet appareil : {'mot de passe seul' if direct else 'second facteur encore demandé'}", 2)
            ok = direct
        return ok

    def scene_stolen_password(self):
        scene(3, "Un attaquant a le mot de passe d'Alice",
              "Il se connecte de « l'autre bout du monde », avec un autre navigateur et sans cookie d'appareil.")
        far = address(30, 1, 120)
        show_decision(self.decision(far, FIREFOX))
        flow = self.flow(far, FIREFOX)
        reply = flow.password_step(self.name, self.password)
        asked = 'name="otp"' in reply.text
        say(f"Keycloak : mot de passe correct, second facteur {'demandé' if asked else 'NON demandé (inattendu)'}", 2)
        if not asked:
            return False
        guess = flow.submit(reply, {"otp": self.wrong(self.otp())})
        refused = flow.code_from(guess) is None
        say(f"L'attaquant n'a pas le téléphone d'Alice ; code deviné : {'refusé' if refused else 'ACCEPTÉ (inattendu)'}", 2)
        return refused

    def scene_stuffing(self):
        scene(4, "Bourrage d'identifiants",
              "Un attaquant essaie des mots de passe sur cinq autres comptes, puis tombe sur le bon pour Alice.")
        attacker = address(30, 1, 120)
        for index in range(5):
            self.flow(attacker, FIREFOX).password_step(f"victime-{secrets.token_hex(5)}-{index}", "x" * 20)
        deadline = time.time() + 10
        decision = self.decision(attacker, FIREFOX)
        while time.time() < deadline and not decision["signals"][6]["fired"]:
            time.sleep(0.5)
            decision = self.decision(attacker, FIREFOX)
        show_decision(decision)
        flow = self.flow(attacker, FIREFOX)
        reply = flow.password_step(self.name, self.password)
        denied = flow.code_from(reply) is None and 'name="otp"' not in reply.text
        say(f"Keycloak : {'accès REFUSÉ, même avec le bon mot de passe et sans proposer de second facteur' if denied else 'NON refusé (inattendu)'}", 2)
        return denied

    def scene_engine_down(self):
        scene(5, "Le moteur de risque tombe en panne",
              "Règle de sécurité : en cas de doute, on exige le second facteur, on n'ouvre jamais l'accès simple.")
        compose("stop", "risk-engine")
        try:
            flow = self.flow(self.home, CHROME, self.device)
            started = time.time()
            reply = flow.password_step(self.name, self.password)
            elapsed = time.time() - started
            asked = 'name="otp"' in reply.text
            say(f"Contexte pourtant familier : second facteur {'EXIGÉ' if asked else 'non demandé (inattendu)'} "
                f"(réponse en {elapsed:.2f} s)", 2)
            final = flow.submit(reply, {"otp": self.otp()}) if asked else None
            ok = asked and flow.code_from(final) is not None
            say(f"Avec le bon code : {'accès accordé' if ok else 'ÉCHEC INATTENDU'}", 2)
            return ok
        finally:
            say("Redémarrage du moteur…", 2)
            compose("unpause", "risk-engine")
            compose("start", "risk-engine")
            deadline = time.time() + 90
            while time.time() < deadline and "healthy" not in compose("ps", "risk-engine").stdout:
                time.sleep(2)
            # Précaution : à la première exécution, Keycloak est resté en repli juste après le redémarrage
            # (cause non établie, voir docs/05-TESTS/Démonstration.md) ; on lui laisse quelques secondes.
            time.sleep(3)

    def scene_stolen_cookie(self):
        scene(6, "La limite : le cookie d'appareil volé",
              "L'attaquant a le mot de passe ET le cookie d'appareil d'Alice, et utilise la même adresse.")
        show_decision(self.decision(self.home, CHROME, self.device))
        flow = self.flow(self.home, CHROME, self.device)
        reply = flow.password_step(self.name, self.password)
        passed = flow.code_from(reply) is not None
        say(f"Keycloak : {'accès accordé avec le mot de passe seul' if passed else 'refusé'}", 2)
        say("Le contexte est identique à celui d'Alice : le score ne peut pas le voir. C'est un plafond de conception,", 2)
        say("mesuré dans la campagne (scénario C4b : 75 réussies sur 75), pas un défaut de réglage.", 2)
        return passed


def main():
    global PAUSE
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pause", action="store_true", help="attend Entrée entre les scènes")
    PAUSE = parser.parse_args().pause

    say("Démonstration : authentification adaptative (Keycloak + moteur de risque).")
    say("Adresses sources simulées (profil de laboratoire) ; historique de la victime injecté ; compte jetable.")
    demo = Demo()
    results = {}
    try:
        demo.create_account()
        say(f"Compte jetable créé : {demo.name} (supprimé à la fin)")
        for key, step in (("familier", demo.scene_familiar), ("nouvel appareil", demo.scene_new_device),
                          ("mot de passe volé", demo.scene_stolen_password), ("bourrage", demo.scene_stuffing),
                          ("moteur arrêté", demo.scene_engine_down), ("cookie volé", demo.scene_stolen_cookie)):
            results[key] = step()
    finally:
        demo.delete_account()
    say("\n=== Bilan ===")
    for key, ok in results.items():
        say(f"{'conforme' if ok else 'NON CONFORME'} : {key}", 2)
    say("Compte jetable supprimé. L'historique pseudonymisé reste dans le moteur jusqu'à sa purge (90 jours).")
    return 0 if all(results.values()) and len(results) == 6 else 1


if __name__ == "__main__":
    sys.exit(main())
