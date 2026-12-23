/* Export/import d'une sauvegarde complète (issue #5) -- seul filet de
 * sécurité prévu pour ce projet (pas de synchro serveur, voir
 * CLAUDE.md). Archive .zip (JSZip, vendoré -- voir jszip.min.js et le
 * principe de dépendances dans le CLAUDE.md global) contenant
 * entrees.json (métadonnées de toutes les entrées) + un fichier par
 * photo sous photos/<photoId>.jpg -- pas de base64, ça gonflerait
 * l'archive d'environ un tiers pour rien. Depuis la note vocale
 * (retour utilisateur, 2026-08-29), un fichier par note sous
 * audios/<audioId>.webm (ou .m4a/.ogg), même principe.
 *
 * Comportement à l'import décidé en écrivant ce ticket : un id déjà
 * présent est ignoré, jamais écrasé ni dupliqué -- réimporter deux
 * fois la même sauvegarde doit être sans effet la seconde fois (voir
 * storage.js::restaurerEntree, qui
 * porte cette garantie au niveau de la base plutôt qu'ici).
 *
 * Export du résultat d'un filtrage (retour utilisateur, 2026-08-29) --
 * même archive, juste réduite à un sous-ensemble d'entrées passé par
 * l'appelant (voir exporterSauvegarde(entrees) et le bouton dédié dans
 * la barre de filtres, app.js) plutôt qu'un format distinct : ce
 * sous-ensemble reste réimportable tel quel par importerSauvegarde(),
 * aucune raison de maintenir deux formats.
 */

function _nomFichierExport(suffixe) {
  return `fletchlog-export${suffixe ? "-" + suffixe : ""}-${new Date().toISOString().slice(0, 10)}.zip`;
}

// `entrees` optionnel -- toutes les entrées du carnet si omis (export
// complet, comportement historique), ou un sous-ensemble déjà filtré
// fourni par l'appelant (voir le commentaire en tête de fichier).
function exporterSauvegarde(entrees) {
  return (entrees ? Promise.resolve(entrees) : listerEntrees()).then((entrees) => {
    const zip = new JSZip();
    zip.file(
      "entrees.json",
      JSON.stringify({ version: 1, exporteLe: new Date().toISOString(), entrees }, null, 2)
    );

    const idsPhotos = [...new Set(entrees.flatMap((e) => e.photoIds || []))];
    const idsAudios = [...new Set(entrees.map((e) => e.audioId).filter(Boolean))];
    let manquants = 0;
    return Promise.all([
      ...idsPhotos.map((id) =>
        obtenirPhoto(id).then((blob) => {
          if (blob) zip.file(`photos/${id}.jpg`, blob);
          else manquants += 1;
        })
      ),
      ...idsAudios.map((id) =>
        obtenirAudio(id).then(async (blob) => {
          if (blob) zip.file(`audios/${id}.${EXTENSIONS_AUDIO[await _typeAudio(blob)]}`, blob);
          else manquants += 1;
        })
      ),
    ])
      .then(() => zip.generateAsync({ type: "blob" }))
      .then((blob) => ({ blob, manquants }));
  });
}

// Formats produits par MediaRecorder selon le navigateur (Safari
// enregistre en mp4). Reconnus à leurs premiers octets plutôt qu'au nom
// du fichier : les anciens exports nommaient tout ".webm" (issue #28).
const EXTENSIONS_AUDIO = { "audio/webm": "webm", "audio/mp4": "m4a", "audio/ogg": "ogg" };

async function _typeAudio(blob) {
  const debut = String.fromCharCode(...new Uint8Array(await blob.slice(0, 12).arrayBuffer()));
  if (debut.slice(4, 8) === "ftyp") return "audio/mp4";
  if (debut.startsWith("OggS")) return "audio/ogg";
  return "audio/webm";
}

