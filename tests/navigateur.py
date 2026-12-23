"""Outils communs : prépare le vrai site, le sert et ouvre un vrai Chrome.

Les tests portent sur le résultat de outils/preparer_site.py, donc sur ce
que les téléphones reçoivent, pas sur les fichiers du dépôt.
"""

import atexit
import functools
import http.server
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By

RACINE = Path(__file__).resolve().parent.parent

# Fabrique une vraie image JPEG dans la page : `im`.
IMAGE = """const c = document.createElement("canvas"); c.width = c.height = 300;
c.getContext("2d").fillRect(0, 0, 99, 99);
const im = await new Promise((r) => c.toBlob(r, "image/jpeg"));"""


class _Requete(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


class Site:
    """Le site publié, servi en local. `arreter()` simule la perte du réseau."""

    def __init__(self):
        self._temporaire = tempfile.TemporaryDirectory()
        self.dossier = Path(self._temporaire.name) / "site"
        subprocess.run(
            [sys.executable, RACINE / "outils" / "preparer_site.py", self.dossier, "essai"],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        self.port = 0
        self.serveur = None
        self.demarrer()

    def demarrer(self):
        requete = functools.partial(_Requete, directory=str(self.dossier))
        self.serveur = http.server.ThreadingHTTPServer(("127.0.0.1", self.port), requete)
        self.port = self.serveur.server_address[1]
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()

    def arreter(self):
        if self.serveur:
            self.serveur.shutdown()
            self.serveur.server_close()
            self.serveur = None

    def publier(self, version):
        """Met en ligne une nouvelle version (seul le nom du cache change)."""
        sw = self.dossier / "sw.js"
        texte = re.sub(r"fletchlog-shell-[\w.-]+\"", f'fletchlog-shell-{version}"', sw.read_text("utf-8"))
        sw.write_text(texte, "utf-8")

    def fermer(self):
        self.arreter()
        self._temporaire.cleanup()


def _ouvrir_chrome():
    options = Options()
    for argument in (
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--disable-dev-shm-usage",
        "--window-size=412,900",
        "--lang=fr",
        # Aucun accès à Internet : pas de tuiles demandées à OpenStreetMap.
        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
    ):
        options.add_argument(argument)
    options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    # Facultatif : pour un Chromium que Selenium ne trouve pas seul.
    if os.environ.get("CHROME_BIN"):
        options.binary_location = os.environ["CHROME_BIN"]
    pilote = os.environ.get("CHROMEDRIVER")
    service = Service(pilote) if pilote else Service()
    navigateur = webdriver.Chrome(service=service, options=options)
    navigateur.set_script_timeout(20)
    navigateur.set_page_load_timeout(20)
    # Position fixe : sinon Chrome la demande à un service de Google.
    navigateur.execute_cdp_cmd(
        "Emulation.setGeolocationOverride", {"latitude": 48.4, "longitude": 2.7, "accuracy": 10}
    )
    navigateur.execute_cdp_cmd("Browser.grantPermissions", {"permissions": ["geolocation"]})
    return navigateur


_partage = {}


def _commun():
    """Un seul site et un seul Chrome pour toute la suite."""
    if not _partage:
        _partage["site"] = Site()
        atexit.register(_partage["site"].fermer)
        _partage["chrome"] = _ouvrir_chrome()
        atexit.register(_partage["chrome"].quit)
    return _partage["site"], _partage["chrome"]


class CasNavigateur(unittest.TestCase):
    page = "app.html"

    def setUp(self):
        self.site, self.chrome = _commun()
        self.chrome.get_log("browser")  # oublie les messages du test précédent
        self.ouvrir("aide.html")
        self.asynchrone("await reinitialiserDonnees(); localStorage.clear();")
        self.ouvrir(self.page)
        self.addCleanup(self._sans_erreur_de_script)

    def _sans_erreur_de_script(self):
        erreurs = [
            ligne["message"]
            for ligne in self.chrome.get_log("browser")
            if ligne["level"] == "SEVERE"
            and "tile.openstreetmap.org" not in ligne["message"]
            # Icône interrompue par un changement de page ; leur présence
            # est vérifiée dans test_publication.py.
            and "icon from the Manifest" not in ligne["message"]
        ]
        self.assertEqual(erreurs, [], "erreurs dans la console")

    def ouvrir(self, page):
        self.chrome.get(f"http://127.0.0.1:{self.site.port}/{page}")

    def js(self, code, *args):
        return self.chrome.execute_script(code, *args)

    def asynchrone(self, code):
        resultat = self.chrome.execute_async_script(
            "const fin = arguments[arguments.length - 1];"
            f"(async () => {{ {code} }})().then((v) => fin([v]), (e) => fin(String(e)));"
        )
        if isinstance(resultat, str):
            self.fail(f"erreur dans la page : {resultat}")
        return resultat[0]

    def attendre(self, condition, delai=10):
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            if self.js(f"return Boolean({condition})"):
                return
            time.sleep(0.05)
        self.fail(f"jamais vrai en {delai} s : {condition}")

    def toucher(self, selecteur):
        self.chrome.find_element(By.CSS_SELECTOR, selecteur).click()

    def ecrire(self, identifiant, texte):
        champ = self.chrome.find_element(By.ID, identifiant)
        champ.clear()
        champ.send_keys(texte)

    def visible(self, identifiant):
        return self.js("return !document.getElementById(arguments[0]).hidden", identifiant)

    def enregistrer(self):
        self.toucher("#form-entree [type=submit]")
        self.attendre("document.getElementById('form-overlay').hidden")

    def entrees(self):
        return self.asynchrone("return await listerEntrees();")

    def compter(self, magasin):
        return self.asynchrone(
            "const db = await _ouvrirDB(); return await new Promise((r) => {"
            f"const q = db.transaction('{magasin}').objectStore('{magasin}').count();"
            "q.onsuccess = () => r(q.result); });"
        )

    def creer_entree(self, titre="Entraînement", photos=0):
        """Ajoute une entrée directement en base, puis rafraîchit la liste."""
        self.asynchrone(
            IMAGE + f"const photoIds = []; for (let i = 0; i < {photos}; i++)"
            " photoIds.push(await enregistrerPhoto(im));"
            f"await ajouterEntree({{ titre: '{titre}', lieu: 'Club', lat: 48, lon: 2,"
            " date: '2026-01-02', labels: [], meteo: 'aucune', photoIds });"
            "await chargerEntrees();"
        )
