# Changelog

## À venir

- Bouton « Réduire » dans la barre de titre, à côté de l'épingle et des paramètres.
- L'interface pour les assistants (`--api`) quitte avec le code 1 quand elle ne peut pas écrire sa réponse, au lieu de planter.
- Si le nom du canal local des assistants est déjà pris, CoralPick le signale au lieu de l'ignorer ; une demande dont les arguments ne sont pas un objet reçoit une erreur claire.

## 1.1.0

- Interface pour les assistants IA, utilisée par ReefKit Tools (`CoralPick.exe --api`) : lire la couleur active, les
  favoris, l'historique et les palettes ; créer, modifier (avec confirmation) et charger une palette ; ajouter un favori.
  Les changements s'affichent aussitôt dans la fenêtre ouverte.
- Couleurs dominantes d'une image locale, harmonies, écart Delta E 2000, contraste WCAG.
- Export d'une palette en JSON, CSS, QSS, Tailwind, liste HEX ou nuancier PNG.
- Les cases à cocher montrent une vraie coche.

## 1.0.0

Première version de CoralPick, la pipette de couleurs de ReefKit.

- Pipette à l'écran par le bouton « Prélever à l'écran » ou le raccourci global Ctrl + Alt + P : mire, HEX et loupe
  15 × 15 pixels, sur tous les écrans, y compris à gauche ou au-dessus de l'écran principal.
- Le clic valide le pixel visé, copie son code (par défaut `#RRGGBB`) et n'atteint pas l'application du dessous ; Échap annule
  sans toucher au presse-papiers.
- Sélecteur saturation/luminosité et teinte, champs HEX et R, V, B synchronisés, « Copier HEX » et « Copier RVB ».
- Dix favoris persistants, utilisables au clavier (Suppr pour retirer).
- Palettes nommées : la disquette enregistre les dix cases sous un nom, la liste « Palette » les recharge, les
  renomme ou les supprime ; un « * » signale des cases modifiées et non enregistrées.
- Onglets Palette, Historique (dix derniers prélèvements, sans doublon, vidable, désactivable) et Harmonies
  (dix couleurs calculées à partir de la couleur active, gris compris).
- Copie automatique après prélèvement, en HEX ou en RVB, désactivable ; « HEX copié » ou « RVB copié » s'affiche
  un instant sur le bouton de copie.
- Fenêtre sur un fond marin en pixel art, voilé de bleu nuit pour la lisibilité.
- Épingle au premier plan, zone de notification (ou arrêt à la fermeture, au choix), lancement au démarrage de Windows (désactivé par défaut).
