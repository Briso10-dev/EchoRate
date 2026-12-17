
#!/usr/bin/env python3
"""
Nettoyage et validation des données EchoRate.

Entrée :
    data/processed/

Sortie :
    data/clean/

Fonctionnalités :
    - Conservation de toutes les colonnes.
    - Conservation de tous les identifiants.
    - Normalisation des espaces.
    - Suppression des doublons strictement identiques.
    - Vérification des notes.
    - Vérification des formats de lignes.
    - Vérification des relations hôtels / avis / sous-notes.
    - Génération d'un rapport JSON.

Les anomalies relationnelles sont signalées, jamais supprimées.
"""

import csv
import json
import logging

from pathlib import Path
from collections import Counter


# ============================================================
# CONFIGURATION
# ============================================================

ROOT_DIR = Path(__file__).resolve().parent.parent

INPUT_DIR = ROOT_DIR / "data" / "processed"
OUTPUT_DIR = ROOT_DIR / "data" / "clean"

REPORT_FILE = OUTPUT_DIR / "cleaning_report.json"

ENCODING = "utf-8-sig"
OUTPUT_ENCODING = "utf-8-sig"
DELIMITER = ";"

RATING_MIN = 1
RATING_MAX = 5


# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


# ============================================================
# NORMALISATION
# ============================================================

def normalize_value(value):
    """Supprime les espaces inutiles sans modifier le contenu."""

    if value is None:
        return ""

    return value.replace("\ufeff", "").replace("\xa0", " ").strip()


def normalize_row(row):
    """Normalise toutes les cellules d'une ligne."""

    return [normalize_value(value) for value in row]


# ============================================================
# VALIDATION DES NOTES
# ============================================================

def validate_ratings(headers, rows):
    """
    Vérifie les colonnes contenant 'rating'.

    Les valeurs invalides sont signalées, mais conservées.
    """

    rating_columns = [
        index
        for index, header in enumerate(headers)
        if "rating" in header.lower()
        and "tag_id" not in header.lower()
    ]

    issues = []

    for index in rating_columns:

        column_name = headers[index]

        for row_number, row in enumerate(rows, start=2):

            value = row[index]

            if value == "":
                continue

            try:
                rating = float(value.replace(",", "."))

                if not RATING_MIN <= rating <= RATING_MAX:
                    issues.append({
                        "row": row_number,
                        "column": column_name,
                        "value": value,
                        "issue": "Note hors de la plage 1-5"
                    })

            except ValueError:
                issues.append({
                    "row": row_number,
                    "column": column_name,
                    "value": value,
                    "issue": "Valeur non numerique"
                })

    return issues


# ============================================================
# NETTOYAGE D'UN CSV
# ============================================================

def clean_csv(input_file, output_file):
    """Nettoie un CSV et retourne ses données nettoyées."""

    logger.info("Traitement de %s", input_file.name)

    with input_file.open(
        "r",
        encoding=ENCODING,
        newline=""
    ) as file:

        reader = csv.reader(file, delimiter=DELIMITER)

        try:
            headers = normalize_row(next(reader))
        except StopIteration:
            logger.warning("Fichier vide : %s", input_file.name)
            return None

        original_rows = [
            normalize_row(row)
            for row in reader
        ]

    initial_count = len(original_rows)

    # Détection des lignes dont le nombre de cellules est incorrect.
    malformed_rows = []

    for row_number, row in enumerate(original_rows, start=2):

        if len(row) != len(headers):
            malformed_rows.append({
                "row": row_number,
                "expected_columns": len(headers),
                "actual_columns": len(row)
            })

    # Si des lignes possèdent des colonnes supplémentaires,
    # on crée des colonnes supplémentaires pour ne perdre aucune donnée.
    max_columns = max(
        [len(headers)] + [len(row) for row in original_rows]
    )

    if max_columns > len(headers):

        for index in range(len(headers), max_columns):
            headers.append(f"extra_column_{index + 1}")

    # Toutes les lignes ont désormais la même structure.
    valid_rows = []

    for row in original_rows:

        row = row + [""] * (len(headers) - len(row))
        valid_rows.append(row)

    # Suppression des doublons strictement identiques.
    unique_rows = []
    seen_rows = set()

    for row in valid_rows:

        row_key = tuple(row)

        if row_key not in seen_rows:
            seen_rows.add(row_key)
            unique_rows.append(row)

    duplicate_count = len(valid_rows) - len(unique_rows)

    # Vérification des notes.
    rating_issues = validate_ratings(headers, unique_rows)

    # Écriture du CSV nettoyé.
    with output_file.open(
        "w",
        encoding=OUTPUT_ENCODING,
        newline=""
    ) as file:

        writer = csv.writer(
            file,
            delimiter=DELIMITER,
            quoting=csv.QUOTE_MINIMAL
        )

        writer.writerow(headers)
        writer.writerows(unique_rows)

    result = {
        "file": input_file.name,
        "output": output_file.name,
        "columns": headers,
        "initial_rows": initial_count,
        "final_rows": len(unique_rows),
        "duplicates_removed": duplicate_count,
        "malformed_rows": malformed_rows,
        "rating_issues": rating_issues
    }

    logger.info(
        "%s : %s lignes initiales, %s lignes finales, "
        "%s doublons supprimés",
        input_file.name,
        initial_count,
        len(unique_rows),
        duplicate_count
    )

    return {
        "report": result,
        "headers": headers,
        "rows": unique_rows
    }


