"""Prépare le dossier publié sur GitHub Pages (voir pages.yml).

Usage : python3 outils/preparer_site.py <dossier> <version>

- Ne copie que les fichiers de web/ listés dans sw.js, plus sw.js et les
  licences.
- Donne au cache un nom propre à cette publication. Il se changeait à la
  main ; un oubli aurait privé les téléphones de la mise à jour.
- Échoue si une page utilise un fichier absent de la liste : il
  manquerait sur le site et hors ligne.
"""

import re
import shutil
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
WEB = RACINE / "web"
LICENCES = ["LICENSE", "LICENCES-TIERCES.txt"]


def main(destination: Path, version: str) -> None:
    if not re.fullmatch(r"[\w.-]+", version):
        sys.exit(f"Version inattendue : {version!r}")
    if destination.exists():
        sys.exit(f"{destination} existe déjà")

    sw = (WEB / "sw.js").read_text(encoding="utf-8")
    liste = re.search(r"FICHIERS_A_METTRE_EN_CACHE = \[(.*?)\];", sw, re.S)
    if not liste:
        sys.exit("Liste des fichiers introuvable dans sw.js")
    fichiers = [f for f in re.findall(r'"\./([^"]*)"', liste.group(1)) if f]

    oublies = set()
    for page in (f for f in fichiers if f.endswith(".html")):
        texte = (WEB / page).read_text(encoding="utf-8")
        locaux = re.findall(r'(?:src|href)="([^"#:?$]+)[^":]*"', texte)
        oublies |= {f"{page} -> {f}" for f in locaux if f not in fichiers}
    if oublies:
        sys.exit("Absents de la liste de sw.js : " + ", ".join(sorted(oublies)))

    sw, remplacements = re.subn(
        r'(const CACHE_NAME = "fletchlog-shell-)[^"]*"', rf'\g<1>{version}"', sw
    )
    if remplacements != 1:
        sys.exit("CACHE_NAME introuvable dans sw.js")

    destination.mkdir(parents=True)
    for source, noms in ((WEB, fichiers), (RACINE, LICENCES)):
        for nom in noms:
            cible = destination / nom
            cible.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / nom, cible)
    (destination / "sw.js").write_text(sw, encoding="utf-8")
    print(f"{len(fichiers) + len(LICENCES) + 1} fichiers prêts, cache {version}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(Path(sys.argv[1]), sys.argv[2])
