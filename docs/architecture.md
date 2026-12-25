# Architecture de CoralPick

## Vue d'ensemble

```text
src/coralpick/
├── __main__.py     point d'entrée : --background, --self-test, --api, instance unique (mutex + tube nommé local)
├── bridge.py       --api : une demande d'assistant, appliquée à la fenêtre ouverte ou au fichier de réglages
├── agent.py        les opérations offertes aux assistants, confirmations comprises
├── analysis.py     Delta E 2000, contraste WCAG, couleurs dominantes — sans Qt
├── export.py       palette en JSON, CSS, QSS, Tailwind, texte — sans Qt
├── images.py       lecture des pixels d'une image et nuancier PNG (Qt)
├── app.py          câblage : réglages, fenêtre, pipette, raccourci global, zone de notification, palettes
├── window.py       fenêtre sans bordure (sélecteur, champs, onglets Palette / Historique / Harmonies) et
│                   boîte de dialogue des paramètres
├── overlay.py      pipette : un voile par écran, mire, loupe 15 × 15, prélèvement à 16 ms
├── theme.py        charte ReefKit : couleurs, feuille de style, icônes, fond marin, police du titre
├── session.py      une session de pipette (ports : fenêtre, voile, capture, presse-papiers) — sans Windows
├── color.py        la couleur active (RVB de référence, teinte mémorisée), HEX — sans Qt
├── favorites.py    dix cases, historique des dix derniers prélèvements — sans Qt
├── palettes.py     palettes nommées (copies des dix cases) — sans Qt
├── harmonies.py    harmonies calculées en HLS, gris à part — sans Qt
├── settings.py     réglages et couleur active, un fichier JSON — sans Qt
├── hotkey.py       texte du raccourci, codes RegisterHotKey, un seul raccourci actif — sans Windows
├── autostart.py    entrée HKCU\...\Run, commande de lancement — registre derrière un port
├── geometry.py     écrans en pixels physiques, fenêtre d'échantillon, position de la loupe — sans Qt
├── winapi.py       les seuls appels Win32 (ctypes) : capture GDI, écrans, raccourcis, instance unique
└── assets/         Cory, icônes ReefKit, fond marin, Chakra Petch (provenance dans ASSETS.md)
scripts/            check.ps1, security.ps1, build_windows.ps1, make_icons.py, recette_pipette.py
packaging/          coralpick.spec, coralpick.iss, release.json + reefkit_release.py, collect_licenses.py
tests/              pytest hors écran, doubles pour le registre, les raccourcis, l'écran et le presse-papiers
```

Règle de découpage : la logique est dans des modules sans Qt ni Windows, testables seuls ; les
appels Win32 sont tous dans `winapi.py` ; l'interface est dans `window.py`, `overlay.py` et `app.py`. Les ports de
`session.py` (`WindowPort`, `OverlayPort`, `CapturePort`, `ClipboardPort`) permettent de tester toutes les règles de
la pipette sans écran.

## Une pipette, de bout en bout

1. **Départ** : bouton ou raccourci global (`WM_HOTKEY` reçu par `HotkeyFilter`) → `PickerSession.start`. Une seule
   session à la fois ; la fenêtre est mémorisée (`snapshot`), masquée et exclue de la capture.
2. **Voiles** (`Pipette.open`) : un `Veil` par écran, presque transparent (alpha 1 : Windows lui envoie les clics),
   exclu de la capture par `SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)`. Si Windows refuse, la pipette ne
   s'ouvre pas et le dit. Échap est enregistré comme raccourci global pendant la session.
