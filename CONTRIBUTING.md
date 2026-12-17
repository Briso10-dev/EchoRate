# Contribuer à EchoRate

## Règles
- `main` est protégé : personne ne pousse dessus, tout passe par une Pull Request relue par un autre membre.
- Une issue = une branche = une Pull Request.
- Aucun secret (.env, clé API) et aucune donnée brute dans le dépôt.

## Branches
Format `type/groupe-sujet`, par exemple :
- `feature/data-collecte-sarthe`
- `feature/ml-echorate-score`
- `fix/front-kpi-card`

## Commits
Préfixes : `feat:`, `fix:`, `docs:`, `test:`, `chore:`.

## Cycle d'une tâche
    git checkout main && git pull
    git checkout -b feature/groupe-sujet
    # travail et commits
    git fetch origin && git merge origin/main
    git push -u origin feature/groupe-sujet
Puis ouvrir la Pull Request sur GitHub et lier l'issue (`Closes #n`).

## Hygiène
- `git fetch --prune` régulièrement.
- Après merge : `git branch -d ma-branche`.
- Comparer local et remote : `git branch -vv`.
