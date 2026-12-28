"""Validação de bounding box, seleção automática de CRS métrico e reprojeção."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from pyproj import CRS, Transformer
from shapely import transform as shapely_transform
from shapely.geometry import Polygon
from shapely.geometry.base import BaseGeometry

# Códigos EPSG SIRGAS 2000 / UTM verificados via pyproj:
# Hemisfério Norte: zonas 18N–22N -> 31972–31976
# Hemisfério Sul:   zonas 17S–25S -> 31977–31985
SIRGAS_2000_UTM_NORTH: dict[int, int] = {zone: 31954 + zone for zone in range(18, 23)}
SIRGAS_2000_UTM_SOUTH: dict[int, int] = {zone: 31960 + zone for zone in range(17, 26)}


@dataclass(frozen=True)
class BBox:
    """Bounding box geográfico WGS84 (lon/lat)."""

    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float

    @classmethod
    def parse(cls, value: str, max_span_deg: float = 0.5) -> BBox:
        """Lê `min_lon,min_lat,max_lon,max_lat` e valida limites."""
        parts = [p.strip() for p in value.split(",")]
        if len(parts) != 4:
            raise ValueError(
                f"BBox inválido: '{value}'. Use o formato min_lon,min_lat,max_lon,max_lat."
            )
        try:
            min_lon, min_lat, max_lon, max_lat = (float(p) for p in parts)
        except ValueError as exc:
            raise ValueError(f"Coordenadas do bbox não são numéricas: '{value}'.") from exc

        if not (-180.0 <= min_lon <= 180.0 and -180.0 <= max_lon <= 180.0):
            raise ValueError("Longitude deve estar entre -180 e 180 graus.")
        if not (-90.0 <= min_lat <= 90.0 and -90.0 <= max_lat <= 90.0):
            raise ValueError("Latitude deve estar entre -90 e 90 graus.")
        if min_lon >= max_lon:
            raise ValueError("min_lon deve ser menor que max_lon.")
        if min_lat >= max_lat:
            raise ValueError("min_lat deve ser menor que max_lat.")

        span_lon = max_lon - min_lon
        span_lat = max_lat - min_lat
        if span_lon > max_span_deg or span_lat > max_span_deg:
            raise ValueError(
                f"Área muito grande ({span_lon:.3f}° × {span_lat:.3f}°). "
                f"Este protótipo limita o bbox a no máximo {max_span_deg}° por lado."
            )
        return cls(min_lon=min_lon, min_lat=min_lat, max_lon=max_lon, max_lat=max_lat)

    def center(self) -> tuple[float, float]:
        return ((self.min_lon + self.max_lon) / 2.0, (self.min_lat + self.max_lat) / 2.0)

    def to_overpass_tuple(self) -> tuple[float, float, float, float]:
        """Retorna `(south, west, north, east)` na ordem exigida pelo Overpass QL."""
        return (self.min_lat, self.min_lon, self.max_lat, self.max_lon)

    def to_string(self) -> str:
        return f"{self.min_lon:.4f},{self.min_lat:.4f},{self.max_lon:.4f},{self.max_lat:.4f}"


@dataclass(frozen=True)
class CRSSelection:
    """Metadados da projeção métrica escolhida para o DXF."""

    epsg: int
    name: str
    datum: str
    zone: int | None
    hemisphere: str | None
    source: str
    rationale: str


def _compute_utm_zone(lon: float) -> int:
    zone = int(math.floor((lon + 180.0) / 6.0)) + 1
    return max(1, min(60, zone))


def _in_sirgas_2000_region(lon: float, lat: float) -> bool:
    """Cobertura aproximada da América do Sul / Brasil onde SIRGAS 2000 é referência."""
    return -82.0 <= lon <= -30.0 and -56.0 <= lat <= 13.0


def _is_metric_projected_crs(crs: CRS) -> bool:
    if not crs.is_projected:
        return False
    if not crs.axis_info:
        return False
    unit_name = crs.axis_info[0].unit_name.lower()
    return unit_name in {"metre", "meter", "m"}


def select_crs(bbox: BBox, epsg: int | None = None) -> CRSSelection:
    """Seleciona um EPSG projetado em metros (explícito ou UTM automático)."""
    if epsg is not None:
        crs = CRS.from_epsg(epsg)
        if not _is_metric_projected_crs(crs):
            raise ValueError(
                f"EPSG:{epsg} ({crs.name}) não é um sistema projetado em metros."
            )
        datum = crs.datum.name if crs.datum else "Desconhecido"
        return CRSSelection(
            epsg=epsg,
            name=crs.name,
            datum=datum,
            zone=None,
            hemisphere=None,
            source="Explícito (--epsg)",
            rationale="CRS informado manualmente via linha de comando e validado como projetado em metros.",
        )

    center_lon, center_lat = bbox.center()
    zone = _compute_utm_zone(center_lon)
    hemisphere = "S" if center_lat < 0 else "N"

    chosen_epsg: int | None = None
    rationale: str

    if _in_sirgas_2000_region(center_lon, center_lat):
        table = SIRGAS_2000_UTM_SOUTH if hemisphere == "S" else SIRGAS_2000_UTM_NORTH
        chosen_epsg = table.get(zone)
        if chosen_epsg is not None:
            rationale = (
                f"Centro do bbox ({center_lon:.4f}, {center_lat:.4f}) na região da América do Sul/Brasil; "
                f"selecionado automaticamente SIRGAS 2000 / UTM zona {zone}{hemisphere}."
            )

    if chosen_epsg is None:
        chosen_epsg = (32700 if hemisphere == "S" else 32600) + zone
        rationale = (
            f"Centro do bbox ({center_lon:.4f}, {center_lat:.4f}); "
            f"selecionado automaticamente WGS 84 / UTM zona {zone}{hemisphere}."
        )

    crs = CRS.from_epsg(chosen_epsg)
    datum = crs.datum.name if crs.datum else "Desconhecido"
    return CRSSelection(
        epsg=chosen_epsg,
        name=crs.name,
        datum=datum,
        zone=zone,
        hemisphere=hemisphere,
        source="Automático",
        rationale=rationale,
    )


def build_transformer(epsg: int) -> Transformer:
    """Cria transformador WGS84 -> EPSG projetado garantindo ordem (lon, lat) -> (E, N)."""
    return Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)


def project_geometry(geom: BaseGeometry, transformer: Transformer) -> BaseGeometry:
    """Reprojeta uma geometria Shapely usando o transformador fornecido."""

    def _fn(coords: np.ndarray) -> np.ndarray:
        if coords.size == 0:
            return coords
        xs, ys = transformer.transform(coords[:, 0], coords[:, 1])
        out = coords.copy()
        out[:, 0] = xs
        out[:, 1] = ys
        return out

    return shapely_transform(geom, _fn)


def bbox_to_projected_polygon(
    bbox: BBox,
    transformer: Transformer,
    steps_per_edge: int = 10,
) -> Polygon:
    """Constrói o polígono de recorte projetado densificando as bordas WGS84."""
    ring_ll: list[tuple[float, float]] = []

    def _interp(a: float, b: float, t: float) -> float:
        return a + (b - a) * t

    for i in range(steps_per_edge):
        t = i / steps_per_edge
        ring_ll.append((_interp(bbox.min_lon, bbox.max_lon, t), bbox.min_lat))
    for i in range(steps_per_edge):
        t = i / steps_per_edge
        ring_ll.append((bbox.max_lon, _interp(bbox.min_lat, bbox.max_lat, t)))
    for i in range(steps_per_edge):
        t = i / steps_per_edge
        ring_ll.append((_interp(bbox.max_lon, bbox.min_lon, t), bbox.max_lat))
    for i in range(steps_per_edge):
        t = i / steps_per_edge
        ring_ll.append((bbox.min_lon, _interp(bbox.max_lat, bbox.min_lat, t)))
    ring_ll.append(ring_ll[0])

    ring_proj: list[tuple[float, float]] = [
        transformer.transform(lon, lat) for lon, lat in ring_ll
    ]
    return Polygon(ring_proj)
