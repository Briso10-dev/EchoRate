# EchoRate – Contrat API v1 (MVP)

## Conventions
- Base URL : `/api/v1`, format JSON UTF-8, dates ISO 8601 (UTC).
- Auth : `Authorization: Bearer <token>` sur tous les endpoints sauf `/auth/login`.
- Identifiant d'hôtel : `location_id` (string, identifiant TripAdvisor).
- Échelles : `satisfaction` sur 5, `echorate` sur 100.
- Une valeur non calculable vaut `null` (jamais 0).
- Erreur : `{ "error": { "code": "HOTEL_NOT_FOUND", "message": "..." } }`
  - 401 `UNAUTHORIZED` · 404 `HOTEL_NOT_FOUND` · 409 `NO_DATA_YET` (hôtel sans score calculé)

## 1. POST /auth/login
Requête :
```json
{ "email": "gerant@exemple.fr", "password": "********" }
```
Réponse 200 :
```json
{ "token": "eyJ...", "expires_in": 3600, "manager": { "id": "m1", "name": "Hôtel Exemple SA" } }
```

## 2. GET /hotels
Liste des établissements du gérant (sélecteur multi-hôtels).
```json
{
  "hotels": [
    { "location_id": "187686", "name": "The Savoy", "city": "London", "country": "United Kingdom" },
    { "location_id": "1236515", "name": "Hôtel Exemple", "city": "Le Mans", "country": "France" }
  ]
}
```

## 3. GET /hotels/{location_id}/kpis  (les 3 KPI du MVP)
```json
{
  "hotel": { "location_id": "187686", "name": "The Savoy", "city": "London", "country": "United Kingdom" },
  "computed_at": "2026-12-03T10:00:00Z",
  "kpis": {
    "review_count": {
      "analyzed": 1284,
      "tripadvisor_total": 1310,
      "last_12_months": 214,
      "delta_12_months_pct": 20.0,
      "per_month": [
        { "month": "2025-11", "count": 17 },
        { "month": "2025-12", "count": 14 }
      ]
    },
    "satisfaction": {
      "value": 4.3,
      "tripadvisor_rating": 4.2,
      "delta_6_months": 0.2,
      "detractors_pct": 19.0,
      "distribution": { "5": 57.0, "4": 24.0, "3": 12.0, "2": 4.0, "1": 3.0 },
      "based_on_last_12_months": 214
    },
    "echorate": {
      "value": 77.0,
      "interval_low": 72.0,
      "interval_high": 81.0,
      "delta_previous_quarter": 3.0,
      "level": "bon"
    }
  }
}
```
Règles : `level` ∈ `critique` (< 65), `a_surveiller` (65 à 79), `bon` (≥ 80, au seuil à confirmer par l'équipe). `distribution` en pourcentages (somme = 100). `per_month` : 12 mois glissants, mois sans avis = `count: 0`.

## 4. GET /hotels/{location_id}/echorate/history?months=6  (évolution du score)
```json
{
  "location_id": "187686",
  "points": [
    { "month": "2026-06", "echorate": 74.1, "review_count": 18 },
    { "month": "2026-07", "echorate": 75.0, "review_count": 21 }
  ]
}
```

## 5. GET /hotels/{location_id}/echorate/breakdown  (score explicable)
```json
{
  "location_id": "187686",
  "echorate": 77.0,
  "formula": { "alpha": 0.4, "half_life_months": 12 },
  "top_reviews": [
    { "review_id": "r1", "published_date": "2026-11-10", "rating": 5,
      "review_score": 90.0, "weight": 0.97, "contribution_pct": 0.4 }
  ]
}
```

## Statut
| Endpoint | MVP | Responsable |
|---|---|---|
| 1, 2, 3 | Oui | ML/Backend |
| 4, 5 | Après le MVP | ML/Backend |
