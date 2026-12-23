"""Ajouter, modifier, supprimer une entrée, sans jamais perdre de photo."""

from navigateur import IMAGE, CasNavigateur


class TestEntrees(CasNavigateur):
    def _ouvrir_modification(self):
        self.toucher(".carte-entree")
        self.attendre("!document.getElementById('detail-overlay').hidden")
        self.toucher("#detail-modifier")
        self.attendre("!document.getElementById('form-overlay').hidden")

    def _ajouter_photo(self):
        self.asynchrone(
            IMAGE + "await ajouterPhotoFormulaire(new File([im], 'n.jpg', { type: 'image/jpeg' }));"
        )

    def test_ajouter_modifier_supprimer(self):
        self.toucher("#fab-add")
        self.ecrire("champ-titre", "Soir")
        self.ecrire("champ-lieu", "Club")
        self.enregistrer()
        self.attendre("document.querySelectorAll('.carte-entree').length === 1")

        self._ouvrir_modification()
        self.ecrire("champ-titre", "Matin")
        self.enregistrer()
        self.attendre("document.querySelector('.carte-entree').textContent.includes('Matin')")
        self.assertEqual([e["titre"] for e in self.entrees()], ["Matin"])

        if not self.visible("detail-overlay"):
            self.toucher(".carte-entree")
        self.toucher("#detail-supprimer")
        self.toucher("#confirm-valider")
        self.attendre("document.querySelectorAll('.carte-entree').length === 0")
        self.assertEqual(self.entrees(), [])

    def test_double_appui_n_enregistre_qu_une_fois(self):
        self.toucher("#fab-add")
        self.ecrire("champ-titre", "Double")
        self.ecrire("champ-lieu", "Club")
        self._ajouter_photo()
        self.js(
            "const b = document.querySelector('#form-entree [type=submit]'); b.click(); b.click();"
        )
        self.attendre("document.querySelectorAll('.carte-entree').length > 0")
        self.assertEqual((self.compter("entrees"), self.compter("photos")), (1, 1))

    def test_modifier_sans_toucher_aux_photos_les_garde(self):
        self.creer_entree(photos=2)
        self._ouvrir_modification()
        self.ecrire("champ-titre", "Autre titre")
        self.enregistrer()
        self.assertEqual(len(self.entrees()[0]["photoIds"]), 2)
        self.assertEqual(self.compter("photos"), 2)

    def test_retirer_et_ajouter_une_photo(self):
        self.creer_entree(photos=2)
        avant = self.entrees()[0]["photoIds"]
        self._ouvrir_modification()
        self.js("retirerPhotoFormulaire(0)")
        self._ajouter_photo()
        self.enregistrer()
        apres = self.entrees()[0]["photoIds"]
        self.assertNotIn(avant[0], apres)
        self.assertIn(avant[1], apres)
        self.assertEqual((len(apres), self.compter("photos")), (2, 2))

    def test_enregistrement_refuse_ne_perd_aucune_photo(self):
        self.creer_entree(photos=2)
        avant = self.entrees()
        self._ouvrir_modification()
        self.js("retirerPhotoFormulaire(0)")
        self._ajouter_photo()
        self.js("window.modifierEntree = () => Promise.reject(new Error('plein'))")
        self.toucher("#form-entree [type=submit]")
        self.attendre("!document.querySelector('#form-entree [type=submit]').disabled")
        self.assertEqual((self.entrees(), self.compter("photos")), (avant, 2))
        self.assertTrue(self.visible("form-overlay"), "la saisie doit rester à l'écran")
        self.chrome.get_log("browser")  # l'échec provoqué ci-dessus est signalé

    def test_photo_en_grand(self):
        self.creer_entree(photos=2)
        self.toucher(".carte-entree")
        self.toucher(".detail-vignette")
        self.attendre("document.getElementById('lightbox-img-courant').naturalWidth === 300")
        self.js("lightboxSuivante()")
        self.attendre("lightboxIndex === 1")
