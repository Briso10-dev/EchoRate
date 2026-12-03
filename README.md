# EchoRate - comparaison des sources

Ce sous-dossier sert uniquement à tester les sources de données avant de les
intégrer au projet principal. Il ne contient aucune clé API.

## Décision de test

Tester un seul hôtel, puis comparer les champs obtenus avec le schéma minimum :

```text
hotel_id, hotel_name, city, rating, review_count,
review_id, review_text, review_date, review_language, source
```

Le résultat attendu n'est pas de conserver tout le JSON. Il faut déterminer
si la source permet réellement de comparer des **hôtels** et d'analyser leurs
avis.

## Sources et liens officiels

### Trustpilot

- Dépôt : https://github.com/pradeep-bda/trustpilot-scraper
- Documentation/API : https://rapidapi.com/pradeepbardiya13/api/trustpilot-scraper
- Tarification et abonnement de test :
  https://rapidapi.com/pradeepbardiya13/api/trustpilot-scraper/pricing

Le dépôt GitHub est une documentation de l'API RapidAPI, pas un scraper
autonome. Il faut donc s'abonner au plan de test, puis utiliser le bouton
**Code Snippets** dans RapidAPI pour obtenir les paramètres exacts.

Endpoints à examiner dans RapidAPI :

1. `Company Search`
2. `Company Details`
3. `Company Reviews`

Dans RapidAPI :

1. ouvrir le lien ci-dessus ;
2. créer ou ouvrir un compte ;
3. cliquer sur **Subscribe to Test** pour le plan gratuit ;
4. ouvrir **Company Search** ;
5. rechercher une entreprise hôtelière connue ;
6. cliquer sur **Test Endpoint** ;
7. ouvrir **Code Snippets**, choisir Python puis `requests` ;
8. copier le snippet localement dans `raw/trustpilot_request.py` ;
9. remplacer la clé par une variable d'environnement, jamais par la valeur réelle.

Les réponses doivent être enregistrées dans `raw/trustpilot/`. Ne pas
conserver les contacts, réseaux sociaux ou technologies du site si ces champs
ne servent pas au MVP client.

### TripAdvisor - test rapide d'avis

- Dépôt : https://github.com/stayapi/tripadvisor-review-scraper
- Inscription de test : https://stayapi.com/users/sign_up
- Documentation StayAPI : https://stayapi.com/docs
- API TripAdvisor : https://stayapi.com/apis/tripadvisor
- Exemple d'hôtel : The Savoy, identifiant TripAdvisor `187686`

Ce dépôt utilise StayAPI. Il faut une clé `STAYAPI_KEY`. Un appel retourne
jusqu'à 20 avis et le script gère la pagination. Une URL TripAdvisor peut être
passée directement ; son identifiant `-d...` est extrait localement.

Installation :

```bash
cd source-comparison
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export STAYAPI_KEY='REMPLACER_PAR_VOTRE_CLE'
```

Si vous utilisez `.env`, copiez `.env.example` en `.env` puis remplacez sa
valeur. Une clé RapidAPI (`RAPIDAPI_KEY`) ne fonctionne pas avec StayAPI :
elle doit être remplacée par la clé obtenue sur StayAPI.

Pour lancer les tests locaux (sans clé API ni appel à StayAPI) :

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

Test d'un seul hôtel et de 20 avis :

```bash
python scripts/run_tripadvisor.py 187686 --max-reviews 20
```

Test avec une URL :

```bash
python scripts/run_tripadvisor.py \
  'https://www.tripadvisor.com/Hotel_Review-g186338-d187686-Reviews-The_Savoy-London_England.html' \
  --max-reviews 20
```

Le JSON brut est écrit dans `raw/tripadvisor/`. Le script n'ajoute pas
d'informations personnelles au schéma EchoRate ; il conserve seulement le
résultat brut pour l'audit et la validation.

## Construire le MVP en trois CSV

Les détails et les sous-notes utilisent deux endpoints supplémentaires :

```text
GET /v1/tripadvisor/hotel/details/{location_id}
GET /v1/tripadvisor/hotel/subratings/{location_id}
```

Avec trois identifiants déjà testés ou choisis par l'équipe :

```bash
python scripts/fetch_hotel_data.py ID_1 ID_2 ID_3
python scripts/normalize_tripadvisor.py ID_1 ID_2 ID_3
```

Les trois fichiers sont générés dans `data/` :

```text
hotel_info.csv
reviews.csv
sub_ratings.csv
```

Les fichiers `raw/` et `data/` sont volontairement ignorés par Git : les
réponses brutes peuvent contenir des pseudonymes, et les CSV sont des sorties
reproductibles du pipeline.

## Test comparable à réaliser par l'équipe

1. Choisir une ville et un hôtel dont la page existe sur les deux sources.
2. Exécuter un seul test par source.
3. Conserver les JSON bruts.
4. Remplir `comparison-template.csv`.
5. Vérifier notamment la présence de la note individuelle, du texte, de la
   date et d'un identifiant stable.
6. Décider ensuite seulement de la source MVP.

Ne pas télécharger plusieurs centaines d'avis avant cette décision. Respecter
les conditions d'utilisation, les limites de requêtes et les règles de
protection des données de chaque source.
