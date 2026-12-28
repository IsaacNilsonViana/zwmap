"""Consulta pública ao OpenStreetMap via Overpass API ou leitura de fixture JSON offline."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from zwmap_ctx.projection import BBox

DEFAULT_OVERPASS_ENDPOINTS: tuple[str, ...] = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
)

USER_AGENT = "zwmap-ctx/0.1 (local CAD context prototype; OpenStreetMap ODbL)"


@dataclass(frozen=True)
class FetchResult:
    """Resultado bruto da consulta OSM ou fixture local."""

    data: dict[str, Any]
    endpoint: str
    fetched_at_iso: str
    element_count: int
    is_offline: bool = False


def build_overpass_query(bbox: BBox, timeout: int = 60) -> str:
    """Monta query Overpass QL apenas para as camadas de contexto desejadas."""
    s, w, n, e = bbox.to_overpass_tuple()
    box = f"{s:.7f},{w:.7f},{n:.7f},{e:.7f}"
    return f"""[out:json][timeout:{timeout}];
(
  way["highway"]({box});
  way["building"]({box});
  relation["building"]({box});
  way["waterway"]({box});
  way["natural"="water"]({box});
  relation["natural"="water"]({box});
  way["landuse"~"^(reservoir|basin)$"]({box});
  relation["landuse"~"^(reservoir|basin)$"]({box});
  way["waterway"~"^(riverbank|dock)$"]({box});
  relation["waterway"~"^(riverbank|dock)$"]({box});
  way["water"]({box});
  relation["water"]({box});
  way["leisure"~"^(park|garden|nature_reserve|recreation_ground|common)$"]({box});
  relation["leisure"~"^(park|garden|nature_reserve|recreation_ground|common)$"]({box});
  way["landuse"~"^(forest|grass|meadow|orchard|village_green|recreation_ground|greenfield)$"]({box});
  relation["landuse"~"^(forest|grass|meadow|orchard|village_green|recreation_ground|greenfield)$"]({box});
  way["natural"~"^(wood|grassland|scrub|heath|wetland)$"]({box});
  relation["natural"~"^(wood|grassland|scrub|heath|wetland)$"]({box});
  way["boundary"="administrative"]({box});
);
out geom;
"""


def fetch_osm_data(
    bbox: BBox,
    overpass_url: str | None = None,
    timeout: int = 60,
) -> FetchResult:
    """Busca elementos OSM públicos via Overpass com fallback entre servidores públicos."""
    query = build_overpass_query(bbox, timeout=timeout)
    endpoints = (overpass_url,) if overpass_url else DEFAULT_OVERPASS_ENDPOINTS
    errors: list[str] = []

    headers = {"User-Agent": USER_AGENT}
    for endpoint in endpoints:
        try:
            response = requests.post(
                endpoint,
                data={"data": query},
                headers=headers,
                timeout=timeout + 15,
            )
            if response.status_code in {429, 502, 503, 504}:
                errors.append(f"{endpoint}: HTTP {response.status_code}")
                continue
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or "elements" not in payload:
                errors.append(f"{endpoint}: resposta JSON inesperada sem 'elements'")
                continue
            now_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
            return FetchResult(
                data=payload,
                endpoint=endpoint,
                fetched_at_iso=now_iso,
                element_count=len(payload.get("elements", [])),
                is_offline=False,
            )
        except (requests.RequestException, ValueError) as exc:
            errors.append(f"{endpoint}: {exc}")

    joined = "; ".join(errors)
    raise RuntimeError(f"Não foi possível obter dados do OpenStreetMap via Overpass. Tentativas: {joined}")


def load_osm_json(path: Path) -> FetchResult:
    """Carrega um arquivo JSON no formato Overpass (`out geom`) para uso offline/testes."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or "elements" not in payload:
        raise ValueError(f"Arquivo '{path}' não está no formato JSON esperado do Overpass ('elements').")
    timestamp = payload.get("osm3s", {}).get("timestamp_osm_base") or datetime.now(
        timezone.utc
    ).astimezone().isoformat(timespec="seconds")
    return FetchResult(
        data=payload,
        endpoint=f"offline:{path}",
        fetched_at_iso=str(timestamp),
        element_count=len(payload.get("elements", [])),
        is_offline=True,
    )


def save_osm_json(data: dict[str, Any], path: Path) -> Path:
    """Salva o JSON bruto da consulta para reprodutibilidade ou inspeção."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
