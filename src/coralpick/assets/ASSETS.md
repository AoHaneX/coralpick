# Ressources embarquées dans CoralPick

Toutes les ressources utilisées à l'exécution sont dans ce dossier : l'application n'ouvre aucun fichier de
l'arborescence `!BlueShrimp`.

| Fichier | Provenance | Licence |
| --- | --- | --- |
| `branding/cory.png` (256 px) et `branding/icon-16.png` à `icon-128.png` | Mascotte Cory, `Shrimpy/Mascottes/Cory.png` (878 × 878, SHA-256 `cd46d9c8a263b6eb317394a5ca5a8cfd3586afb908523e39e8df3b5bdb1ec36d`), réduite par `scripts/make_icons.py` : alpha rendu binaire (bruit 1–2 autour du sprite), recadrage sur la silhouette, réduction Lanczos. Toutes les tailles montrent la mascotte entière. | Tous droits réservés (voir `LICENSE`) |
| `backgrounds/ocean.webp` (1024 × 640, 39 Ko) | Fond marin pixel art, `!BlueShrimp/Fond marin pixel art paisible.png` (1586 × 992, SHA-256 `7cd14eb6bf64efad8ec21b174706172f4a15fa0e57ef07edf434c9d677910270`), réduit (Lanczos) et compressé en WebP qualité 92 (le PNG réduit pesait 494 Ko). Peint derrière la fenêtre, agrandi pour la couvrir, sous un voile bleu nuit qui garde le texte lisible. | Tous droits réservés (voir `LICENSE`) |
| `icons/settings.png` | Engrenage cuivré de la suite, copie identique de `Reefkit/reefkit/src/reefkit_launcher/assets/icons/settings.png` (même fichier que dans Shrimp'It) | Tous droits réservés (voir `LICENSE`) |
| `icons/pin.png` | Épingle cuivrée en pixel art fournie par l'auteur le 2026-12-05 (1199 × 1312, SHA-256 `513a7c8bdf8be3c723a1ba11d306f87ee1861c53c3f3e31f2c5c91c0ced79946`) : alpha rendu binaire, recadrage sur le dessin, carré avec 4 % de marge, réduction Lanczos à 256 × 256. Une seule image : l'état épinglé est le bouton coché. | Tous droits réservés (voir `LICENSE`) |
| `icons/close.png` | Croix cuivrée en pixel art fournie par l'auteur le 2026-12-05 (1254 × 1254, SHA-256 `1de14a90ee5a9888eb5454d1c53f9a175a940e28fe61febfb1f9e7044cee0b96`), même traitement. Sert au × de la barre de titre et à la croix de retrait d'un favori. | Tous droits réservés (voir `LICENSE`) |
| `icons/minimize.png` | Tiret cuivré du bouton « Réduire », copie identique de `Reefkit/apps/OctoTap/src/octotap/assets/icons/ui/minimize.png` | Tous droits réservés (voir `LICENSE`) |
| `icons/check.png` | Coche des cases à cocher, copie identique de `Reefkit/reef-design/assets/check.png` | Tous droits réservés (voir `LICENSE`) |
| `fonts/chakra-petch-bold.ttf` | Copie de `Reefkit/apps/Shrimpit/src/shrimpit/assets/fonts/`, Chakra Petch Bold (Cadson Demak) | SIL OFL 1.1, `licenses/chakra-petch-OFL.txt` |

L'icône `.ico` de l'exécutable et de l'installateur est générée au build depuis ces PNG (`packaging/coralpick.spec`).

## Icônes sans équivalent ReefKit (à fournir)

| Usage | Bouton | Nom accessible |
| --- | --- | --- |
| Enregistrer la palette (disquette) ; en attendant, icône système de Qt | en-tête des favoris | « Enregistrer la palette » |
| Case de favori vide (« + ») | favoris | « Favori N vide : enregistrer la couleur active » (texte, pas d'image) |

Pour les remplacer : déposer `icons/save.png` (256 × 256, fond transparent ; `theme.glyph("save")` le charge et
l'icône système disparaît) ; pour le « + », charger le PNG dans `window.py`.
