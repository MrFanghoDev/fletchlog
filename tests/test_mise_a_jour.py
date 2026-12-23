"""Une nouvelle version s'installe et se signale."""

from navigateur import CasNavigateur

BANNIERE = "document.getElementById('maj-banniere')"
# L'ancien cache est supprimé juste après l'affichage de la bannière.
CACHES = """const lire = async () =>
  (await caches.keys()).filter((n) => n.startsWith("fletchlog-shell-"));
for (let n = 0; n < 50 && (await lire()).length > 1; n++) await new Promise((r) => setTimeout(r, 100));
return await lire();"""


class TestMiseAJour(CasNavigateur):
    def setUp(self):
        super().setUp()
        self.ouvrir("index.html")
        self.attendre("navigator.serviceWorker.controller")

    def test_signalee_sur_la_page_ouverte(self):
        self.site.publier("v2")
        self.asynchrone("await (await navigator.serviceWorker.ready).update();")
        self.attendre(BANNIERE)
        self.assertEqual(self.asynchrone(CACHES), ["fletchlog-shell-v2"])

    def test_signalee_apres_un_changement_de_page(self):
        # Trouvée sur l'accueil, installée une fois l'appli ouverte.
        self.site.publier("v3")
        self.js("navigator.serviceWorker.ready.then((r) => r.update())")
        self.ouvrir("app.html")
        self.attendre(BANNIERE)

    def test_pas_de_banniere_a_la_premiere_installation(self):
        self.asynchrone(
            "await (await navigator.serviceWorker.ready).unregister();"
            "for (const nom of await caches.keys()) await caches.delete(nom);"
        )
        self.ouvrir("index.html")
        self.attendre("navigator.serviceWorker.controller")
        self.assertFalse(self.js(f"return Boolean({BANNIERE})"))
