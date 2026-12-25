# CoralPick

[![Checks](https://github.com/AoHaneX/coralpick/actions/workflows/checks.yml/badge.svg)](https://github.com/AoHaneX/coralpick/actions/workflows/checks.yml)

Pipette de couleurs à l'écran pour Windows 10 et 11 (64 bits), de la suite ReefKit. Mascotte : Cory, le corail à la pipette.

Lancez la pipette avec **Prélever à l'écran** ou **Ctrl + Alt + P** depuis n'importe quelle application : la
fenêtre se masque, une mire avec loupe et code HEX suit le curseur, un clic valide le pixel et copie son code
`#RRGGBB` (ou `rgb(R, V, B)`, au choix dans les paramètres). Le clic n'atteint pas l'application du dessous. **Échap** annule sans toucher au presse-papiers.

## Installer CoralPick

Version autonome (Windows 10 version 2004 ou plus récent, et Windows 11, 64 bits, sans Python) : télécharger depuis les
releases du dépôt `CoralPick-vX.Y.Z-setup.exe` (installeur) ou `CoralPick-vX.Y.Z-win64.zip` (portable). Détails, données
utilisateur et construction : [`docs/distribution-windows.md`](docs/distribution-windows.md).

## Fonctions

- Une seule couleur active, synchronisée entre le carré saturation/luminosité, la barre de teinte, l'aplat, le champ
  HEX (six chiffres avec ou sans `#`) et les champs R, V, B (0 à 255). Une saisie incomplète laisse l'aperçu sur la
  dernière valeur valide.
- **Copier HEX** (`#1BC5EB`) et **Copier RVB** (`rgb(27, 197, 235)`) : le bouton affiche « HEX copié » ou
  « RVB copié » un instant. Le presse-papiers n'est modifié que par ces boutons et par la validation de la pipette
  (si la copie automatique est active) ; choisir une couleur dans une case ne copie jamais rien.
- Trois onglets de même taille sous le sélecteur, de dix cases chacun :
  - **Palette** : dix favoris persistants. « + » enregistre la couleur active, un clic sur une case pleine la
    charge et affiche sa croix. Au clavier : Tab, Espace ou Entrée, puis **Suppr** pour vider la case.
  - **Historique** : les dix dernières couleurs prélevées à la pipette, la plus récente d'abord (une couleur déjà
    présente remonte en tête). Un clic la sélectionne sans créer d'entrée ; **Vider** efface l'historique.
  - **Harmonies** de la couleur active, recalculées à chaque changement : complémentaire, deux analogues (±30°),
    deux triadiques (±120°), deux complémentaires divisées (±150°) à luminosité et saturation constantes, puis
    trois variations monochromes (plus foncée, plus claire, désaturée). Un gris (sans teinte) donne sa
    luminosité inversée et une échelle de gris. Les doublons, même approchés, sont retirés. Le survol donne le
    HEX et le type d'harmonie ; un clic sélectionne la couleur et garde la série affichée pour comparer, puis
    « Copier » ou « + » de l'onglet Palette s'en servent. Rien n'est enregistré automatiquement.
- Palettes nommées, en tête de l'onglet Palette : la **disquette** enregistre les dix cases sous un nom (un nom déjà pris
  remplace sa palette après confirmation) ; la liste **Palette** recharge une palette, la renomme ou la supprime
  (les couleurs affichées restent). Modifier les cases ne change pas la palette enregistrée : son nom prend un
  « * » jusqu'au prochain clic sur la disquette, et recharger une palette demande confirmation.
- Épingle de la barre de titre pour garder la fenêtre au premier plan (désactivée au premier lancement), et bouton **Réduire**
  pour la mettre dans la barre des tâches.
- Par défaut, le × et Alt + F4 masquent la fenêtre (Échap aussi) : CoralPick reste dans la zone de notification (**Ouvrir CoralPick**,
  **Quitter**), comme ReefKit et Claminder. **Quitter** arrête le processus et libère le raccourci. Un second
  lancement réaffiche la fenêtre de l'instance déjà ouverte.

### Paramètres (engrenage)

