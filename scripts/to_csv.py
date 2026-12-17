#!/usr/bin/env python3
"""Convertit les JSON Tripadvisor de plusieurs hôtels en trois CSV consolidés."""
import csv
import json
import logging
import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
OUTPUT_DIR = BASE_DIR / "data" / "processed"
ENCODING = "utf-8-sig"
DELIMITER = ";"

HOTEL_COLUMNS = [
    "hotel_id", "hotel_name", "accommodation_type", "parent_location_id",
    "parent_geo_breadcrumbs", "address_street", "city", "state", "country",
    "postal_code", "full_address", "latitude", "longitude", "phone",
    "amenities", "rating", "num_reviews", "star_rating_tag_id", "star_rating",
    "cleanliness_rating", "location_rating", "service_rating", "value_rating",
    "ranking", "ranking_total", "ranking_localized", "main_image",
    "country_code", "hotel_url", "ranking_status", "retrieved_at",
]
REVIEW_COLUMNS = [
    "review_id", "hotel_id", "rating", "title", "text", "language",
    "created_date", "published_date", "stay_date", "trip_type", "helpful_votes",
    "reviewer_id", "reviewer_name", "reviewer_username", "reviewer_verified",
    "reviewer_contribution_count", "reviewer_hometown", "has_owner_response",
    "response_text", "response_date", "response_author", "response_connection",
    "photo_count", "review_url",
]


def first_not_none(*values):
    return next((v for v in values if v is not None), None)


def as_dict(value):
    return value if isinstance(value, dict) else {}


def csv_value(value):
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return str(value).lower()
    return value


def load_json(path):
    if not path.is_file():
        logging.error("Fichier absent : %s", path)
        return None
    try:
        if path.stat().st_size == 0:
            logging.error("Fichier vide : %s", path)
            return None
        with path.open("r", encoding="utf-8-sig") as f:
            value = json.load(f)
        if not isinstance(value, (dict, list)):
            logging.error("Format JSON inattendu : %s", path)
            return None
        return value
    except (json.JSONDecodeError, OSError) as exc:
        logging.error("Lecture impossible pour %s : %s", path, exc)
        return None


def get_details(payload):
    if not isinstance(payload, dict):
        return {}
    if isinstance(payload.get("data"), dict):
        result = payload["data"].copy()
        result.setdefault("retrieved_at", payload.get("retrieved_at"))
        return result
    return payload


def get_reviews_container(payload):
    if isinstance(payload, list):
        return {"reviews": payload}
    if not isinstance(payload, dict):
        return {}
    if isinstance(payload.get("reviews"), list):
        return payload
    data = payload.get("data")
    if isinstance(data, dict) and isinstance(data.get("reviews"), list):
        result = payload.copy()
        result["reviews"] = data["reviews"]
        result.setdefault("location_id", data.get("location_id"))
        return result
    if isinstance(data, list):
        return {"reviews": data, "location_id": payload.get("location_id")}
    return payload


def get_reviews(payload):
    items = get_reviews_container(payload).get("reviews", [])
    return [x for x in items if isinstance(x, dict)] if isinstance(items, list) else []


def normalize_criterion(name):
    value = re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower())
    return value.strip("_") or "unknown_criterion"


def hotel_row(d, hotel_id):
    coords = as_dict(d.get("coordinates"))
    address = as_dict(d.get("address"))
    contact = as_dict(d.get("contact"))
    sub = as_dict(d.get("subratings"))
    ranking = as_dict(d.get("ranking"))
    return {
        "hotel_id": hotel_id,
        "hotel_name": d.get("name"),
        "accommodation_type": d.get("accommodation_type"),
        "parent_location_id": d.get("parent_location_id"),
        "parent_geo_breadcrumbs": d.get("parent_geo_breadcrumbs"),
        "address_street": address.get("street"),
        "city": address.get("city"),
        "state": address.get("state"),
        "country": address.get("country"),
        "postal_code": address.get("postal_code"),
        "full_address": address.get("full_address"),
        "latitude": coords.get("latitude"),
        "longitude": coords.get("longitude"),
        "phone": contact.get("phone"),
        "amenities": d.get("amenities"),
        "rating": d.get("rating"),
        "num_reviews": d.get("num_reviews"),
        "star_rating_tag_id": d.get("star_rating_tag_id"),
        "star_rating": d.get("star_rating"),
        "cleanliness_rating": sub.get("cleanliness"),
        "location_rating": sub.get("location"),
        "service_rating": sub.get("service"),
        "value_rating": sub.get("value"),
        "ranking": ranking.get("rank"),
        "ranking_total": ranking.get("total"),
        "ranking_localized": ranking.get("localized"),
        "main_image": d.get("main_image"),
        "country_code": d.get("country_code"),
        "hotel_url": d.get("hotel_url"),
        "ranking_status": d.get("ranking_status"),
        "retrieved_at": d.get("retrieved_at"),
    }


