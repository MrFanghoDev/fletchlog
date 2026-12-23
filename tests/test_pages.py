"""Chaque page s'ouvre, dans les deux langues, et fonctionne sans réseau."""

from navigateur import CasNavigateur

PAGES = ("index.html", "app.html", "aide.html")


class TestPages(CasNavigateur):
    def test_s_ouvrent_sans_deborder_dans_les_deux_langues(self):
        for page in PAGES:
            for langue in ("fr", "en"):
                with self.subTest(page=page, langue=langue):
                    self.ouvrir(page)
                    self.js("localStorage.setItem('fletchlog_lang', arguments[0])", langue)
                    self.ouvrir(page)
                    self.assertEqual(self.js("return document.documentElement.lang"), langue)
                    largeur, ecran = self.js(
                        "return [document.documentElement.scrollWidth, innerWidth]"
                    )
                    self.assertLessEqual(largeur, ecran)

    def test_textes_traduits_dans_les_deux_langues(self):
        fr, en = self.js(
            "return [Object.keys(TRANSLATIONS.fr).sort(), Object.keys(TRANSLATIONS.en).sort()]"
        )
        self.assertEqual(fr, en)
        for page in PAGES:
            with self.subTest(page=page):
                self.ouvrir(page)
                utilisees = self.js(
                    "return [...document.querySelectorAll('[data-i18n]')].map(e => e.dataset.i18n)"
                )
                self.assertTrue(utilisees)
                self.assertEqual(set(utilisees) - set(fr), set())

    def test_images_chargees(self):
        for page in PAGES:
            with self.subTest(page=page):
                self.ouvrir(page)
                self.assertEqual(
                    self.js(
                        "return [...document.images].filter(i => i.getAttribute('src')"
                        " && !i.hidden && i.complete && !i.naturalWidth).map(i => i.src)"
                    ),
                    [],
                )

    def test_s_ouvrent_sans_reseau(self):
        self.asynchrone("await navigator.serviceWorker.ready;")
        self.ouvrir("app.html")
        self.attendre("navigator.serviceWorker.controller")
        self.site.arreter()
        self.addCleanup(self.site.demarrer)
        for page in PAGES:
            with self.subTest(page=page):
                self.ouvrir(page)
                self.assertIn("FletchLog", self.chrome.title)
                self.assertEqual(self.js("return typeof listerEntrees"), "function")
        self.ouvrir("app.html")
        self.creer_entree("Sans réseau")
        self.assertEqual([e["titre"] for e in self.entrees()], ["Sans réseau"])
        # Le navigateur signale lui-même la vérification de mise à jour ratée.
        self.chrome.get_log("browser")