| Réglage | Défaut | Détail |
| --- | --- | --- |
| Raccourci de la pipette | Ctrl + Alt + P | Doit contenir Ctrl, Alt ou Win. Enregistré par `RegisterHotKey` ; s'il est déjà pris, l'erreur s'affiche et l'ancien est conservé. **Réinitialiser** revient au défaut. Un appui maintenu n'ouvre qu'une pipette. |
| Lancer au démarrage de Windows | décoché | Valeur `CoralPick` dans `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, chemin cité, option `--background` : démarrage dans la zone de notification. Décocher retire la valeur. |
| Afficher la loupe | coché | Sans loupe, la mire n'affiche que le HEX et son aplat. |
| Enregistrer l'historique des prélèvements | coché | Décoché, les prélèvements ne s'ajoutent plus à l'onglet Historique (les couleurs déjà présentes restent jusqu'à **Vider**). |
| Copier automatiquement après prélèvement | coché, HEX | Chaque pixel validé à la pipette, par le bouton ou le raccourci global, est copié en HEX ou en RVB. Décoché, le prélèvement change seulement la couleur active. |
| Garder dans la zone de notification à la fermeture | coché | Décoché, le × et Alt + F4 quittent CoralPick (comme **Quitter**). Échap masque toujours la fenêtre. Sans zone de notification, la fermeture quitte toujours. |

### Assistants IA

Avec [ReefKit Tools](https://github.com/AoHaneX/ReefKit-Tools) 1.0.0 ou plus, un assistant IA peut lire et enregistrer
vos palettes, extraire les couleurs d'une image, vérifier un contraste et exporter un thème : « Analyse cette
illustration et enregistre ses dix couleurs principales sous le nom Illustration marine ». Tout reste sur le PC. Les
changements s'affichent dans la fenêtre ouverte ; remplacer une palette demande votre accord ; ouvrez CoralPick au
moins une fois avant.

### Données

Seuls les préférences, la couleur active, les favoris, les palettes et l'historique (dix codes HEX) sont enregistrés, dans
`%LOCALAPPDATA%\BlueShrimp\CoralPick\settings.json` (un fichier illisible est mis de côté en
`settings.invalid.json` et les valeurs par défaut sont reprises). Les pixels restent en mémoire pendant la pipette,
qui ne capture l'écran qu'entre son ouverture et sa fermeture. Pas de télémétrie, pas de lecture du presse-papiers,
pas d'appel réseau (le seul canal est un tube nommé local, utilisé par un second lancement et par `--api`).

## Démarrage depuis les sources (PowerShell)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,audit,build]" -c requirements-tested.txt
.\.venv\Scripts\python.exe -m coralpick
```

Option `--background` : démarrer dans la zone de notification. `--self-test rapport.txt` : vérifier une
installation (ressources, Qt, réglages) puis quitter.

## Tests et contrôles

```powershell
powershell -NoProfile -File scripts\check.ps1
```

```powershell
powershell -NoProfile -File scripts\security.ps1
```

`check.ps1` lance Ruff, la vérification du formatage, mypy et pytest (Qt hors écran ; les tests n'écrivent ni dans
les préférences réelles ni dans la clé `Run`). `security.ps1` lance `pip check`, Bandit, puis pip-audit sur les
dépendances distribuées (PySide6-Essentials, shiboken6, PyInstaller) et sur tout l'environnement.

Recette réelle de la pipette sur les écrans du poste (déplace la souris et clique ; ne pas y toucher pendant ~1 min) :

```powershell
.\.venv\Scripts\python.exe scripts\recette_pipette.py
```

## Build Windows

```powershell
powershell -NoProfile -File scripts\build_windows.ps1
```

