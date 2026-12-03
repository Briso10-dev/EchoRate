#!/usr/bin/env python3
"""Fetch TripAdvisor hotel details and subratings for selected hotels."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import requests


API_BASE = "https://api.stayapi.com"
ROOT = Path(__file__).parents[1]


def load_local_env() -> None:
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        key, separator, value = line.partition("=")
        if separator and key.strip() == "STAYAPI_KEY" and value.strip():
            os.environ.setdefault("STAYAPI_KEY", value.strip().strip("'\""))


def fetch(path: str, api_key: str) -> dict:
    response = requests.get(
        f"{API_BASE}{path}",
        headers={"X-API-Key": api_key},
        timeout=120,
    )
    response.raise_for_status()
    return response.json()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("location_ids", nargs="+", help="TripAdvisor location IDs")
    args = parser.parse_args()

    load_local_env()
    api_key = os.environ.get("STAYAPI_KEY", "").strip()
    if not api_key:
        parser.error("Configurez STAYAPI_KEY dans l'environnement ou source-comparison/.env.")

    output_dir = ROOT / "raw" / "tripadvisor"
    output_dir.mkdir(parents=True, exist_ok=True)
    for location_id in args.location_ids:
        details = fetch(f"/v1/tripadvisor/hotel/details/{location_id}", api_key)
        subratings = fetch(
            f"/v1/tripadvisor/hotel/subratings/{location_id}", api_key
        )
        (output_dir / f"{location_id}_hotel_info.json").write_text(
            json.dumps(details, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (output_dir / f"{location_id}_subratings.json").write_text(
            json.dumps(subratings, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"{location_id}: détails et sous-notes enregistrés")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
