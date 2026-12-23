// Touche Retour (Android) et touche Échap -- issue #29.
//
// Les écrans d'app.html (détail, formulaire, photo...) sont des calques
// d'une même page : Retour quittait donc l'appli au lieu de fermer
// l'écran ouvert. Chaque calque ouvert a maintenant SA propre étape dans
// l'historique, posée au moment où il s'ouvre.
//
// Chrome ignore les étapes ajoutées sans geste de l'utilisateur (un
// Retour les saute et quitte l'appli) : elles sont donc posées à
// l'ouverture, jamais remises après un Retour tant qu'il en reste. Le
// formulaire en réserve plusieurs, car il peut refuser de se fermer
// (saisie en cours) et doit survivre à des Retours répétés.
//
// Rien à appeler ailleurs : l'attribut `hidden` des calques est observé.
// Un nouveau calque doit seulement être ajouté à ECRANS.

// Du plus haut au plus bas (même ordre que les z-index d'app.html).
const ECRANS = [
  { id: "confirm-overlay", fermer: () => document.getElementById("confirm-annuler").click() },
  { id: "souvenir-overlay", fermer: () => fermerSouvenir() },
  { id: "lightbox-overlay", fermer: () => fermerLightbox() },
  { id: "picker-overlay", fermer: () => fermerPickerPosition() },
  { id: "form-overlay", fermer: () => abandonnerFormulaire(), etapes: 3 },
  { id: "detail-overlay", fermer: () => fermerDetail() },
];

let retourProgramme = false; // history.go() lancé par nous, popstate attendu
let etapesConnues = 0; // pour distinguer Retour de Suivant

function ecransOuverts() {
  return ECRANS.filter((e) => !document.getElementById(e.id).hidden);
}

function etapesHistorique() {
  return (history.state && history.state.ecrans) || 0;
}

// Aligne l'historique sur les calques ouverts (ouverture, fermeture par
// un bouton, passage du détail au formulaire...).
function alignerHistorique() {
  if (retourProgramme) return;
  const voulues = ecransOuverts().reduce((total, e) => total + (e.etapes || 1), 0);
  const etapes = etapesHistorique();
  for (let n = etapes + 1; n <= voulues; n++) history.pushState({ ecrans: n }, "");
  etapesConnues = etapesHistorique();
  if (voulues < etapes) {
    retourProgramme = true;
    history.go(voulues - etapes);
  }
}

window.addEventListener("popstate", () => {
  if (retourProgramme) {
    retourProgramme = false;
    alignerHistorique();
    return;
  }
  const estRetour = etapesHistorique() < etapesConnues;
  etapesConnues = etapesHistorique();
  const [dessus] = ecransOuverts();
  if (estRetour && dessus) {
    dessus.fermer();
    observateurEcrans.takeRecords();
    // Il reste des étapes pour ce qui est encore ouvert : ne rien
    // ajouter maintenant (pas de geste, voir en tête de fichier).
    if (ecransOuverts().length && etapesConnues > 0) return;
  }
  alignerHistorique();
});

document.addEventListener("keydown", (evenement) => {
  if (evenement.key !== "Escape" || evenement.isComposing) return;
  const [dessus] = ecransOuverts();
  if (!dessus) return;
  evenement.preventDefault();
  dessus.fermer();
});

const observateurEcrans = new MutationObserver(alignerHistorique);
ECRANS.forEach((e) => observateurEcrans.observe(document.getElementById(e.id), { attributes: true, attributeFilter: ["hidden"] }));
alignerHistorique(); // page rechargée avec un calque ouvert : étapes en trop
