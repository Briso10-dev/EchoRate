import os
import re
import json
import hashlib
import argparse
from datetime import datetime, timezone
from pathlib import Path

import requests


# ============================================================
# CONFIGURATION
# ============================================================

BASE_URL = "https://api.stayapi.com"
ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
CACHE_DIR = ROOT / "data" / "cache" / "stayapi"
USAGE_FILE = ROOT / "data" / "stayapi_usage.json"

REVIEWS_PER_PAGE = 20


def load_env():
    """Charge les variables du fichier .env sans écraser l'environnement."""
    env_file = ROOT / ".env"

    if not env_file.exists():
        return

    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        os.environ.setdefault(
            key.strip(),
            value.strip().strip('"').strip("'")
        )


load_env()

API_KEY = os.getenv("STAYAPI_API_KEY")
MAX_CALLS = int(os.getenv("STAYAPI_MAX_CALLS", "20"))
TARGET_HOTELS = int(os.getenv("STAYAPI_TARGET_HOTELS", "20"))
MIN_REVIEWS = int(os.getenv("STAYAPI_MIN_REVIEWS", "100"))
DESTINATION = os.getenv("STAYAPI_DESTINATION", "Sarthe")

if not API_KEY:
    raise SystemExit("Erreur : STAYAPI_API_KEY est absent du fichier .env")

if MAX_CALLS < 1 or TARGET_HOTELS < 1 or MIN_REVIEWS < 1:
    raise SystemExit("Erreur : les paramètres numériques doivent être positifs.")

HEADERS = {"X-API-Key": API_KEY}
KEY_FINGERPRINT = hashlib.sha256(API_KEY.encode()).hexdigest()[:16]

calls_this_run = 0


# ============================================================
# COMPTEUR CUMULATIF DES APPELS API
# ============================================================

