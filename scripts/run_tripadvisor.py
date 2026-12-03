#!/usr/bin/env python3
"""Run the StayAPI TripAdvisor review example for one hotel."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

import requests


API_BASE = "https://api.stayapi.com"
TRIPADVISOR_ID = re.compile(r"-d(\d+)(?:-|$)")
ROOT = Path(__file__).parents[1]


def load_local_env() -> None:
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        key, separator, value = line.partition("=")
        if separator and key.strip() == "STAYAPI_KEY" and value.strip():
            os.environ.setdefault("STAYAPI_KEY", value.strip().strip("'\""))


def parse_location_id(value: str) -> str:
    if value.isdigit():
        return value
    match = TRIPADVISOR_ID.search(value)
    if match is None:
        raise ValueError("Impossible de trouver l'identifiant TripAdvisor dans l'URL.")
    return match.group(1)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("hotel", help="Identifiant TripAdvisor ou URL de l'hôtel")
    parser.add_argument("--max-reviews", type=int, default=20)
    args = parser.parse_args()

    load_local_env()
    api_key = os.environ.get("STAYAPI_KEY")
    if not api_key:
        print("STAYAPI_KEY est absent de l'environnement.", file=sys.stderr)
        return 2
    if args.max_reviews < 1:
        parser.error("--max-reviews doit être supérieur à zéro pour ce test.")

    location_id = parse_location_id(args.hotel)
    reviews: list[dict] = []
    page = 1
    while len(reviews) < args.max_reviews:
        response = requests.get(
            f"{API_BASE}/v1/tripadvisor/hotel/reviews/{location_id}",
            params={"page": page, "per_page": min(args.max_reviews, 20)},
            headers={"X-API-Key": api_key},
            timeout=120,
        )
        response.raise_for_status()
        payload = response.json()
        batch = payload["reviews"]
        reviews.extend(batch)
        if not batch or not payload["pagination"]["has_next"]:
            break
        page += 1

    payload = {"location_id": location_id, "reviews": reviews[: args.max_reviews]}

    output_dir = ROOT / "raw" / "tripadvisor"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{location_id}.json"
    output_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Réponse enregistrée dans {output_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
