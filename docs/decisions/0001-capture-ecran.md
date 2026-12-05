# 0001 — API de capture de la pipette

Date : 2026-12-05. Statut : adoptée.

## Question

Lire le pixel visible du bureau sous le curseur, sur n'importe quel écran, sans que la pipette elle-même (voile qui
reçoit le clic, mire, loupe) ni la fenêtre CoralPick ne fassent partie de l'échantillon.

## Prototype

Mire Qt de quatre couleurs connues (`#12AB34`, `#FE0102`, `#0000FF`, `#7F7F7F`) sur l'écran principal et sur
l'écran de gauche (origine `-1920, 6`), recouverte par une fenêtre translucide au premier plan : moitié magenta
opaque, moitié voile d'alpha 1. Lecture par `BitBlt` depuis le DC de l'écran, avec et sans `CAPTUREBLT`.

| Cas | Résultat |
| --- | --- |
| Sans exclusion, `SRCCOPY` ou `SRCCOPY \| CAPTUREBLT` | magenta lu à la place de la mire ; sous le voile alpha 1, `#0000FF` devient `#0000FE` |
| `SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)` sur le calque, les deux modes | les quatre valeurs exactes, sur les deux écrans |

DWM compose les fenêtres en couches dans la capture GDI : `CAPTUREBLT` ne change rien sous Windows 11 et ne sert pas à
exclure nos fenêtres.

## Décision

- `BitBlt(SRCCOPY)` depuis `GetDC(NULL)`, sans `CAPTUREBLT` (il fait clignoter le curseur), puis `GetDIBits` en
  32 bits ; pixels gardés en mémoire, jamais écrits.
- Chaque voile (un par écran, pour que Qt applique le DPI propre à l'écran) est marqué `WDA_EXCLUDEFROMCAPTURE`
  (Windows 10 2004 ou plus récent). Si Windows refuse, la pipette ne s'ouvre pas et affiche un message.
- La fenêtre CoralPick est masquée et aussi exclue de la capture pendant la session.
- Processus « per-monitor DPI aware v2 » (défaut de Qt 6) : curseur, moniteurs et capture en pixels physiques ; le
  voile convertit vers ses coordonnées logiques depuis l'origine de son écran (`geometry.to_local`).
- Le clic est validé dans `WM_LBUTTONDOWN`, à la position `MSG.pt` du message (position de l'appui, pas celle du
  curseur au moment du traitement) ; la loupe se fige sur ce prélèvement ; `WM_LBUTTONUP` est aussi consommé.

## Alternatives écartées

- Desktop Duplication (DXGI) ou Windows.Graphics.Capture : plus de code, une capture permanente de tout un écran,
  et le même besoin d'exclusion ; à reconsidérer seulement pour le HDR ou le plein écran exclusif.
- Capture figée du bureau au lancement de la pipette : exclusion triviale, mais une vidéo ou un jeu seraient
  prélevés sur une image périmée.
- Hook souris bas niveau pour consommer le clic : plus fragile que le voile, qui reçoit le clic naturellement.