def review_row(r, hotel_id):
    user = as_dict(first_not_none(r.get("user"), r.get("reviewer")))
    trip = as_dict(first_not_none(r.get("trip_info"), r.get("trip")))
    response = as_dict(first_not_none(r.get("owner_response"), r.get("company_reply")))
    photos = first_not_none(r.get("photos"), r.get("images"))
    if not isinstance(photos, list):
        photos = []
    return {
        "review_id": first_not_none(r.get("id"), r.get("review_id")),
        "hotel_id": hotel_id,
        "rating": r.get("rating"),
        "title": r.get("title"),
        "text": r.get("text"),
        "language": r.get("language"),
        "created_date": first_not_none(r.get("created_date"), r.get("published_at_date")),
        "published_date": first_not_none(r.get("published_date"), r.get("published_at_date")),
        "stay_date": first_not_none(trip.get("stay_date"), r.get("experience_date")),
        "trip_type": trip.get("trip_type"),
        "helpful_votes": first_not_none(r.get("helpful_votes"), r.get("like_count"), r.get("likes_count")),
        "reviewer_id": first_not_none(user.get("id"), user.get("reviewer_id")),
        "reviewer_name": first_not_none(user.get("display_name"), user.get("name")),
        "reviewer_username": user.get("username"),
        "reviewer_verified": user.get("is_verified"),
        "reviewer_contribution_count": first_not_none(user.get("contribution_count"), user.get("total_reviews")),
        "reviewer_hometown": user.get("hometown"),
        "has_owner_response": bool(response),
        "response_text": first_not_none(response.get("text"), response.get("message")),
        "response_date": first_not_none(response.get("published_date"), response.get("created_date"), r.get("company_reply_date")),
        "response_author": response.get("author"),
        "response_connection": response.get("connection_to_subject"),
        "photo_count": len(photos),
        "review_url": first_not_none(r.get("review_url"), r.get("review_link")),
    }


def get_review_subratings(r):
    ratings = as_dict(first_not_none(r.get("additional_ratings"), r.get("subratings")))
    result = {}
    for criterion, score in ratings.items():
        if score is not None and score != "":
            result[normalize_criterion(criterion)] = score
    return result


def write_csv(filename, rows, columns):
    try:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    except FileExistsError:
        raise RuntimeError(
            f"{OUTPUT_DIR} existe comme fichier et non comme dossier. "
            "Renomme ou supprime ce fichier avant de relancer."
        )
    with (OUTPUT_DIR / filename).open("w", newline="", encoding=ENCODING) as f:
        writer = csv.DictWriter(f, fieldnames=columns, delimiter=DELIMITER, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: csv_value(v) for k, v in row.items()})


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")
    if not RAW_DIR.is_dir():
        logging.error("Dossier raw introuvable : %s", RAW_DIR)
        return

    folders = sorted(p for p in RAW_DIR.iterdir() if p.is_dir())
    if not folders:
        logging.warning("Aucun dossier hôtel dans %s", RAW_DIR)
        return

    hotels, reviews_out, subratings_out = [], [], []
    all_criteria, seen = set(), set()
    duplicates = mismatches = missing_details = missing_reviews = 0

    for folder in folders:
        logging.info("Traitement de %s", folder.name)
        details_payload = load_json(folder / "hotel_details.json")
        reviews_payload = load_json(folder / "hotel_reviews.json")
        details = get_details(details_payload)
        reviews_container = get_reviews_container(reviews_payload)
        hotel_reviews = get_reviews(reviews_payload)

        if not details:
            missing_details += 1
        if reviews_payload is None or not hotel_reviews:
            missing_reviews += 1

        details_id = first_not_none(
            details.get("location_id"),
            details_payload.get("location_id") if isinstance(details_payload, dict) else None,
        )
        reviews_id = reviews_container.get("location_id")

        if details_id is not None and reviews_id is not None and str(details_id) != str(reviews_id):
            mismatches += 1
            logging.error("%s ignoré : location_id différent (details=%s ; reviews=%s)",
                          folder.name, details_id, reviews_id)
            continue

        hotel_id = first_not_none(details_id, reviews_id, folder.name)
        if details:
            row = hotel_row(details, hotel_id)
            hotels.append(row)
            filled = sum(v not in (None, "", [], {}) for k, v in row.items() if k != "hotel_id")
            logging.info("Informations hôtel : %d/%d champs renseignés", filled, len(HOTEL_COLUMNS)-1)
        else:
            logging.warning("%s : ligne hôtel non créée (détails absents)", folder.name)

        for review in hotel_reviews:
            rid = first_not_none(review.get("id"), review.get("review_id"))
            key = (str(hotel_id), str(rid)) if rid is not None else None
            if key is not None and key in seen:
                duplicates += 1
                continue
            if key is not None:
                seen.add(key)

            reviews_out.append(review_row(review, hotel_id))
            ratings = get_review_subratings(review)
            all_criteria.update(ratings)
            subratings_out.append({"review_id": rid, "hotel_id": hotel_id, **ratings})

        with_ratings = sum(bool(get_review_subratings(r)) for r in hotel_reviews)
        logging.info("%d avis lus ; %d avec sous-notes", len(hotel_reviews), with_ratings)

    subrating_columns = ["review_id", "hotel_id"] + sorted(all_criteria)
    write_csv("hotels.csv", hotels, HOTEL_COLUMNS)
    write_csv("reviews.csv", reviews_out, REVIEW_COLUMNS)
    write_csv("review_subratings.csv", subratings_out, subrating_columns)

    logging.info("========== BILAN ==========")
    logging.info("Dossiers examinés : %d", len(folders))
    logging.info("Hôtels exportés : %d", len(hotels))
    logging.info("Avis exportés : %d", len(reviews_out))
    logging.info("Doublons ignorés : %d", duplicates)
    logging.info("Dossiers sans détails : %d", missing_details)
    logging.info("Dossiers sans avis exploitables : %d", missing_reviews)
    logging.info("Incohérences location_id : %d", mismatches)
    logging.info("Critères détectés : %s", ", ".join(sorted(all_criteria)) or "aucun")
    logging.info("CSV enregistrés dans : %s", OUTPUT_DIR)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logging.exception("Le traitement a échoué.")
        sys.exit(1)