3. **Suivi** : un minuteur de 16 ms lit le curseur, capture un carré de 15 × 15 pixels (`winapi.capture`, GDI
   `BitBlt` depuis le DC de l'écran) et repeint la loupe. Les pixels restent en mémoire.
4. **Validation** : `WM_LBUTTONDOWN` reçu par le voile, à la position `MSG.pt` de l'appui ; le pixel est relu à cet
   endroit, la loupe se fige, Échap est libéré, puis `WM_LBUTTONUP` est aussi consommé avant la disparition des
   voiles : l'application du dessous ne reçoit ni l'un ni l'autre (délai de secours de 600 ms).
5. **Fin** : copie automatique si elle est activée (HEX ou RVB), couleur active mise à jour, historique, fenêtre
   réaffichée. Annulation (Échap) ou échec (écran débranché, bureau sécurisé) : fenêtre restaurée comme avant,
   presse-papiers intact. Choix de l'API et prototype : [`decisions/0001-capture-ecran.md`](decisions/0001-capture-ecran.md).

## Données

- Un seul fichier, `%LOCALAPPDATA%\BlueShrimp\CoralPick\settings.json` (`settings.py`) : couleur active, dix
  favoris, palettes nommées, historique, raccourci, options. Lecture tolérante (`Settings.from_data` garde chaque
  valeur valide et remplace les autres), écriture atomique (fichier temporaire puis `os.replace`), enregistrement
  différé de 500 ms après un changement de couleur.
- Un fichier illisible (JSON invalide, octets non UTF-8) est mis de côté en `settings.invalid.json` ; un fichier
  verrouillé est laissé intact et les valeurs par défaut sont utilisées pour cette exécution.
- Seule autre trace : la valeur `CoralPick` de `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, présente
  uniquement si le démarrage avec Windows est activé ; elle est réécrite au lancement si le chemin de
  l'exécutable a changé (`Autostart.refresh`).

## Assistants IA

Voir [`decisions/0002-interface-assistant.md`](decisions/0002-interface-assistant.md).

## Interface

- `MainWindow` est une fenêtre sans bordure dont la barre de titre est peinte par l'application. Elle ne doit jamais
  s'élargir pour un texte (message d'état, nom de palette) : les deux libellés concernés ont une politique de
  taille « ignorée » et le message d'état est tronqué. Taille nominale : 440 × 383 px à 100 %.
- Une seule couleur active (`ColorModel`) ; chaque contrôle l'affiche, un garde (`_syncing`) empêche les échos.
  Les écouteurs ne sont prévenus que d'un vrai changement.
- Trois onglets de même taille : Palette (dix favoris, palettes nommées), Historique (dix derniers prélèvements),
  Harmonies (calculées à partir de la couleur active ; un clic sélectionne sans recalculer la série).
- La barre de titre porte l'épingle, les paramètres, « Réduire » (`showMinimized`, la fenêtre reste dans la barre des tâches) et fermer.
- Fermer la fenêtre (×, Alt + F4) masque vers la zone de notification, ou quitte selon le réglage ; Échap masque
  toujours. Un second lancement réaffiche l'instance déjà ouverte par le tube nommé local.

## Où modifier quoi

| Je veux… | Je modifie… |
|---|---|
| Ajouter un réglage | `Settings` et `Settings.from_data` (`settings.py`), option dans `app.open_settings` et `SettingsDialog` |
| Changer le raccourci par défaut | `DEFAULT_HOTKEY` (`hotkey.py`) |
| Ajouter une harmonie | `_ROTATIONS` ou la liste de variations dans `harmonies.harmonies` |
| Changer la taille de la loupe | `RADIUS` et `CELL` (`overlay.py`) |
| Toucher à Windows | uniquement `winapi.py` (signatures déclarées en tête de fichier) |
| Changer l'aspect | `theme.stylesheet` ; couleurs de la charte en tête de `theme.py` |

## Tests

`scripts\check.ps1` lance Ruff, le contrôle du format, mypy (types stricts) et pytest. Les tests tournent hors écran
(`QT_QPA_PLATFORM=offscreen`), n'écrivent ni dans les vraies préférences ni dans la clé `Run` (`tests/conftest.py`)
et remplacent chaque frontière Windows par un double. La capture réelle sur plusieurs écrans est couverte par la
recette manuelle `scripts\recette_pipette.py` (elle déplace la souris), pas par la suite automatique.