function _telechargerBlob(blob, nomFichier) {
  const url = URL.createObjectURL(blob);
  const lien = document.createElement("a");
  lien.href = url;
  lien.download = nomFichier;
  document.body.appendChild(lien);
  lien.click();
  document.body.removeChild(lien);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function _partageAnnule(erreur) {
  return !!erreur && erreur.name === "AbortError";
}

// Date du dernier export réussi (issue #18 -- rappel périodique tant
// que le stockage PWA n'est pas garanti fiable indéfiniment, surtout
// pertinent sur Safari/iOS, voir CLAUDE.md). Jamais appelée après un
// partage annulé : aucune sauvegarde n'existe alors (issue #28).
function _marquerExportReussi() {
  localStorage.setItem("fletchlog_dernier_export", new Date().toISOString());
}

// `estBackupComplet` (retour utilisateur, 2026-08-29) -- un export du
// résultat d'un filtrage n'est PAS une sauvegarde complète du carnet :
// le marquer comme tel ferait taire à tort le rappel périodique
// (issue #18), qui suppose que "dernier export" veut dire "tout le
// carnet est sauvegardé". `suffixeNomFichier` distingue aussi le nom
// du fichier ("fletchlog-export-filtre-...zip") pour ne pas laisser
// croire à une sauvegarde complète en le regardant après coup.
// Résout false si l'utilisateur a annulé le partage, true sinon.
function livrerExport(blob, { estBackupComplet = true, suffixeNomFichier } = {}) {
  const nomFichier = _nomFichierExport(suffixeNomFichier);
  const marquer = () => {
    if (estBackupComplet) _marquerExportReussi();
  };
  // Partage natif Android si possible (voir CLAUDE.md) -- repli sur un
  // lien de téléchargement classique sinon, ou si le partage échoue. Une
  // annulation est un choix : ni téléchargement, ni marquage (issue #28).
  if (window.File && navigator.canShare) {
    const fichier = new File([blob], nomFichier, { type: "application/zip" });
    if (navigator.canShare({ files: [fichier] })) {
      return navigator
        .share({ files: [fichier], title: nomFichier })
        .catch((erreur) => {
          if (_partageAnnule(erreur)) return false;
          _telechargerBlob(blob, nomFichier);
        })
        .then((resultat) => {
          if (resultat === false) return false;
          marquer();
          return true;
        });
    }
  }
  _telechargerBlob(blob, nomFichier);
  marquer();
  return Promise.resolve(true);
}

// Met une entrée d'une archive au même format qu'une entrée saisie dans
// l'appli (issue #28) : un fichier abîmé ou modifié à la main ne doit pas
// introduire de donnée que l'affichage ne sait pas traiter. Renvoie null
// si elle est inutilisable (pas d'id ou de lieu).
function _normaliserEntreeImportee(brute) {
  if (!brute || typeof brute !== "object") return null;
  const texte = (v) => (typeof v === "string" || typeof v === "number" ? String(v).trim() : "");
  const estId = (v) => typeof v === "string" && v !== "";
  const lieu = texte(brute.lieu);
  if (!estId(brute.id) || !lieu) return null;

  const { photoId, ...entree } = brute;
  // Repli sur l'ancien champ photoId : une sauvegarde exportée avant #12
  // n'a que ça.
  const photoIds = Array.isArray(brute.photoIds) ? brute.photoIds : [photoId];
  const positionValide =
    Number.isFinite(brute.lat) && Number.isFinite(brute.lon) && Math.abs(brute.lat) <= 90 && Math.abs(brute.lon) <= 180;
  const labels = Array.isArray(brute.labels) ? brute.labels.map(texte) : texte(brute.labels);
  return {
    ...entree,
    titre: texte(brute.titre), // vide pour les entrées d'avant #11, géré à l'affichage
    lieu,
    cible: texte(brute.cible),
    discipline: texte(brute.discipline),
    distance: texte(brute.distance),
    commentaire: texte(brute.commentaire),
    labels: _normaliserLabels(labels),
    meteo: METEO_OPTIONS.includes(brute.meteo) ? brute.meteo : "aucune",
    // Date illisible : laissée vide plutôt qu'inventée, elle sera
    // demandée à la prochaine modification.
    date: /^\d{4}-\d{2}-\d{2}$/.test(brute.date) ? brute.date : "",
    lat: positionValide ? brute.lat : null,
    lon: positionValide ? brute.lon : null,
    photoIds: photoIds.filter(estId).slice(0, 6),
    audioId: estId(brute.audioId) ? brute.audioId : null,
    creeLe: texte(brute.creeLe) || new Date().toISOString(),
  };
}

// Résout { importees, ignorees, invalides, manquants } -- `manquants` :
// photos ou notes vocales citées par une entrée importée mais absentes
// de l'archive. Si l'écriture échoue en route, l'erreur porte
// `importees` : ce qui précède est bien enregistré, relancer l'import
// reprend le reste.
async function importerSauvegarde(fichier) {
  const zip = await JSZip.loadAsync(fichier);
  const entreesJson = zip.file("entrees.json");
  if (!entreesJson) throw new Error("Archive invalide -- entrees.json introuvable.");
  const { entrees } = JSON.parse(await entreesJson.async("string")) || {};
  if (!Array.isArray(entrees)) throw new Error("Archive invalide -- liste d'entrées absente.");

  const bilan = { importees: 0, ignorees: 0, invalides: 0, manquants: 0 };
  for (const brute of entrees) {
    const entree = _normaliserEntreeImportee(brute);
    if (!entree) {
      bilan.invalides += 1;
      continue;
    }

    const photos = [];
    let manquants = 0;
    for (const id of entree.photoIds) {
      const photo = zip.file(`photos/${id}.jpg`);
      if (photo) photos.push({ id, blob: new Blob([await photo.async("blob")], { type: "image/jpeg" }) });
      else manquants += 1;
    }
    let audio = null;
    if (entree.audioId) {
      const son = Object.values(EXTENSIONS_AUDIO)
        .map((extension) => zip.file(`audios/${entree.audioId}.${extension}`))
        .find(Boolean);
      if (son) {
        const contenu = await son.async("blob");
        audio = { id: entree.audioId, blob: new Blob([contenu], { type: await _typeAudio(contenu) }) };
      } else manquants += 1;
    }

    try {
      if (await restaurerEntree(entree, photos, audio)) {
        bilan.importees += 1;
        bilan.manquants += manquants;
      } else bilan.ignorees += 1;
    } catch (erreur) {
      const interruption = new Error(`Import interrompu : ${erreur?.message || erreur}`);
      interruption.importees = bilan.importees;
      throw interruption;
    }
  }
  return bilan;
}
