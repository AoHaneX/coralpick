# 0002 — Interface pour les assistants IA

Date : 2026-12-22. Statut : adoptée.

## Question

Permettre à un assistant (par ReefKit Tools) de lire et de modifier les couleurs et les palettes, que CoralPick soit
ouvert ou non, sans second serveur MCP, sans perdre ce qui est à l'écran et sans dépendance nouvelle.

## Décision

- `CoralPick.exe --api REQUÊTE RÉPONSE` : une demande JSON, une réponse JSON, puis arrêt. Des fichiers plutôt que les
  flux standard, l'exécutable étant sans console.
- Tout le calcul est dans CoralPick (`agent.py`, `analysis.py`, `export.py`, `images.py`) ; ReefKit Tools ne fait que
  contrôler les permissions et les dossiers.
- Fenêtre ouverte : la demande de lecture ou d'écriture des couleurs passe par le tube local déjà utilisé pour
  l'instance unique ; la fenêtre applique, affiche et enregistre. Elle refuse si une boîte de dialogue attend une
  réponse. Le tube n'accepte aucun chemin de fichier.
- Fenêtre fermée : `settings.json` est modifié directement, sous `settings.lock`, que la fenêtre prend pour son premier
  chargement. Un fichier illisible n'est jamais remplacé par les valeurs par défaut, et rien n'est créé si CoralPick n'a
  jamais été ouvert (un processus lancé par une application du Microsoft Store créerait un dossier qu'elle seule verrait).
- Remplacer une palette ou un fichier, ou charger par-dessus des cases non enregistrées, demande `confirm`.
- `assets/agent.json` annonce l'interface : ReefKit Tools le lit sans lancer l'application, et ne lance jamais une
  version qui ne l'a pas.

## Alternatives écartées

- Serveur MCP dans CoralPick (comme Shrimp'It) : dépendance `mcp` et second exécutable pour un gain nul.
- ReefKit Tools écrivant lui-même `settings.json` : deux implémentations du format, et la fenêtre ouverte écraserait les
  changements.
