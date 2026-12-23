"""Export puis import : le seul moyen de retrouver ses données."""

from navigateur import IMAGE, CasNavigateur

ARCHIVE = """const archive = async (entrees, fichiers = {}) => {
  const z = new JSZip(); z.file("entrees.json", JSON.stringify({ entrees }));
  for (const nom in fichiers) z.file(nom, fichiers[nom]);
  return z.generateAsync({ type: "blob" });
};
const base = { titre: "T", lieu: "A", date: "2026-01-01", labels: [], meteo: "pluie",
  photoIds: [], creeLe: "2026-01-01T00:00:00Z" };"""


class TestSauvegarde(CasNavigateur):
    def test_aller_retour_complet(self):
        self.creer_entree(photos=1)
        avant = self.entrees()
        self.asynchrone(
            "window.sauvegarde = (await exporterSauvegarde()).blob; await reinitialiserDonnees();"
        )
        self.assertEqual((self.entrees(), self.compter("photos")), ([], 0))
        self.asynchrone("await importerSauvegarde(window.sauvegarde);")
        self.assertEqual(self.entrees(), avant)
        self.assertGreater(
            self.asynchrone(
                "return (await obtenirPhoto((await listerEntrees())[0].photoIds[0])).size;"
            ),
            0,
        )

    def test_importer_deux_fois_ne_cree_pas_de_doublon(self):
        for _ in range(2):
            self.asynchrone(
                ARCHIVE + "await importerSauvegarde(await archive([{ ...base, id: '1' }]));"
            )
        self.assertEqual(self.compter("entrees"), 1)

    def test_entree_abimee_ecartee_sans_bloquer_les_autres(self):
        bilan = self.asynchrone(
            ARCHIVE + "return await importerSauvegarde(await archive("
            "[{ ...base, id: '1' }, { titre: 'sans identifiant' }, null]));"
        )
        self.assertEqual((bilan["importees"], bilan["invalides"]), (1, 2))
        self.asynchrone("await chargerEntrees();")
        self.assertEqual(self.js("return document.querySelectorAll('.carte-entree').length"), 1)

    def test_import_interrompu_puis_relance(self):
        importees = self.asynchrone(
            ARCHIVE + IMAGE + """const vrai = IDBObjectStore.prototype.add; let n = 0;
            IDBObjectStore.prototype.add = function (v, k) {
              const r = vrai.call(this, v, k);
              if (this.name === "entrees" && ++n === 2) this.transaction.abort();
              return r;
            };
            window.sauvegarde = await archive([{ ...base, id: "1" },
              { ...base, id: "2", photoIds: ["p2"] }], { "photos/p2.jpg": im });
            let erreur = null;
            try { await importerSauvegarde(window.sauvegarde); } catch (e) { erreur = e; }
            IDBObjectStore.prototype.add = vrai;
            return erreur && erreur.importees;"""
        )
        self.assertEqual(importees, 1)
        self.assertEqual(self.compter("photos"), 0, "photo sans entrée laissée en base")
        self.asynchrone("await importerSauvegarde(window.sauvegarde);")
        self.assertEqual((self.compter("entrees"), self.compter("photos")), (2, 1))
