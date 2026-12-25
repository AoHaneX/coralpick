# Bouton « Réduire » (patch 1.1.1, non publié)

**Fait**
- Bouton « Réduire » dans la barre de titre, entre les paramètres et fermer (`window.py`), icône `icons/minimize.png` copiée d'OctoTap (`ASSETS.md` à jour) ; l'auto-contrôle `--self-test` vérifie aussi cette icône.
- Patch 1.1.1 : le bump (`__init__.py`, `assets/agent.json`, titre du `CHANGELOG.md`) se fait dans `main` après la fusion de la PR, jamais dans la branche. Aucun tag ni release : il partira avec la prochaine mineure.
- Documentation : README, spécification et architecture décrivent le bouton.
- Corrections trouvées par l'audit, même version : `--api` quitte avec le code 1 si sa réponse ne s'écrit pas ; un nom de canal des assistants déjà pris est signalé (un seul message avec l'erreur de raccourci) ; des `args` qui ne sont pas un objet reçoivent `invalid_input`.
- 160 tests verts ; le clic réduit bien la fenêtre (vérifié hors écran).

**Pas fait**
- Essai à la main du bouton sur le vrai bureau (réduction puis retour depuis la barre des tâches).
- Pas de test dédié au bouton (valeur trop faible). Le cas d'un autre compte qui réserve le nom du canal n'est que simulé.
- Rien n'est poussé : branche `fix/pipe-and-request-checks`, PR à ouvrir (dépôt public).
