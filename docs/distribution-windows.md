# Distribution Windows

CoralPick est distribué sous deux formes clés en main, qui embarquent Python et Qt. L'utilisateur n'a rien à
installer : ni Python, ni terminal. Cible : Windows 10 version 2004 ou plus récent, et Windows 11, 64 bits (la
pipette exclut ses propres fenêtres de la capture, ce qui exige Windows 10 2004).

| Fichier | Usage |
| --- | --- |
| `CoralPick-vX.Y.Z-win64.zip` | Version portable : extraire, puis double-cliquer sur `CoralPick.exe` (à la racine de l'archive). |
| `CoralPick-vX.Y.Z-setup.exe` | Installateur avec raccourcis, mises à jour et désinstallation. |
| `SHA256SUMS.txt` | Empreintes SHA-256 des deux fichiers. |

Ces noms suivent la convention de release ReefKit, lue par ReefKit Launcher (voir
[Convention de release](#convention-de-release)). `X.Y.Z` est la version déclarée dans
`src/coralpick/__init__.py`.

Le lancement depuis les sources (`python -m coralpick`, voir le [README](../README.md)) reste disponible.

## Données de l'utilisateur

Les deux versions écrivent hors de leur propre dossier, ce qui permet les mises à jour sans perte :

- préférences, couleur active, favoris, palettes et historique des dix derniers prélèvements :
  `%LOCALAPPDATA%\BlueShrimp\CoralPick\settings.json` ;
- démarrage avec Windows, s'il est activé : valeur `CoralPick` de
  `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run`.

Aucun pixel n'est enregistré, le presse-papiers n'est jamais lu et l'application ne fait aucun appel réseau.

La mise à jour remplace `_internal\`. La désinstallation retire l'entrée de démarrage et propose de supprimer les
préférences (réponse par défaut : **Non**) ; une désinstallation silencieuse les garde toujours.

CoralPick reste dans la zone de notification quand on ferme sa fenêtre. L'installeur ferme l'instance ouverte
(`CloseApplications=yes`) ; pour une mise à jour manuelle de la version portable, quitter d'abord par le menu
« Quitter » de l'icône.

Installation sans interface (déploiement, ReefKit Launcher) :
`CoralPick-vX.Y.Z-setup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER`.

Les exécutables ne sont pas signés : SmartScreen peut afficher « Windows a protégé votre ordinateur » ; cliquer sur
**Informations complémentaires**, puis **Exécuter quand même**.

## Construire

Outils : Windows 10/11 64 bits, Python 3.11+ 64 bits (3.13 testé) avec le lanceur `py`, et
[Inno Setup 6](https://jrsoftware.org/isinfo.php) (`winget install JRSoftware.InnoSetup`).

```powershell
powershell -NoProfile -File .\scripts\build_windows.ps1
```

Le script :

1. crée `.venv` s'il manque et y installe CoralPick avec l'extra `build`, aux versions exactes de
   [`requirements-tested.txt`](../requirements-tested.txt) ;
2. vérifie la version (et le tag avec `-Tag vX.Y.Z`) avec [`packaging/reefkit_release.py`](../packaging/reefkit_release.py) ;
3. construit `dist\CoralPick\` avec PyInstaller ([`packaging/coralpick.spec`](../packaging/coralpick.spec)) ;
4. ajoute `LICENSE.txt`, `THIRD_PARTY_NOTICES.md` et le dossier `licenses\` (Python, Qt et PySide6 sous LGPL v3,
   PyInstaller, OFL de Chakra Petch), avec [`packaging/collect_licenses.py`](../packaging/collect_licenses.py) ;
5. produit `release\CoralPick-vX.Y.Z-win64.zip` et l'installeur ([`packaging/coralpick.iss`](../packaging/coralpick.iss)) ;
6. vérifie l'archive (`CoralPick.exe` à la racine, chemins portables), écrit `SHA256SUMS.txt` et `release-notes.md` ;
7. lance `CoralPick.exe --self-test` depuis l'archive extraite dans un dossier dont le nom contient espaces et
   accents, sans Python dans le `PATH`, puis démarre l'interface avec un profil utilisateur temporaire (vos
   préférences ne sont pas touchées).

Options : `-SkipInstaller` (ZIP seul), `-Tag vX.Y.Z`, `-Python` (autre interpréteur).

Ne jamais modifier l'`AppId` de `coralpick.iss` : Windows s'en sert pour reconnaître les mises à jour et la
désinstallation. Avant une publication, lancer aussi `scripts\check.ps1` et `scripts\security.ps1`.

## Intégration continue

- [Checks](../.github/workflows/checks.yml) : Ruff, format, mypy, tests et `CoralPick --self-test` sur Windows, à
  chaque push sur `main` et chaque pull request.
- [Windows release](../.github/workflows/release.yml) : sur une pull request qui touche le packaging, un lancement
  manuel ou un tag `vX.Y.Z`. Il refait Ruff, les tests et le build, refuse un tag différent de la version, vérifie
  `SHA256SUMS.txt`, installe l'installeur sans interface dans un dossier dont le nom contient espace et accent,
  lance l'autotest de la copie installée puis la désinstalle. Sur un tag, il crée une release **brouillon**, sans
  jamais la publier ni modifier une release déjà publiée.
- [Dependabot](../.github/dependabot.yml) propose chaque semaine les mises à jour des actions et des dépendances
  Python (les actions sont épinglées par empreinte de commit).

## Publier une version

1. Mettre la version dans `src/coralpick/__init__.py` et ajouter la section `## X.Y.Z` du
   [CHANGELOG](../CHANGELOG.md) (elle devient la partie « Nouveautés » des notes).
2. `powershell -NoProfile -File .\scripts\check.ps1` et `scripts\security.ps1`, puis le build local avec
   `-Tag vX.Y.Z`.
3. `git tag vX.Y.Z` puis `git push origin vX.Y.Z` : le workflow crée le brouillon.
4. Relire le brouillon, tester l'installeur sur un Windows propre, le publier à la main, puis mettre à jour
   `availableVersion` de l'entrée `coralpick` dans `reefkit/catalog.json` (convention décrite dans
   `docs/conventions-releases.md` du dossier Reef, hors de ce dépôt).

Le dépôt `AoHaneX/coralpick` est **privé** pour l'instant : ReefKit Launcher ne peut pas télécharger ses releases
sans authentification. Le rendre public avant d'activer l'entrée du catalogue. La licence est celle des autres
applications ReefKit : MIT pour le code, illustrations réservées ([`LICENSE`](../LICENSE), livré en `LICENSE.txt` à
côté de `CoralPick.exe` et affiché par l'installeur).

## Convention de release

| Élément | Règle |
| --- | --- |
| Tag | `vMAJOR.MINOR.PATCH`, identique à `__version__` |
| Archive portable | `CoralPick-vX.Y.Z-win64.zip`, `CoralPick.exe` à la racine de l'archive |
| Installeur | `CoralPick-vX.Y.Z-setup.exe` (Inno Setup, installation silencieuse `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER`) |
| Empreintes | `SHA256SUMS.txt`, lignes `<sha256>  <fichier>` |
| Notes | Markdown structuré : Nouveautés, Téléchargements, Installation, Données utilisateur, Intégrité |
| Plateforme | Windows 10 (2004 et plus) et 11, x64 |

[`packaging/release.json`](../packaging/release.json) décrit l'application pour l'outil commun
[`packaging/reefkit_release.py`](../packaging/reefkit_release.py), identique dans chaque dépôt ReefKit. Une release
déjà publiée n'est jamais modifiée.
