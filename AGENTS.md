# Consignes de développement — CoralPick

- Application destinée à Windows 11 x64 (PySide6 Widgets) ; conserver les fonctions simples et testables.
- Lire `README.md`, `docs/specification.md` et `docs/decisions/` avant de coder.
- La logique de couleur, de favoris, de réglages, de raccourci, de démarrage, de géométrie et de session
  (`color.py`, `favorites.py`, `palettes.py`, `harmonies.py`, `settings.py`, `hotkey.py`, `autostart.py`, `geometry.py`, `session.py`) reste sans
  appel Windows ; les appels Win32 sont dans `winapi.py`, l'interface dans `window.py`, `overlay.py` et `app.py`.
- Les tests ne doivent jamais toucher les préférences réelles ni la clé `Run` de Windows (`tests/conftest.py`).
- Respecter le Reef Design System (`Reefkit/reef-design/`), sans chemin relatif vers lui en production : les
  ressources utilisées sont copiées dans `src/coralpick/assets/` avec leur provenance (`ASSETS.md`).
- Ne pas ajouter de dépendance inutile ; vérifier licences et compatibilité Windows.
- Lancer `scripts/check.ps1` et `scripts/security.ps1` ; signaler explicitement les tests non exécutés.
- Ne pas modifier les dépôts d'autres applications sans demande explicite.
- Commits : `feat|fix|chore: phrase` en anglais, sans mention d'outil d'IA ni trailer `Co-Authored-By`.