Produit dans `release\`, selon la convention de release ReefKit (voir [`docs/distribution-windows.md`](docs/distribution-windows.md)) :
`CoralPick-vX.Y.Z-win64.zip` (portable, `CoralPick.exe` à la racine), `CoralPick-vX.Y.Z-setup.exe` (Inno Setup 6,
utilisateur courant, sans droits d'administrateur), `SHA256SUMS.txt` et `release-notes.md`. Le script lance
l'autotest depuis l'archive extraite dans un dossier avec espaces et accents, sans Python dans le `PATH`, puis
`packaging\reefkit_release.py smoke`. Option `-Tag vX.Y.Z` pour une release, `-SkipInstaller` sans Inno Setup.
La désinstallation retire toujours l'entrée de démarrage et propose (réponse « Non » par défaut) d'effacer les
préférences.

Les icônes PNG se régénèrent depuis la mascotte source avec `python scripts\make_icons.py <Cory.png>` ; provenance
et icônes encore manquantes dans [`src/coralpick/assets/ASSETS.md`](src/coralpick/assets/ASSETS.md).

## Capture et limites constatées

Choix de l'API et prototype : [docs/decisions/0001-capture-ecran.md](docs/decisions/0001-capture-ecran.md). La
pipette lit le bureau composé par Windows (GDI `BitBlt`), en excluant ses propres fenêtres de la capture
(`WDA_EXCLUDEFROMCAPTURE`, Windows 10 2004 ou plus récent).

Constaté le 2026-12-05 sur Windows 11 (build 26300), trois écrans 1920 × 1080 à 100 % dont un à gauche de
l'écran principal (origine −1920) :

- Mire de couleurs connues sur les trois écrans : 36 prélèvements sur 36 exacts, centre, quatre angles de chaque
  écran et jonctions compris ; déplacement rapide juste avant le clic : pixel du clic validé ; clic jamais transmis
  à la fenêtre du dessous ; Échap : presse-papiers intact ; raccourci maintenu : une seule pipette ; second
  lancement : remis à l'instance ouverte.
- Image ouverte dans Paint : valeurs exactes sur les patchs visibles (4 sur 6 lors d'un passage, les autres masqués
  par la fenêtre de test).
- Contenu animé : la pipette prélève sur une image en mouvement et le HEX collé est celui de l'image validée,
  affichée figée dans la loupe ; la cible exacte (vidéo dans Edge) n'a pas pu être garantie par le test automatique.

Non vérifié sur ce poste : écrans à DPI différents (aucun écran à 150 %, rendu simulé seulement), débranchement d'un
écran pendant la pipette (la pipette se ferme avec un message), image et vidéo dans un navigateur (non concluant :
fenêtre de test passée derrière d'autres fenêtres), jeu en fenêtre ou sans bordure, plein écran exclusif, HDR,
contenus protégés, compte Windows standard. Limites attendues :

- **Plein écran exclusif** (certains jeux) : la pipette ne peut pas s'afficher par-dessus ; passer le jeu en
  fenêtré ou sans bordure.
- **HDR** : la capture GDI renvoie une version SDR convertie par Windows ; le HEX peut différer de la valeur HDR.
- **Contenus protégés** (vidéos DRM) : Windows les remplace par du noir dans toute capture.
- **Bureau sécurisé** (UAC, écran de verrouillage) : la capture est refusée ; la pipette se ferme avec un message,
  fenêtre restaurée et presse-papiers intact.
- **Gestion des couleurs** : CoralPick relève la valeur affichée à l'écran, après une éventuelle conversion par
  l'application (profil ICC, navigateur).

## Structure

- `src/coralpick/` : `color.py`, `favorites.py`, `palettes.py`, `harmonies.py`, `settings.py`, `hotkey.py`, `autostart.py`, `geometry.py`,
  `session.py` (logique sans Windows) ; `winapi.py` (Win32 par ctypes) ; `window.py`, `overlay.py`, `app.py`,
  `theme.py` (interface) ; `assets/` (Cory, icônes ReefKit, fond marin, Chakra Petch).
- `docs/` : [`architecture.md`](docs/architecture.md), [`distribution-windows.md`](docs/distribution-windows.md), [`specification.md`](docs/specification.md), décisions.
- `tests/` : pytest, doubles pour le registre, les raccourcis et le presse-papiers.
- `packaging/` : PyInstaller, Inno Setup, outil de release commun ReefKit.
- `scripts/` : contrôles, build, icônes, recette de la pipette.

## Licence

Code sous licence MIT ; illustrations et icônes : tous droits réservés ; police Chakra Petch sous SIL OFL 1.1.
Voir [LICENSE](LICENSE) et [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
