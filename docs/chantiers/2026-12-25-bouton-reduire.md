# Bouton « Réduire » (1.1.1, non publiée)

**Fait**
- Bouton « Réduire » dans la barre de titre, entre les paramètres et fermer (`window.py`), icône `icons/minimize.png` copiée d'OctoTap (`ASSETS.md` à jour).
- Version 1.1.1 : `__init__.py`, `assets/agent.json`, `CHANGELOG.md`. Aucun tag ni release : elle partira avec la prochaine mineure.
- 157 tests verts ; le clic réduit bien la fenêtre (vérifié hors écran).

**Pas fait**
- Pas de commit. Essai à la main à faire (`Lancer-CoralPick.bat`), puis commit.
- Pas de test automatique dédié (valeur trop faible).
- Local remis à jour sur `origin/main` (1.1.0) ; les copies locales de `check.png`/`theme.py`/`ASSETS.md`, identiques à origin, ont été écartées.