# ============================================================
# OUTILS DE VALIDATION RELATIONNELLE
# ============================================================

def get_column(headers, rows, column_name):
    """Récupère les valeurs d'une colonne par son nom."""

    if column_name not in headers:
        return None

    index = headers.index(column_name)

    return [row[index] for row in rows]


def count_duplicates(values):
    """Compte les identifiants présents plusieurs fois."""

    non_empty_values = [
        value for value in values if value != ""
    ]

    counter = Counter(non_empty_values)

    return {
        "duplicate_groups": sum(
            1 for count in counter.values() if count > 1
        ),
        "duplicate_rows": sum(
            count - 1
            for count in counter.values()
            if count > 1
        )
    }


# ============================================================
# COHERENCE ENTRE LES TROIS CSV
# ============================================================

def validate_relationships(cleaned_files):
    """
    Vérifie les relations entre :
        hotels.csv
        reviews.csv
        review_subratings.csv

    Les lignes incohérentes sont conservées.
    """

    logger.info("Verification de la coherence entre les fichiers...")

    report = {
        "status": "not_checked",
        "checks": {}
    }

    required_files = [
        "hotels.csv",
        "reviews.csv",
        "review_subratings.csv"
    ]

    missing_files = [
        name for name in required_files
        if name not in cleaned_files
    ]

    if missing_files:

        report["status"] = "incomplete"
        report["missing_files"] = missing_files

        logger.warning(
            "Validation incomplete. Fichiers manquants : %s",
            missing_files
        )

        return report

    hotels = cleaned_files["hotels.csv"]
    reviews = cleaned_files["reviews.csv"]
    subratings = cleaned_files["review_subratings.csv"]

    # Extraction des identifiants.
    hotel_ids = get_column(
        hotels["headers"],
        hotels["rows"],
        "hotel_id"
    )

    review_ids = get_column(
        reviews["headers"],
        reviews["rows"],
        "review_id"
    )

    review_hotel_ids = get_column(
        reviews["headers"],
        reviews["rows"],
        "hotel_id"
    )

    subrating_review_ids = get_column(
        subratings["headers"],
        subratings["rows"],
        "review_id"
    )

    subrating_hotel_ids = get_column(
        subratings["headers"],
        subratings["rows"],
        "hotel_id"
    )

    if any(value is None for value in [
        hotel_ids,
        review_ids,
        review_hotel_ids,
        subrating_review_ids,
        subrating_hotel_ids
    ]):

        report["status"] = "incomplete"
        report["error"] = "Une ou plusieurs colonnes d'identifiants sont absentes."

        logger.warning(
            "Validation incomplete : colonnes d'identifiants manquantes."
        )

        return report

    # Ensembles des identifiants.
    known_hotel_ids = set(
        value for value in hotel_ids if value
    )

    known_review_ids = set(
        value for value in review_ids if value
    )

    # 1. Identifiants manquants.
    missing_hotel_ids = sum(
        1 for value in hotel_ids if not value
    )

    missing_review_ids = sum(
        1 for value in review_ids if not value
    )

    missing_review_hotel_ids = sum(
        1 for value in review_hotel_ids if not value
    )

    missing_subrating_review_ids = sum(
        1 for value in subrating_review_ids if not value
    )

    missing_subrating_hotel_ids = sum(
        1 for value in subrating_hotel_ids if not value
    )

    # 2. Doublons d'identifiants.
    duplicate_hotel_ids = count_duplicates(hotel_ids)
    duplicate_review_ids = count_duplicates(review_ids)

    # 3. Avis associés à un hôtel inexistant.
    orphan_reviews = sum(
        1
        for hotel_id in review_hotel_ids
        if hotel_id and hotel_id not in known_hotel_ids
    )

    # 4. Sous-notes associées à un avis inexistant.
    orphan_subratings_reviews = sum(
        1
        for review_id in subrating_review_ids
        if review_id and review_id not in known_review_ids
    )

    # 5. Correspondance exacte entre avis et sous-notes.
    review_pairs = {
        (review_id, hotel_id)
        for review_id, hotel_id in zip(
            review_ids,
            review_hotel_ids
        )
        if review_id and hotel_id
    }

    subrating_pairs = [
        (review_id, hotel_id)
        for review_id, hotel_id in zip(
            subrating_review_ids,
            subrating_hotel_ids
        )
        if review_id and hotel_id
    ]

    orphan_subratings_pairs = sum(
        1
        for pair in subrating_pairs
        if pair not in review_pairs
    )

    # 6. Doublons de sous-notes selon le couple
    # review_id + hotel_id.
    duplicate_subratings = count_duplicates([
        f"{review_id}|||{hotel_id}"
        for review_id, hotel_id in subrating_pairs
    ])

    # 7. Avis sans sous-notes correspondantes.
    matched_subrating_pairs = set(subrating_pairs)

    reviews_without_subratings = sum(
        1
        for pair in review_pairs
        if pair not in matched_subrating_pairs
    )

    # Construction du rapport.
    report["checks"] = {
        "hotels_count": len(hotel_ids),
        "reviews_count": len(review_ids),
        "subratings_count": len(subrating_review_ids),

        "missing_identifiers": {
            "hotel_id": missing_hotel_ids,
            "review_id": missing_review_ids,
            "review_hotel_id": missing_review_hotel_ids,
            "subrating_review_id": missing_subrating_review_ids,
            "subrating_hotel_id": missing_subrating_hotel_ids
        },

        "duplicate_hotel_ids": duplicate_hotel_ids,
        "duplicate_review_ids": duplicate_review_ids,
        "duplicate_subratings": duplicate_subratings,

        "orphan_reviews": orphan_reviews,
        "orphan_subratings_reviews": orphan_subratings_reviews,
        "orphan_subratings_pairs": orphan_subratings_pairs,

        "reviews_without_subratings": reviews_without_subratings
    }

    # Le statut est déterminé par les anomalies détectées.
    checks = report["checks"]

    has_anomalies = any([
        any(checks["missing_identifiers"].values()),
        checks["duplicate_hotel_ids"]["duplicate_groups"] > 0,
        checks["duplicate_review_ids"]["duplicate_groups"] > 0,
        checks["duplicate_subratings"]["duplicate_groups"] > 0,
        checks["orphan_reviews"] > 0,
        checks["orphan_subratings_reviews"] > 0,
        checks["orphan_subratings_pairs"] > 0
    ])

    report["status"] = (
        "anomalies_detected"
        if has_anomalies
        else "passed"
    )

    if report["status"] == "passed":
        logger.info("Coherence relationnelle validee.")
    else:
        logger.warning(
            "Des anomalies relationnelles ont ete detectees."
        )

    return report


