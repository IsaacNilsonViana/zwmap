"""Busca de localidades via Nominatim (OpenStreetMap)."""

from __future__ import annotations

from typing import Any

import requests

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "zwmap-desktop/0.1 (local CAD/GIS desktop app; OpenStreetMap)"


def search_places(query: str, limit: int = 6) -> list[dict[str, Any]]:
    """Pesquisa endereços, cidades e localidades públicas usando Nominatim."""
    cleaned = query.strip()
    if len(cleaned) < 2:
        return []

    params = {
        "q": cleaned,
        "format": "jsonv2",
        "addressdetails": 1,
        "limit": max(1, min(10, int(limit))),
        "accept-language": "pt-BR,pt;q=0.9,en;q=0.6",
    }
    headers = {"User-Agent": USER_AGENT}
    resp = requests.get(NOMINATIM_URL, params=params, headers=headers, timeout=12)
    resp.raise_for_status()
    items = resp.json()

    results: list[dict[str, Any]] = []
    for item in items:
        try:
            lat = float(item["lat"])
            lon = float(item["lon"])
        except (KeyError, TypeError, ValueError):
            continue

        raw_bbox = item.get("boundingbox")
        bbox_wgs84: list[float] | None = None
        if isinstance(raw_bbox, list) and len(raw_bbox) == 4:
            try:
                south, north, west, east = (float(x) for x in raw_bbox)
                bbox_wgs84 = [west, south, east, north]
            except (TypeError, ValueError):
                bbox_wgs84 = None

        results.append(
            {
                "name": item.get("name") or item.get("display_name", "").split(",")[0].strip(),
                "display_name": item.get("display_name", ""),
                "lat": lat,
                "lon": lon,
                "bbox": bbox_wgs84,
                "type": item.get("type") or item.get("class") or "local",
            }
        )
    return results
