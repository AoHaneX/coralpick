# Spécification — CoralPick

- **Problème utilisateur :** relever la couleur exacte d'un pixel affiché n'importe où à l'écran et la coller
  ailleurs (code, logiciel de dessin), sans capture d'écran ni outil lourd.
- **Fonctions indispensables (V1) :** pipette par bouton ou raccourci global (défaut Ctrl + Alt + P) avec mire, HEX
  et loupe ; copie automatique en HEX ou RVB (désactivable) ; une couleur active synchronisée entre carré saturation/luminosité,
  teinte, aplat, HEX et R, V, B ; « Copier HEX », « Copier RVB » (`rgb(R, G, B)`) ; onglets Palette (dix favoris, palettes nommées), Historique (dix derniers prélèvements) et Harmonies (dix couleurs calculées) ;
  épingle au premier plan ; réduction dans la barre des tâches ; paramètres (raccourci, démarrage avec Windows, loupe, historique, copie automatique et son format, fermeture vers la zone de notification ou arrêt) ; zone de notification ;
  instance unique.
- **Depuis 1.1.0, par les assistants IA seulement** (aucun écran ajouté) : contraste texte/fond, écart de couleurs,
  couleurs d'une image, export de palettes.
- **Hors périmètre :** dégradés, réglage des harmonies.
- **Public cible :** développeurs, graphistes, utilisateurs de la suite ReefKit sous Windows 11 x64.
- **Mascotte :** Cory, corail à la pipette (`Shrimpy/Mascottes/Cory.png`).
- **Adaptations Reef Design :** surfaces, champs, boutons et focus de Shrimp'It (tokens 0.2.0-draft) ; bleu nuit,
  cyan pour les actions et le focus, cuivre pour les pictogrammes ; Segoe UI pour les contrôles, Chakra Petch pour
  le titre ; aplats et pastilles peints sans texture ni teinte.
- **Windows / distribution :** PyInstaller (dossier) + Inno Setup pour l'utilisateur courant, convention de release
  ReefKit 1 : `CoralPick-vX.Y.Z-win64.zip`, `CoralPick-vX.Y.Z-setup.exe`, `SHA256SUMS.txt`.
- **Données :** seules les préférences, la couleur active, les favoris, les palettes et l'historique sont enregistrés
  (`%LOCALAPPDATA%\BlueShrimp\CoralPick\settings.json`) ; le démarrage automatique est une valeur `CoralPick` dans
  `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`. Aucun pixel enregistré, aucune lecture du presse-papiers,
  aucun appel réseau (la seule « connexion » est un tube nommé local entre deux lancements).
- **Critères de réussite :** le HEX collé est celui de la loupe et de la pop-up, sur tous les écrans, angles et
  jonctions compris ; le clic de validation n'atteint jamais l'application du dessous ; Échap et les échecs
  restaurent la fenêtre et laissent le presse-papiers intact.
