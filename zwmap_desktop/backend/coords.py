"""Conversão de coordenadas WGS84 <-> SIRGAS 2000 / UTM e métricas de bbox."""

from __future__ import annotations

import math
import re
from typing import Any

from pyproj import Transformer

from zwmap_ctx.projection import BBox, build_transformer, select_crs


def latlon_to_utm(lat: float, lon: float, epsg: int | None = None) -> dict[str, Any]:
    """Converte um ponto WGS84 (lat, lon) para UTM (SIRGAS 2000 na América do Sul)."""
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        raise ValueError("Latitude deve estar entre -90 e 90; longitude entre -180 e 180.")

    probe = BBox(
        min_lon=max(-180.0, lon - 0.001),
        min_lat=max(-90.0, lat - 0.001),
        max_lon=min(180.0, lon + 0.001),
        max_lat=min(90.0, lat + 0.001),
    )
    crs = select_crs(probe, epsg=epsg)
    transformer = build_transformer(crs.epsg)
    easting, northing = transformer.transform(lon, lat)
    return {
        "lat": round(lat, 7),
        "lon": round(lon, 7),
        "epsg": crs.epsg,
        "crs_name": crs.name,
        "zone": crs.zone,
        "hemisphere": crs.hemisphere,
        "easting": round(float(easting), 2),
        "northing": round(float(northing), 2),
    }


def utm_to_latlon(easting: float, northing: float, epsg: int) -> dict[str, Any]:
    """Converte coordenadas projetadas (E, N, EPSG) para WGS84 (lat, lon)."""
    transformer = Transformer.from_crs(f"EPSG:{epsg}", "EPSG:4326", always_xy=True)
    lon, lat = transformer.transform(easting, northing)
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        raise ValueError("Resultado fora dos limites geográficos WGS84.")
    return {
        "lat": round(float(lat), 7),
        "lon": round(float(lon), 7),
        "epsg": epsg,
        "easting": round(float(easting), 2),
        "northing": round(float(northing), 2),
    }


def _dms_to_decimal(deg: float, minutes: float, seconds: float, hemi: str | None) -> float:
    sign = -1.0 if (hemi and hemi.upper() in {"S", "W", "O"}) or deg < 0 else 1.0
    val = abs(deg) + minutes / 60.0 + seconds / 3600.0
    return sign * val


def parse_coordinate_query(text: str, default_epsg: int = 31982) -> dict[str, Any] | None:
    """Interpreta entradas flexíveis de coordenadas (decimal, DMS ou UTM).

    Exemplos aceitos:
      - "-24.7232, -53.7430"
      - "-24.7232 -53.7430"
      - "24°43'23.5\"S 53°44'34.8\"W"
      - "UTM 22S 222500 7262500"
      - "EPSG:31982 222500, 7262500"
    """
    raw = text.strip()
    if not raw:
        return None

    # 1. Formato EPSG explícito: "EPSG:31982 222500, 7262500"
    epsg_match = re.match(
        r"^EPSG\s*[: ]\s*(\d{4,5})\s*[,;\s]\s*(-?\d+(?:\.\d+)?)\s*[,;\s]\s*(-?\d+(?:\.\d+)?)$",
        raw,
        flags=re.IGNORECASE,
    )
    if epsg_match:
        epsg = int(epsg_match.group(1))
        easting = float(epsg_match.group(2))
        northing = float(epsg_match.group(3))
        res = utm_to_latlon(easting, northing, epsg)
        res["format"] = "utm"
        return res

    # 2. Formato DMS: 24°43'23.5"S 53°44'34.8"W
    dms_pattern = re.compile(
        r"(-?\d{1,3})\s*[°d]\s*(\d{1,2})\s*['′m]\s*(\d{1,2}(?:\.\d+)?)\s*[\"″s]?\s*([NSEWO])?",
        flags=re.IGNORECASE,
    )
    dms_matches = dms_pattern.findall(raw)
    if len(dms_matches) == 2:
        (d1, m1, s1, h1), (d2, m2, s2, h2) = dms_matches
        v1 = _dms_to_decimal(float(d1), float(m1), float(s1), h1 or None)
        v2 = _dms_to_decimal(float(d2), float(m2), float(s2), h2 or None)
        if h1.upper() in {"E", "W", "O"} or h2.upper() in {"N", "S"}:
            lat, lon = v2, v1
        else:
            lat, lon = v1, v2
        if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0:
            res = latlon_to_utm(lat, lon)
            res["format"] = "dms"
            return res

    # 3. Formato decimal simples: "-24.7232, -53.7430"
    dec_match = re.match(
        r"^(-?\d{1,3}(?:[.,]\d+)?)\s*[,;\s]\s*(-?\d{1,3}(?:[.,]\d+)?)$",
        raw,
    )
    if dec_match:
        a = float(dec_match.group(1).replace(",", "."))
        b = float(dec_match.group(2).replace(",", "."))
        # Caso pareça par UTM em metros (ex.: 222500, 7262500)
        if abs(a) > 180 or abs(b) > 180:
            res = utm_to_latlon(a, b, default_epsg)
            res["format"] = "utm"
            return res
        if -90.0 <= a <= 90.0 and -180.0 <= b <= 180.0:
            res = latlon_to_utm(a, b)
            res["format"] = "decimal"
            return res

    # 4. Formato "UTM 22S 222500 7262500"
    utm_match = re.match(
        r"^UTM\s*(\d{1,2})\s*([NS])\s*[,;\s]\s*(\d+(?:\.\d+)?)\s*[,;\s]\s*(\d+(?:\.\d+)?)$",
        raw,
        flags=re.IGNORECASE,
    )
    if utm_match:
        zone = int(utm_match.group(1))
        hemi = utm_match.group(2).upper()
        easting = float(utm_match.group(3))
        northing = float(utm_match.group(4))
        epsg = (32700 if hemi == "S" else 32600) + zone
        if hemi == "S" and 17 <= zone <= 25:
            epsg = 31960 + zone
        elif hemi == "N" and 18 <= zone <= 22:
            epsg = 31954 + zone
        res = utm_to_latlon(easting, northing, epsg)
        res["format"] = "utm"
        return res

    return None


