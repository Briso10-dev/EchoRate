#!/usr/bin/env python3
"""Normalize TripAdvisor raw responses into the three EchoRate MVP CSVs."""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).parents[1]
RAW = ROOT / "raw" / "tripadvisor"
OUTPUT = ROOT / "data"


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_csv(path: Path, fields: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def detail_value(payload: dict[str, Any], *names: str) -> Any:
    candidates: list[Any] = [payload]
    for key in ("hotel", "location", "data", "result"):
        value = payload.get(key)
        if isinstance(value, dict):
            candidates.append(value)
    for candidate in candidates:
        for name in names:
            if candidate.get(name) is not None:
                return candidate[name]
    return ""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("location_ids", nargs="+")
    args = parser.parse_args()
    collected_at = datetime.now(timezone.utc).isoformat()

    hotel_rows: list[dict[str, Any]] = []
    review_rows: list[dict[str, Any]] = []
    subrating_rows: list[dict[str, Any]] = []

    for location_id in args.location_ids:
        review_file = RAW / f"{location_id}.json"
        if not review_file.exists():
            parser.error(f"Réponse d'avis absente : {review_file}")
        review_payload = read_json(review_file)
        details_file = RAW / f"{location_id}_hotel_info.json"
        details = read_json(details_file) if details_file.exists() else {}
        subratings_file = RAW / f"{location_id}_subratings.json"
        subratings = read_json(subratings_file) if subratings_file.exists() else {}
        reviews = review_payload.get("reviews", [])

        hotel_rows.append(
            {
                "location_id": location_id,
                "hotel_name": detail_value(details, "name", "hotel_name", "title"),
                "city": detail_value(details, "city", "locality"),
                "country": detail_value(details, "country", "country_name"),
                "global_rating": detail_value(details, "rating", "overall_rating"),
                "total_review_count": detail_value(
                    details, "review_count", "reviews_count", "total_review_count"
                ),
                "hotel_url": detail_value(details, "url", "hotel_url"),
                "collected_at": collected_at,
            }
        )

        for review in reviews:
            trip = review.get("trip_info") or {}
            owner_response = review.get("owner_response")
            review_rows.append(
                {
                    "review_id": review.get("id", ""),
                    "location_id": location_id,
                    "rating": review.get("rating", ""),
                    "title": review.get("title", ""),
                    "text": review.get("text", ""),
                    "language": review.get("language", ""),
                    "published_date": review.get("published_date", ""),
                    "stay_date": trip.get("stay_date", ""),
                    "trip_type": trip.get("trip_type", ""),
                    "helpful_votes": review.get("helpful_votes", ""),
                    "owner_response": bool(owner_response),
                }
            )
            ratings = review.get("additional_ratings") or {}
            if ratings:
                subrating_rows.append(
                    {
                        "review_id": review.get("id", ""),
                        "location_id": location_id,
                        "value": ratings.get("value", ""),
                        "rooms": ratings.get("rooms", ""),
                        "location": ratings.get("location", ""),
                        "cleanliness": ratings.get("cleanliness", ""),
                        "service": ratings.get("service", ""),
                        "sleep_quality": ratings.get("sleep quality", ""),
                    }
                )

        # Keep the endpoint response available for future schema adjustments.
        if subratings:
            (OUTPUT / "subratings_endpoint_samples").mkdir(
                parents=True, exist_ok=True
            )
            (OUTPUT / "subratings_endpoint_samples" / f"{location_id}.json").write_text(
                json.dumps(subratings, ensure_ascii=False, indent=2), encoding="utf-8"
            )

    write_csv(
        OUTPUT / "hotel_info.csv",
        [
            "location_id",
            "hotel_name",
            "city",
            "country",
            "global_rating",
            "total_review_count",
            "hotel_url",
            "collected_at",
        ],
        hotel_rows,
    )
    write_csv(
        OUTPUT / "reviews.csv",
        [
            "review_id",
            "location_id",
            "rating",
            "title",
            "text",
            "language",
            "published_date",
            "stay_date",
            "trip_type",
            "helpful_votes",
            "owner_response",
        ],
        review_rows,
    )
    write_csv(
        OUTPUT / "sub_ratings.csv",
        [
            "review_id",
            "location_id",
            "value",
            "rooms",
            "location",
            "cleanliness",
            "service",
            "sleep_quality",
        ],
        subrating_rows,
    )
    print(f"CSV créés dans {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
