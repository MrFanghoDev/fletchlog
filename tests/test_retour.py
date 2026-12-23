"""Retour ferme l'écran du dessus et ne jette jamais une saisie.

Limite : « Retour » est ici simulé par le navigateur. Le geste d'un vrai
téléphone reste à essayer à la main.
"""

from navigateur import CasNavigateur


class TestRetour(CasNavigateur):
    def _ouverts(self):
        return self.js("return ecransOuverts().map(e => e.id)")

    def _retour(self, attendu):
        self.chrome.back()
        self.attendre(f"ecransOuverts().length === {attendu}")

    def test_photo_puis_detail_puis_liste(self):
        self.creer_entree(photos=1)
        self.toucher(".carte-entree")
        self.toucher(".detail-vignette")
        self.attendre("ecransOuverts().length === 2")
        self._retour(1)
        self.assertEqual(self._ouverts(), ["detail-overlay"])
        self._retour(0)
        self.assertTrue(self.chrome.current_url.endswith("app.html"))

    def test_formulaire_modifie_demande_confirmation(self):
        self.creer_entree()
        self.toucher(".carte-entree")
        self.toucher("#detail-modifier")
        self.ecrire("champ-titre", "Pas encore enregistré")
        self.chrome.back()
        self.attendre("!document.getElementById('confirm-overlay').hidden")
        self.toucher("#confirm-annuler")
        self.assertTrue(self.visible("form-overlay"))
        self.assertEqual(
            self.js("return document.getElementById('champ-titre').value"),
            "Pas encore enregistré",
        )

    def test_echap_ferme_l_ecran(self):
        self.creer_entree()
        self.toucher(".carte-entree")
        self.attendre("ecransOuverts().length === 1")
        self.js(
            "document.dispatchEvent(new KeyboardEvent('keydown',"
            " { key: 'Escape', cancelable: true }))"
        )
        self.attendre("ecransOuverts().length === 0")