def describe_bbox(
    min_lon: float,
    min_lat: float,
    max_lon: float,
    max_lat: float,
    epsg: int | None = None,
) -> dict[str, Any]:
    """Calcula dimensões métricas aproximadas, área e CRS automático de um bbox WGS84."""
    bbox = BBox(
        min_lon=float(min_lon),
        min_lat=float(min_lat),
        max_lon=float(max_lon),
        max_lat=float(max_lat),
    )
    if bbox.min_lon >= bbox.max_lon or bbox.min_lat >= bbox.max_lat:
        raise ValueError("Bounding box inválido: min deve ser menor que max.")

    crs = select_crs(bbox, epsg=epsg)
    transformer = build_transformer(crs.epsg)
    x1, y1 = transformer.transform(bbox.min_lon, bbox.min_lat)
    x2, y2 = transformer.transform(bbox.max_lon, bbox.max_lat)
    x3, y3 = transformer.transform(bbox.max_lon, bbox.min_lat)
    x4, y4 = transformer.transform(bbox.min_lon, bbox.max_lat)

    width_m = (math.hypot(x3 - x1, y3 - y1) + math.hypot(x2 - x4, y2 - y4)) / 2.0
    height_m = (math.hypot(x4 - x1, y4 - y1) + math.hypot(x2 - x3, y2 - y3)) / 2.0
    area_m2 = width_m * height_m

    span_lon = bbox.max_lon - bbox.min_lon
    span_lat = bbox.max_lat - bbox.min_lat

    return {
        "bbox": [bbox.min_lon, bbox.min_lat, bbox.max_lon, bbox.max_lat],
        "bbox_string": bbox.to_string(),
        "span_lon": round(span_lon, 5),
        "span_lat": round(span_lat, 5),
        "within_export_limit": span_lon <= 0.5 and span_lat <= 0.5,
        "width_m": round(width_m, 1),
        "height_m": round(height_m, 1),
        "area_m2": round(area_m2, 1),
        "area_ha": round(area_m2 / 10_000.0, 2),
        "area_km2": round(area_m2 / 1_000_000.0, 3),
        "epsg": crs.epsg,
        "crs_name": crs.name,
        "zone": crs.zone,
        "hemisphere": crs.hemisphere,
        "rationale": crs.rationale,
    }


def describe_polygon(
    coords_wgs84: list[list[float]],
    epsg: int | None = None,
) -> dict[str, Any]:
    """Calcula bounding box, área exata, perímetro e CRS de um polígono WGS84 ([lon, lat])."""
    from shapely.geometry import Polygon

    if len(coords_wgs84) < 3:
        raise ValueError("Polígono precisa de pelo menos 3 vértices.")

    pts = [(float(c[0]), float(c[1])) for c in coords_wgs84]
    lons = [p[0] for p in pts]
    lats = [p[1] for p in pts]
    min_lon, max_lon = min(lons), max(lons)
    min_lat, max_lat = min(lats), max(lats)

    bbox = BBox(min_lon=min_lon, min_lat=min_lat, max_lon=max_lon, max_lat=max_lat)
    crs = select_crs(bbox, epsg=epsg)
    transformer = build_transformer(crs.epsg)
    proj_pts = [transformer.transform(lon, lat) for lon, lat in pts]
    poly = Polygon(proj_pts)
    if not poly.is_valid:
        poly = poly.buffer(0)

    area_m2 = float(poly.area)
    perimeter_m = float(poly.length)
    min_x, min_y, max_x, max_y = poly.bounds

    span_lon = max_lon - min_lon
    span_lat = max_lat - min_lat

    return {
        "bbox": [min_lon, min_lat, max_lon, max_lat],
        "bbox_string": bbox.to_string(),
        "vertex_count": len(pts),
        "span_lon": round(span_lon, 5),
        "span_lat": round(span_lat, 5),
        "within_export_limit": span_lon <= 0.5 and span_lat <= 0.5,
        "width_m": round(max_x - min_x, 1),
        "height_m": round(max_y - min_y, 1),
        "perimeter_m": round(perimeter_m, 1),
        "area_m2": round(area_m2, 1),
        "area_ha": round(area_m2 / 10_000.0, 2),
        "area_km2": round(area_m2 / 1_000_000.0, 3),
        "epsg": crs.epsg,
        "crs_name": crs.name,
        "zone": crs.zone,
        "hemisphere": crs.hemisphere,
        "rationale": crs.rationale,
    }