# ============================================================
# PIPELINE COMPLET
# ============================================================

def clean_all():
    """Nettoie les CSV puis vérifie leur cohérence globale."""

    if not INPUT_DIR.exists():
        logger.error("Dossier introuvable : %s", INPUT_DIR)
        return

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    csv_files = sorted(INPUT_DIR.glob("*.csv"))

    if not csv_files:
        logger.warning("Aucun fichier CSV trouve dans %s", INPUT_DIR)
        return

    logger.info("%s fichier(s) CSV trouve(s).", len(csv_files))

    report = {
        "input_directory": str(INPUT_DIR),
        "output_directory": str(OUTPUT_DIR),
        "files": [],
        "relationships": {}
    }

    cleaned_files = {}

    for input_file in csv_files:

        output_file = OUTPUT_DIR / input_file.name

        try:
            result = clean_csv(input_file, output_file)

            if result is not None:

                report["files"].append(result["report"])

                cleaned_files[input_file.name] = {
                    "headers": result["headers"],
                    "rows": result["rows"]
                }

        except (OSError, csv.Error, UnicodeError) as error:

            logger.exception(
                "Erreur pendant le traitement de %s : %s",
                input_file.name,
                error
            )

            report["files"].append({
                "file": input_file.name,
                "error": str(error)
            })

    # Vérification globale des relations.
    report["relationships"] = validate_relationships(
        cleaned_files
    )

    # Génération du rapport JSON.
    with REPORT_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            ensure_ascii=False,
            indent=4
        )

    logger.info("Nettoyage termine.")
    logger.info("Resultats : %s", OUTPUT_DIR)
    logger.info("Rapport : %s", REPORT_FILE)


# ============================================================
# POINT D'ENTREE
# ============================================================

if __name__ == "__main__":
    clean_all()
