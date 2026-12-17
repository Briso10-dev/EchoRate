# EchoRate

EchoRate est un projet de tableau de bord de réputation destiné aux
gestionnaires d’hôtels. Il exploite uniquement les avis TripAdvisor, récupérés
via StayAPI. Le jalon M0 couvre la collecte et la normalisation des données :
le calcul des scores et le tableau de bord ne sont pas encore implémentés.

## Installation

Depuis la racine du dépôt, avec Python 3.10 :

```bash
python3.10 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

Pour les deux scripts de collecte, définissez `STAYAPI_KEY` dans votre
environnement ou copiez `.env.example` vers `.env` et renseignez la clé dans
ce fichier local. La variable d’environnement est prioritaire. Ne versionnez
jamais la clé ni le fichier `.env`.

Pour installer et lancer les tests (sans clé ni accès réseau) :

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

## Collecter et normaliser les données

Exemple avec l’identifiant TripAdvisor `187686` :

```bash
python scripts/run_tripadvisor.py 187686 --max-reviews 20
python scripts/fetch_hotel_data.py 187686
python scripts/normalize_tripadvisor.py 187686
```

1. `run_tripadvisor.py` récupère les avis et écrit `raw/tripadvisor/187686.json`.
   Il accepte aussi une URL d’hôtel TripAdvisor à la place de l’identifiant.
2. `fetch_hotel_data.py` récupère les détails et les sous-notes pour un ou
   plusieurs identifiants. Il écrit les fichiers `*_hotel_info.json` et
   `*_subratings.json` dans `raw/tripadvisor/`.
3. `normalize_tripadvisor.py` lit les JSON locaux et génère `data/hotel_info.csv`,
   `data/reviews.csv` et `data/sub_ratings.csv`. Il accepte un ou plusieurs
   identifiants et ne fait aucun appel réseau.

## Arborescence

| Dossier | Contenu |
| --- | --- |
| `scripts/` | Commandes de collecte et de normalisation |
| `raw/tripadvisor/` | JSON bruts locaux, ignorés par Git |
| `data/` | Sorties générées, ignorées par Git ; seuls les fichiers `.gitkeep` sont suivis |
| `tests/` | Tests hors ligne |
| `docs/` | [Grille historique de comparaison des sources](docs/comparison-template.csv) |

Les dossiers `data/raw/`, `data/clean/` et `data/enriched/` sont réservés à la
future organisation du pipeline. Les commandes ci-dessus utilisent encore
les chemins indiqués pour chaque étape.

## Contribuer
`main` est protégé ; on travaille sur des branches et des Pull Requests. Détails dans [CONTRIBUTING.md](CONTRIBUTING.md).