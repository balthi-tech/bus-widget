#!/usr/bin/env python3
"""
Outil pour trouver les IDs d'arrêts IDFM près d'une adresse.

Usage:
    python find_stops.py --api-key VOTRE_CLE --lat 48.8071 --lon 2.3543 --radius 300
    python find_stops.py --api-key VOTRE_CLE --name "Kremlin-Bicêtre"

Inscrivez-vous gratuitement sur https://prim.iledefrance-mobilites.fr/
pour obtenir votre clé API.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import urllib.parse
import urllib.request


NAVITIA_BASE = "https://prim.iledefrance-mobilites.fr/marketplace/v2/navitia"


def _get(url: str, api_key: str) -> dict:
    req = urllib.request.Request(url, headers={"apiKey": api_key})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


def _siri_ref(navitia_id: str) -> str:
    """Convertit un ID Navitia stop_point en MonitoringRef SIRI."""
    # stop_point:IDFM:SP:12345678  →  STIF:StopPoint:Q:12345678:
    parts = navitia_id.split(":")
    numeric_id = parts[-1] if parts[-1].isdigit() else parts[-2]
    return f"STIF:StopPoint:Q:{numeric_id}:"


def search_by_coords(api_key: str, lat: float, lon: float, radius: int) -> None:
    """Liste les arrêts dans un rayon autour de coordonnées GPS."""
    url = (
        f"{NAVITIA_BASE}/places_nearby"
        f"?lon={lon}&lat={lat}&type[]=stop_point&count=20&distance={radius}"
    )
    data = _get(url, api_key)
    places = data.get("places_nearby", [])
    print(f"\n=== Arrêts dans un rayon de {radius} m ===\n")
    _print_stops(places, key="stop_point")


def search_by_name(api_key: str, name: str) -> None:
    """Recherche des arrêts par nom."""
    encoded = urllib.parse.quote(name)
    url = f"{NAVITIA_BASE}/places?q={encoded}&type[]=stop_point&count=20"
    data = _get(url, api_key)
    places = data.get("places", [])
    print(f"\n=== Arrêts correspondant à «{name}» ===\n")
    _print_stops(places, key="stop_point")


def _print_stops(places: list, key: str) -> None:
    if not places:
        print("Aucun arrêt trouvé.")
        return

    print(f"{'Nom':<45} {'MonitoringRef (stop_id)':<35} {'Lignes'}")
    print("-" * 110)

    for place in places:
        sp = place.get(key) or place
        nav_id = sp.get("id", "")
        label = sp.get("label") or sp.get("name", "")
        siri_ref = _siri_ref(nav_id)

        lines = []
        for route in sp.get("lines", []):
            lines.append(route.get("code", route.get("name", "")))

        print(f"{label:<45} {siri_ref:<35} {', '.join(lines)}")

    print()
    print("Copiez le `MonitoringRef` voulu dans votre configuration.yaml.")
    print()

    # Affiche aussi les LineRef
    print("=== Références de lignes (line_ref) ===\n")
    seen: set[str] = set()
    for place in places:
        sp = place.get(key) or place
        for route in sp.get("lines", []):
            line_id = route.get("id", "")
            code = route.get("code", "")
            commercial = route.get("commercial_mode", {}).get("name", "")
            if line_id not in seen:
                seen.add(line_id)
                # Navitia line ID → SIRI LineRef: line:IDFM:CXXXXX → STIF:Line::CXXXXX:
                parts = line_id.split(":")
                siri_line = f"STIF:Line::{parts[-1]}:" if parts else line_id
                print(f"  Ligne {code:<6} ({commercial:<10}) → line_ref: {siri_line}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Trouver les IDs d'arrêts IDFM pour la configuration bus_idfm."
    )
    parser.add_argument("--api-key", required=True, help="Clé API PRIM")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--name", help="Nom de l'arrêt à rechercher")
    group.add_argument("--lat", type=float, help="Latitude GPS")
    parser.add_argument("--lon", type=float, help="Longitude GPS (requis avec --lat)")
    parser.add_argument(
        "--radius", type=int, default=300, help="Rayon de recherche en mètres (défaut: 300)"
    )

    args = parser.parse_args()

    try:
        if args.name:
            search_by_name(args.api_key, args.name)
        else:
            if args.lon is None:
                parser.error("--lon est requis avec --lat")
            search_by_coords(args.api_key, args.lat, args.lon, args.radius)
    except Exception as exc:
        print(f"Erreur: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