def load_usage():
    """Charge le compteur. Ne le réinitialise jamais silencieusement."""
    if not USAGE_FILE.exists():
        return {}

    try:
        return json.loads(USAGE_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as error:
        raise SystemExit(
            f"Impossible de lire {USAGE_FILE}: {error}\n"
            "Le compteur n'a pas été réinitialisé pour éviter un dépassement."
        )


def save_usage(usage):
    USAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
    USAGE_FILE.write_text(
        json.dumps(usage, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )


def get_total_calls():
    usage = load_usage()
    entry = usage.get(KEY_FINGERPRINT, {})
    return int(entry.get("total_calls", 0))


def get_remaining_calls():
    return max(0, MAX_CALLS - get_total_calls())


def api_get(endpoint, params=None):
    """
    Effectue un appel API.
    Le compteur est cumulatif entre les lancements et l'appel est
    comptabilisé avant l'envoi de la requête (comportement prudent).
    Aucune nouvelle tentative automatique n'est effectuée.
    """
    global calls_this_run

    usage = load_usage()
    entry = usage.setdefault(KEY_FINGERPRINT, {"total_calls": 0})

    # Compatibilité avec un ancien fichier de suivi.
    if not isinstance(entry, dict):
        entry = {"total_calls": int(entry)}
        usage[KEY_FINGERPRINT] = entry

    total_calls = int(entry.get("total_calls", 0))

    if total_calls >= MAX_CALLS:
        raise RuntimeError("QUOTA_LOCAL_ATTEINT")

    # Comptabiliser avant la requête.
    total_calls += 1
    calls_this_run += 1

    entry["total_calls"] = total_calls
    entry["last_call_at"] = datetime.now(timezone.utc).isoformat()
    save_usage(usage)

    url = BASE_URL + endpoint

    print(
        f"\nAPI [{total_calls}/{MAX_CALLS} au total] "
        f"(cette exécution : {calls_this_run}) : {endpoint}"
    )

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            params=params,
            timeout=30
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException as error:
        print(f"Erreur API : {error}")
        return None

    except ValueError as error:
        print(f"Réponse JSON invalide : {error}")
        return None


# ============================================================
# FICHIERS JSON ET CACHE
# ============================================================

def read_json(path):
    if not path.exists():
        return None

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as error:
        print(f"Fichier illisible : {path} ({error})")
        return None


def write_json(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(content, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )


def slugify(value):
    value = value.lower().strip()
    value = re.sub(r"[^a-z0-9_-]+", "_", value)
    return value.strip("_")


def cached_api_get(cache_file, endpoint, params=None, refresh=False):
    """
    Réutilise le résultat du cache.
    Un appel API n'est fait que si le cache est absent ou si
    --refresh-search est explicitement demandé.
    """
    if not refresh:
        cached = read_json(cache_file)
        if cached is not None:
            print(f"\nCache utilisé : {cache_file.name}")
            return cached

    data = api_get(endpoint, params)

    if data is not None:
        write_json(cache_file, data)

    return data


# ============================================================
# OUTILS POUR LES AVIS
# ============================================================

def get_reviews(data):
    if not isinstance(data, dict):
        return []

    reviews = data.get("reviews")

    if reviews is None and isinstance(data.get("data"), dict):
        reviews = data["data"].get("reviews", [])

    return reviews or []


def unique_reviews(reviews):
    """Déduplique les avis à partir de leur identifiant."""
    result = []
    seen = set()

    for review in reviews:
        if not isinstance(review, dict):
            continue

        review_id = review.get("id")

        if review_id is None:
            continue

        review_id = str(review_id)

        if review_id not in seen:
            seen.add(review_id)
            result.append(review)

    return result


def get_pagination(data):
    if not isinstance(data, dict):
        return {}

    pagination = data.get("pagination")

    if pagination is None and isinstance(data.get("data"), dict):
        pagination = data["data"].get("pagination", {})

    return pagination or {}


# ============================================================
# RECHERCHE GEOGRAPHIQUE ET HOTELS
# ============================================================

def find_geo_id(refresh=False):
    destination_slug = slugify(DESTINATION)
    cache_file = CACHE_DIR / f"geo_{destination_slug}.json"

    data = cached_api_get(
        cache_file,
        "/v1/tripadvisor/geo-search",
        {"query": DESTINATION},
        refresh=refresh
    )

    if not data:
        print("Recherche géographique impossible.")
        return None

    results = data.get("results", [])

    if not results and isinstance(data.get("data"), dict):
        results = data["data"].get("results", [])

    if not results:
        print("Aucun résultat géographique.")
        return None

    print("\nRésultats géographiques :")
    for item in results:
        print(
            f"- {item.get('name')} | "
            f"{item.get('geo_type')} | "
            f"geo_id={item.get('geo_id')}"
        )

    destination_lower = DESTINATION.strip().lower()

    # Pour Sarthe, choisir le département exact.
    for item in results:
        if (
            item.get("name", "").strip().lower() == destination_lower
            and item.get("geo_type") == "DEPARTMENT"
        ):
            print(
                f"\nZone sélectionnée : "
                f"{item.get('name')} ({item.get('geo_id')})"
            )
            return item.get("geo_id")

    # Sinon, choisir le nom exact, quel que soit le type.
    for item in results:
        if item.get("name", "").strip().lower() == destination_lower:
            print(
                f"\nZone sélectionnée : "
                f"{item.get('name')} ({item.get('geo_id')})"
            )
            return item.get("geo_id")

    print("Aucun résultat géographique exact pour cette destination.")
    return None


def search_hotels(geo_id, refresh=False):
    cache_file = CACHE_DIR / f"hotels_{geo_id}.json"

    data = cached_api_get(
        cache_file,
        "/v1/tripadvisor/search",
        {
            "geo_id": geo_id,
            "limit": 50,
            "offset": 0
        },
        refresh=refresh
    )

    if not data:
        print("Recherche des hôtels impossible.")
        return None

    hotels = data.get("hotels", [])

    if not hotels and isinstance(data.get("data"), dict):
        hotels = data["data"].get("hotels", [])

    # Filtrer selon le nombre d'avis minimum demandé.
    eligible = []

    for hotel in hotels:
        try:
            review_count = int(hotel.get("review_count") or 0)
        except (TypeError, ValueError):
            review_count = 0

        if (
            review_count >= MIN_REVIEWS
            and hotel.get("location_id") is not None
        ):
            eligible.append(hotel)

    # Dédupliquer les hôtels.
    unique = {}
    for hotel in eligible:
        unique[str(hotel["location_id"])] = hotel

    return list(unique.values())


# ============================================================
# REPRISE ET COLLECTE D'UN HOTEL
# ============================================================

def collect_hotel(hotel):
    location_id = str(hotel["location_id"])
    hotel_dir = RAW_DIR / f"hotel_{location_id}"

    hotel_dir.mkdir(parents=True, exist_ok=True)

    details_file = hotel_dir / "hotel_details.json"
    reviews_file = hotel_dir / "hotel_reviews.json"

    print("\n" + "=" * 60)
    print(f"Hôtel : {hotel.get('name')}")
    print(f"ID : {location_id}")
    print("=" * 60)

    # Charger les avis agrégés existants.
    existing_data = read_json(reviews_file)
    all_reviews = unique_reviews(get_reviews(existing_data))

    # Charger les pages brutes déjà téléchargées.
    page_files = list(hotel_dir.glob("hotel_reviews_page_*.json"))
    collected_pages = set()

    for page_file in page_files:
        try:
            page_number = int(page_file.stem.split("_")[-1])
            collected_pages.add(page_number)

            page_data = read_json(page_file)
            if page_data:
                all_reviews = unique_reviews(
                    all_reviews + get_reviews(page_data)
                )
        except ValueError:
            continue

    # Compatibilité avec les anciens fichiers agrégés sans pages brutes.
    # On marque la page indiquée dans la pagination, mais on recommence
    # la recherche des pages manquantes à partir de la page 1.
    if existing_data and not page_files:
        old_page = get_pagination(existing_data).get("page")
        if old_page is not None:
            try:
                collected_pages.add(int(old_page))
            except (TypeError, ValueError):
                pass

    print(f"Avis uniques déjà présents : {len(all_reviews)}")

    if len(all_reviews) >= MIN_REVIEWS:
        print("Hôtel déjà complet : aucune collecte nécessaire.")
        return True

    # Récupérer les détails uniquement s'ils sont absents.
    details = read_json(details_file)

    if not details:
        details = api_get(
            f"/v1/tripadvisor/hotel/details/{location_id}"
        )

        if not details:
            raise RuntimeError("API_REQUEST_FAILED")

        details_data = details.get("data", {})
        returned_id = str(
            details_data.get(
                "location_id",
                details.get("location_id", "")
            )
        )

        if returned_id and returned_id != location_id:
            print("Erreur : location_id incohérent dans les détails.")
            return False

        write_json(details_file, details)

    # Reprendre à la première page non téléchargée.
    next_page = 1
    last_page_data = existing_data

    while len(all_reviews) < MIN_REVIEWS:
        while next_page in collected_pages:
            next_page += 1

        page_data = api_get(
            f"/v1/tripadvisor/hotel/reviews/{location_id}",
            {
                "page": next_page,
                "per_page": REVIEWS_PER_PAGE,
                "language": "all"
            }
        )

        if not page_data:
            raise RuntimeError("API_REQUEST_FAILED")

        returned_id = str(page_data.get("location_id", ""))

        if returned_id and returned_id != location_id:
            print("Erreur : location_id incohérent dans les avis.")
            return False

        page_reviews = get_reviews(page_data)

        if not page_reviews:
            print("Plus aucun avis disponible.")
            break

        # Sauvegarder la page brute avant de continuer.
        page_file = hotel_dir / f"hotel_reviews_page_{next_page:03d}.json"
        write_json(page_file, page_data)
        collected_pages.add(next_page)

        previous_count = len(all_reviews)
        all_reviews = unique_reviews(all_reviews + page_reviews)

        print(
            f"Page {next_page} : {len(page_reviews)} avis reçus ; "
            f"{len(all_reviews)} avis uniques au total."
        )

        if len(all_reviews) == previous_count:
            print("Cette page n'apporte aucun nouvel avis unique.")
            # Continuer vers la page suivante, sans boucle infinie.

        # Conserver les métadonnées de la dernière page téléchargée.
        last_page_data = page_data

        aggregate = dict(last_page_data)
        aggregate["reviews"] = all_reviews
        aggregate["review_count"] = len(all_reviews)
        aggregate["location_id"] = int(location_id)

        write_json(reviews_file, aggregate)

        pagination = get_pagination(page_data)
        if pagination.get("has_next") is False:
            print("Dernière page d'avis atteinte.")
            break

        next_page += 1

    print(f"Total final : {len(all_reviews)} avis uniques.")

    return len(all_reviews) >= MIN_REVIEWS


# ============================================================
# PROGRAMME PRINCIPAL
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="Collecteur automatique des hôtels et avis StayAPI."
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Affiche les hôtels sans télécharger leurs détails ni leurs avis."
    )

    parser.add_argument(
        "--refresh-search",
        action="store_true",
        help="Force une nouvelle recherche géographique et hôtelière."
    )

    args = parser.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    total_calls = get_total_calls()
    remaining_calls = max(0, MAX_CALLS - total_calls)

    print("\n" + "=" * 60)
    print("COLLECTE ECHORATE")
    print("=" * 60)
    print(f"Destination : {DESTINATION}")
    print(f"Objectif : {TARGET_HOTELS} hôtels")
    print(f"Minimum d'avis par hôtel : {MIN_REVIEWS}")
    print(f"Plafond cumulé configuré : {MAX_CALLS} appels")
    print(f"Appels déjà comptabilisés : {total_calls}")
    print(f"Appels encore autorisés : {remaining_calls}")

    if remaining_calls == 0:
        print("\nPlafond d'appels atteint. Aucun appel API ne sera effectué.")
        print("Vérifie ton solde StayAPI avant d'augmenter le plafond dans .env.")
        return

    # Compter les hôtels déjà complets.
    complete_ids = set()

    for folder in RAW_DIR.glob("hotel_*"):
        if not folder.is_dir():
            continue

        review_data = read_json(folder / "hotel_reviews.json")
        reviews = unique_reviews(get_reviews(review_data))

        if len(reviews) >= MIN_REVIEWS:
            complete_ids.add(folder.name.replace("hotel_", ""))

    print(f"\nHôtels déjà complets : {len(complete_ids)}")

    if len(complete_ids) >= TARGET_HOTELS:
        print("Objectif déjà atteint.")
        return

    try:
        # Recherche géographique (cache si disponible).
        geo_id = find_geo_id(refresh=args.refresh_search)

        if not geo_id:
            print("Impossible de déterminer la zone géographique.")
            return

        # Recherche des hôtels (cache si disponible).
        hotels = search_hotels(
            geo_id,
            refresh=args.refresh_search
        )

        if hotels is None:
            print("La recherche des hôtels a échoué.")
            return

        if not hotels:
            print("Aucun hôtel éligible trouvé.")
            return

        print(f"\nHôtels éligibles trouvés : {len(hotels)}")

        for hotel in hotels:
            print(
                f"- {hotel.get('name')} | "
                f"{hotel.get('review_count')} avis | "
                f"ID {hotel.get('location_id')}"
            )

        if args.dry_run:
            print("\nMode dry-run : aucun détail ni avis téléchargé.")
            print("Les résultats de recherche sont conservés dans le cache.")
            return

        completed = len(complete_ids)

        # Prioriser les hôtels déjà présents mais incomplets.
        existing_ids = {
            folder.name.replace("hotel_", "")
            for folder in RAW_DIR.glob("hotel_*")
            if folder.is_dir()
        }

        hotels.sort(
            key=lambda hotel: (
                0 if str(hotel["location_id"]) in existing_ids else 1
            )
        )

        for hotel in hotels:
            if completed >= TARGET_HOTELS:
                break

            location_id = str(hotel["location_id"])

            if location_id in complete_ids:
                continue

            try:
                success = collect_hotel(hotel)

            except RuntimeError as error:
                if str(error) == "QUOTA_LOCAL_ATTEINT":
                    print("\nPlafond cumulé atteint : arrêt propre.")
                    break

                if str(error) == "API_REQUEST_FAILED":
                    print("\nErreur API : arrêt de la collecte pour éviter des appels répétés.")
                    break

                raise

            if success:
                completed += 1
                complete_ids.add(location_id)

            print(
                f"\nProgression : {completed}/{TARGET_HOTELS} hôtels complets"
            )

    except RuntimeError as error:
        if str(error) == "QUOTA_LOCAL_ATTEINT":
            print("\nPlafond cumulé atteint : aucun nouvel appel autorisé.")
        else:
            raise

    finally:
        total_calls = get_total_calls()
        remaining_calls = max(0, MAX_CALLS - total_calls)

        print("\n" + "=" * 60)
        print("BILAN")
        print("=" * 60)
        print(f"Appels pendant cette exécution : {calls_this_run}")
        print(f"Appels comptabilisés au total : {total_calls}/{MAX_CALLS}")
        print(f"Appels encore autorisés : {remaining_calls}")
        print("=" * 60)

    print("\nPour convertir les données après la collecte : python to_csv.py")


if __name__ == "__main__":
    main()
