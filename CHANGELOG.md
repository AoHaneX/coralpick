# Changelog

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
