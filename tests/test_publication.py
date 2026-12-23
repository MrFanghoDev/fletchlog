"""Contenu du site publié (outils/preparer_site.py), sans navigateur."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


class TestPublication(unittest.TestCase):
    def setUp(self):
        temporaire = tempfile.TemporaryDirectory()
        self.addCleanup(temporaire.cleanup)
        self.depot = Path(temporaire.name) / "depot"
        self.site = Path(temporaire.name) / "site"
        shutil.copytree(RACINE, self.depot, ignore=shutil.ignore_patterns(".*", "__pycache__"))

    def preparer(self, version="v1.2.3"):
        return subprocess.run(
            [sys.executable, self.depot / "outils" / "preparer_site.py", self.site, version],
            capture_output=True,
            text=True,
        )

    def test_publie_l_appli_et_les_licences_seulement(self):
        self.assertEqual(self.preparer().returncode, 0)
        presents = {f.name for f in self.site.rglob("*")}
        for nom in ("index.html", "app.html", "aide.html", "LICENSE", "LICENCES-TIERCES.txt"):
            self.assertIn(nom, presents)
        for nom in ("CLAUDE.md", "README.md", "tests", "outils"):
            self.assertNotIn(nom, presents)
        for icone in json.loads((self.site / "manifest.json").read_text("utf-8"))["icons"]:
            self.assertTrue((self.site / icone["src"]).is_file(), icone["src"])
        self.assertIn('"fletchlog-shell-v1.2.3"', (self.site / "sw.js").read_text("utf-8"))

    def test_refuse_un_fichier_oublie_dans_sw_js(self):
        page = next(self.depot.rglob("app.html"))
        page.write_text(
            page.read_text("utf-8").replace("</body>", '<script src="oubli.js"></script></body>'),
            "utf-8",
        )
        resultat = self.preparer()
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("oubli.js", resultat.stderr)
        self.assertFalse(self.site.exists())


if __name__ == "__main__":
    unittest.main()
