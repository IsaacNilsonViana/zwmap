"""Classificação, reprojeção, recorte, limpeza, derivação de quadras e rótulos OSM."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from shapely import union_all
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import linemerge, polygonize, unary_union
from shapely.validation import make_valid

from zwmap_ctx.layers import (
    ALL_LAYERS,
    BLOCK_DERIVATION_HIGHWAYS,
    EXCLUDED_HIGHWAY_VALUES,
    GREEN_LANDUSE,
    GREEN_LEISURE,
    GREEN_NATURAL,
    LAYER_AREA_VERDE,
    LAYER_EDIFICACOES,
    LAYER_HIDRO_AREA,
    LAYER_HIDRO_LINHA,
    LAYER_LIMITES,
    LAYER_QUADRAS_APROX,
    LAYER_TEXTOS,
    LAYER_VIAS_EIXO,
    LAYER_VIAS_NOME,
    PATH_HIGHWAY_VALUES,
    ROAD_CORRIDOR_WIDTHS_M,
    WATER_AREA_LANDUSE,
    WATER_AREA_WATERWAY,
)
from zwmap_ctx.projection import BBox, bbox_to_projected_polygon, build_transformer, project_geometry


@dataclass(frozen=True)
class LabelItem:
    """Rótulo textual derivado exclusivamente de tag `name` real do OSM."""

    text: str
    x: float
    y: float
    angle_deg: float
    height: float | None = None
    category: str = "street"


@dataclass
class ProcessingStats:
    """Métricas de limpeza e qualidade coletadas durante a normalização."""

    elements_skipped: int = 0
    tiny_polygons_removed: int = 0
    tiny_lines_removed: int = 0
    duplicates_removed: int = 0
    total_street_segments: int = 0
    unnamed_street_segments: int = 0
    labels_suppressed_duplicates: int = 0
    block_derivation_note: str = "Não executada."


@dataclass
class NormalizedContext:
    """Geometrias e textos prontos para gravação no DXF."""

    clip_polygon: Polygon
    polygons_by_layer: dict[str, list[Polygon]] = field(default_factory=dict)
    lines_by_layer: dict[str, list[LineString]] = field(default_factory=dict)
    labels_by_layer: dict[str, list[LabelItem]] = field(default_factory=dict)
    road_corridors: list[Polygon] = field(default_factory=list)
    footpath_lines: list[LineString] = field(default_factory=list)
    stats: ProcessingStats = field(default_factory=ProcessingStats)


def classify_osm_tags(tags: dict[str, str], is_closed: bool) -> tuple[str, str] | None:
    """Classifica tags OSM em `(layer_name, 'polygon' | 'line')` ou `None`."""
    if not tags:
        return None

    building = tags.get("building")
    if building and building.lower() != "no":
        return (LAYER_EDIFICACOES, "polygon")

    # Água em área (antes de waterway linear para capturar riverbank/dock)
    natural = tags.get("natural", "").lower()
    landuse = tags.get("landuse", "").lower()
    waterway = tags.get("waterway", "").lower()
    leisure = tags.get("leisure", "").lower()

    if (
        natural == "water"
        or landuse in WATER_AREA_LANDUSE
        or waterway in WATER_AREA_WATERWAY
        or ("water" in tags and is_closed)
    ):
        return (LAYER_HIDRO_AREA, "polygon")

    if waterway and waterway not in WATER_AREA_WATERWAY:
        return (LAYER_HIDRO_LINHA, "line")

    highway = tags.get("highway", "").lower()
    if highway and highway not in EXCLUDED_HIGHWAY_VALUES:
        return (LAYER_VIAS_EIXO, "line")

    if leisure in GREEN_LEISURE or landuse in GREEN_LANDUSE or natural in GREEN_NATURAL:
        return (LAYER_AREA_VERDE, "polygon")

    if tags.get("boundary", "").lower() == "administrative":
        return (LAYER_LIMITES, "line")

    return None


def _coords_from_geom_list(geom_list: list[dict[str, Any]] | None) -> list[tuple[float, float]]:
    if not geom_list:
        return []
    coords: list[tuple[float, float]] = []
    for pt in geom_list:
        lon = pt.get("lon")
        lat = pt.get("lat")
        if lon is None or lat is None:
            continue
        coords.append((float(lon), float(lat)))
    return coords


def _is_closed_coords(coords: list[tuple[float, float]]) -> bool:
    return len(coords) >= 4 and coords[0] == coords[-1]


def _repair_geometry(geom: BaseGeometry) -> BaseGeometry:
    if geom.is_empty:
        return geom
    if not geom.is_valid:
        geom = make_valid(geom)
    return geom


def _extract_polygons(geom: BaseGeometry) -> list[Polygon]:
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, MultiPolygon):
        return list(geom.geoms)
    if hasattr(geom, "geoms"):
        out: list[Polygon] = []
        for sub in geom.geoms:
            out.extend(_extract_polygons(sub))
        return out
    return []


def _extract_lines(geom: BaseGeometry) -> list[LineString]:
    if geom.is_empty:
        return []
    if isinstance(geom, LineString):
        return [geom]
    if isinstance(geom, MultiLineString):
        return list(geom.geoms)
    if hasattr(geom, "geoms"):
        out: list[LineString] = []
        for sub in geom.geoms:
            out.extend(_extract_lines(sub))
        return out
    return []


def _build_way_geometry(coords: list[tuple[float, float]], geom_kind: str) -> BaseGeometry | None:
    if geom_kind == "polygon":
        if len(coords) < 3:
            return None
        ring = list(coords)
        if ring[0] != ring[-1]:
            ring.append(ring[0])
        if len(ring) < 4:
            return None
        poly = Polygon(ring)
        poly = _repair_geometry(poly)
        return poly if not poly.is_empty else None
    else:
        if len(coords) < 2:
            return None
        line = LineString(coords)
        return line if not line.is_empty and line.length > 0 else None


def _build_relation_polygons(members: list[dict[str, Any]] | None) -> list[Polygon]:
    if not members:
        return []
    outer_lines: list[LineString] = []
    inner_lines: list[LineString] = []
    direct_outers: list[Polygon] = []
    direct_inners: list[Polygon] = []

    for member in members:
        if member.get("type") != "way":
            continue
        coords = _coords_from_geom_list(member.get("geometry"))
        if len(coords) < 2:
            continue
        role = member.get("role", "outer")
        if role == "inner":
            if _is_closed_coords(coords):
                poly = _repair_geometry(Polygon(coords))
                direct_inners.extend(_extract_polygons(poly))
            else:
                inner_lines.append(LineString(coords))
        else:
            if _is_closed_coords(coords):
                poly = _repair_geometry(Polygon(coords))
                direct_outers.extend(_extract_polygons(poly))
            else:
                outer_lines.append(LineString(coords))

    outers = list(direct_outers)
    if outer_lines:
        outers.extend(list(polygonize(unary_union(outer_lines))))

    inners = list(direct_inners)
    if inner_lines:
        inners.extend(list(polygonize(unary_union(inner_lines))))

    if not outers:
        return []

    if inners:
        holes_union = unary_union(inners)
        result: list[Polygon] = []
        for outer in outers:
            cleaned = _repair_geometry(outer.difference(holes_union))
            result.extend(_extract_polygons(cleaned))
        return result
    return outers


def _quantize_pt(pt: tuple[float, float], step: float = 0.05) -> tuple[int, int]:
    return (round(pt[0] / step), round(pt[1] / step))


def _line_dedupe_key(line: LineString) -> tuple[tuple[int, int], ...]:
    pts = tuple(_quantize_pt((c[0], c[1])) for c in line.coords)
    rev = tuple(reversed(pts))
    return pts if pts <= rev else rev


def _ring_canonical_key(coords: Any) -> tuple[tuple[int, int], ...]:
    pts = [_quantize_pt((c[0], c[1])) for c in coords]
    if len(pts) >= 2 and pts[0] == pts[-1]:
        pts = pts[:-1]
    if not pts:
        return ()
    candidates = []
    for seq in (pts, list(reversed(pts))):
        min_idx = min(range(len(seq)), key=lambda i: seq[i])
        rotated = tuple(seq[min_idx:] + seq[:min_idx])
        candidates.append(rotated)
    return min(candidates)


def _polygon_dedupe_key(poly: Polygon) -> tuple[Any, ...]:
    ext = _ring_canonical_key(poly.exterior.coords)
    holes = tuple(sorted(_ring_canonical_key(r.coords) for r in poly.interiors))
    return (ext, holes)


def _normalize_name(raw_name: str) -> str:
    return " ".join(raw_name.strip().split()).casefold()


def _normalize_angle_deg(dx: float, dy: float) -> float:
    angle = math.degrees(math.atan2(dy, dx))
    while angle > 90.0:
        angle -= 180.0
    while angle <= -90.0:
        angle += 180.0
    return angle


def _midpoint_and_angle(line: LineString, fraction: float = 0.5) -> tuple[float, float, float]:
    dist = line.length * fraction
    pt = line.interpolate(dist)
    delta = max(0.5, min(5.0, line.length * 0.05))
    p1 = line.interpolate(max(0.0, dist - delta))
    p2 = line.interpolate(min(line.length, dist + delta))
    angle = _normalize_angle_deg(p2.x - p1.x, p2.y - p1.y)
    return (float(pt.x), float(pt.y), angle)


def _is_too_close(x: float, y: float, existing: list[tuple[float, float]], min_dist: float) -> bool:
    min_dist_sq = min_dist * min_dist
    for ex, ey in existing:
        dx = x - ex
        dy = y - ey
        if dx * dx + dy * dy < min_dist_sq:
            return True
    return False


def _merge_lines(segments: list[LineString]) -> list[LineString]:
    if not segments:
        return []
    unioned = unary_union(segments)
    parts = _extract_lines(unioned)
    if len(parts) <= 1:
        return parts
    return _extract_lines(linemerge(parts))


def _generate_street_labels(
    named_street_lines: dict[str, tuple[str, list[LineString]]],
    stats: ProcessingStats,
    min_spacing_m: float = 120.0,
) -> list[LabelItem]:
    labels: list[LabelItem] = []
    for _norm, (display_name, segments) in sorted(named_street_lines.items()):
        if not segments:
            continue
        parts = _merge_lines(segments)
        # Prioriza trechos mais longos para evitar texto em pontas residuais
        parts.sort(key=lambda ln: ln.length, reverse=True)
        placed_coords: list[tuple[float, float]] = []

        for part in parts:
            if part.length < 15.0 and placed_coords:
                stats.labels_suppressed_duplicates += 1
                continue
            if part.length > 400.0:
                num_labels = max(2, min(4, int(part.length // 250.0)))
                fractions = [(i + 0.5) / num_labels for i in range(num_labels)]
            else:
                fractions = [0.5]

            for frac in fractions:
                x, y, angle = _midpoint_and_angle(part, frac)
                if _is_too_close(x, y, placed_coords, min_spacing_m):
                    stats.labels_suppressed_duplicates += 1
                    continue
                placed_coords.append((x, y))
                labels.append(LabelItem(text=display_name, x=x, y=y, angle_deg=angle))
    return labels


def _generate_feature_labels(
    named_polygons: dict[str, tuple[str, str, list[Polygon]]],
    named_lines: dict[str, tuple[str, list[LineString]]],
    stats: ProcessingStats,
    min_spacing_m: float = 150.0,
) -> list[LabelItem]:
    labels: list[LabelItem] = []
    placed_by_name: dict[str, list[tuple[float, float]]] = {}

    for norm_name, (display_name, category, polys) in sorted(named_polygons.items()):
        polys_sorted = sorted(polys, key=lambda p: p.area, reverse=True)
        placed = placed_by_name.setdefault(norm_name, [])
        for poly in polys_sorted:
            if poly.area < 40.0 and placed:
                stats.labels_suppressed_duplicates += 1
                continue
            pt = poly.representative_point()
            if _is_too_close(float(pt.x), float(pt.y), placed, min_spacing_m):
                stats.labels_suppressed_duplicates += 1
                continue
            placed.append((float(pt.x), float(pt.y)))
            labels.append(
                LabelItem(
                    text=display_name,
                    x=float(pt.x),
                    y=float(pt.y),
                    angle_deg=0.0,
                    category=category,
                )
            )

    for norm_name, (display_name, lines) in sorted(named_lines.items()):
        parts = sorted(_merge_lines(lines), key=lambda ln: ln.length, reverse=True)
        placed = placed_by_name.setdefault(norm_name, [])
        for part in parts:
            if part.length < 30.0 and placed:
                stats.labels_suppressed_duplicates += 1
                continue
            x, y, angle = _midpoint_and_angle(part, 0.5)
            if _is_too_close(x, y, placed, min_spacing_m):
                stats.labels_suppressed_duplicates += 1
                continue
            placed.append((x, y))
            labels.append(
                LabelItem(
                    text=display_name,
                    x=x,
                    y=y,
                    angle_deg=angle,
                    category="water_line",
                )
            )

    return labels


def _build_road_corridors(
    typed_streets: list[tuple[str, LineString]],
    clip_polygon: Polygon,
    simplify_tolerance: float = 0.25,
) -> list[Polygon]:
    """Gera faixas viárias unificadas (estilo mapa) com cruzamentos contínuos."""
    buffers: list[BaseGeometry] = []
    for highway_val, line in typed_streets:
        width = ROAD_CORRIDOR_WIDTHS_M.get(highway_val)
        if not width or line.is_empty:
            continue
        radius = width * 0.5
        buf = line.buffer(radius, quad_segs=6, cap_style=1, join_style=1)
        if not buf.is_empty:
            buffers.append(buf)
    if not buffers:
        return []
    merged = _repair_geometry(union_all(buffers))
    clipped = _repair_geometry(merged.intersection(clip_polygon))
    corridors: list[Polygon] = []
    for poly in _extract_polygons(clipped):
        if simplify_tolerance > 0:
            poly = _repair_geometry(poly.simplify(simplify_tolerance, preserve_topology=True))
        for sub in _extract_polygons(poly):
            if sub.area >= 4.0:
                corridors.append(sub)
    return corridors


def _derive_approximate_blocks(
    street_lines: list[LineString],
    water_polygons: list[Polygon],
    clip_polygon: Polygon,
    simplify_tolerance: float,
    min_area: float,
    stats: ProcessingStats,
) -> list[Polygon]:
    if len(street_lines) < 3:
        stats.block_derivation_note = (
            "Malha viária insuficiente para formar polígonos fechados (< 3 trechos elegíveis)."
        )
        return []

    noded = union_all(street_lines, grid_size=0.05)
    faces = list(polygonize(noded))
    if not faces:
        stats.block_derivation_note = (
            "Nenhuma face fechada encontrada pela malha viária dentro do recorte."
        )
        return []

    water_union = unary_union(water_polygons) if water_polygons else None
    blocks: list[Polygon] = []
    seen_keys: set[tuple[Any, ...]] = set()
    rejected_area = 0
    rejected_shape = 0
    rejected_water = 0

    for face in faces:
        if face.is_empty:
            continue
        clipped = _repair_geometry(face.intersection(clip_polygon))
        for poly in _extract_polygons(clipped):
            area = poly.area
            if area < max(500.0, min_area) or area > 250_000.0:
                rejected_area += 1
                continue
            perimeter = poly.length
            if perimeter <= 0:
                rejected_shape += 1
                continue
            compactness = (4.0 * math.pi * area) / (perimeter * perimeter)
            if compactness < 0.08:
                rejected_shape += 1
                continue
            if water_union is not None and not water_union.is_empty:
                overlap_area = poly.intersection(water_union).area
                if overlap_area / area >= 0.6:
                    rejected_water += 1
                    continue

            if simplify_tolerance > 0:
                poly = poly.simplify(simplify_tolerance, preserve_topology=True)
                poly = _repair_geometry(poly)
            for sub in _extract_polygons(poly):
                if sub.area < max(500.0, min_area):
                    continue
                key = _polygon_dedupe_key(sub)
                if key in seen_keys:
                    stats.duplicates_removed += 1
                    continue
                seen_keys.add(key)
                blocks.append(sub)

    if not blocks:
        stats.block_derivation_note = (
            f"{len(faces)} face(s) gerada(s), todas filtradas "
            f"(área: {rejected_area}, forma: {rejected_shape}, sobreposição água: {rejected_water})."
        )
    else:
        stats.block_derivation_note = (
            f"{len(faces)} face(s) analisada(s), {len(blocks)} mantida(s) "
            f"(rejeitadas — área: {rejected_area}, forma: {rejected_shape}, água: {rejected_water})."
        )
    return blocks


def normalize_osm_data(
    elements: list[dict[str, Any]],
    bbox: BBox,
    epsg: int,
    simplify_tolerance: float = 0.5,
    min_area: float = 4.0,
    min_length: float = 1.0,
    derive_blocks: bool = True,
    clip_polygon_wgs84: list[tuple[float, float]] | None = None,
) -> NormalizedContext:
    """Converte elementos brutos do Overpass em geometrias e textos projetados, limpos e recortados."""
    transformer = build_transformer(epsg)
    if clip_polygon_wgs84 and len(clip_polygon_wgs84) >= 3:
        raw_poly = Polygon(clip_polygon_wgs84)
        projected_clip = _repair_geometry(project_geometry(raw_poly, transformer))
        extracted = _extract_polygons(projected_clip)
        clip_polygon = max(extracted, key=lambda p: p.area) if extracted else bbox_to_projected_polygon(bbox, transformer)
    else:
        clip_polygon = bbox_to_projected_polygon(bbox, transformer)
    stats = ProcessingStats()

    polygons_by_layer: dict[str, list[Polygon]] = {name: [] for name in ALL_LAYERS}
    lines_by_layer: dict[str, list[LineString]] = {name: [] for name in ALL_LAYERS}
    labels_by_layer: dict[str, list[LabelItem]] = {LAYER_VIAS_NOME: [], LAYER_TEXTOS: []}

    seen_poly_keys: dict[str, set[tuple[Any, ...]]] = {name: set() for name in ALL_LAYERS}
    seen_line_keys: dict[str, set[tuple[tuple[int, int], ...]]] = {name: set() for name in ALL_LAYERS}

    block_street_lines: list[LineString] = []
    typed_street_lines: list[tuple[str, LineString]] = []
    footpath_lines: list[LineString] = []
    named_street_lines: dict[str, tuple[str, list[LineString]]] = {}
    named_feature_polygons: dict[str, tuple[str, str, list[Polygon]]] = {}
    named_feature_lines: dict[str, tuple[str, list[LineString]]] = {}

    for elem in elements:
        etype = elem.get("type")
        tags = elem.get("tags") or {}
        raw_name = tags.get("name", "").strip() if isinstance(tags.get("name"), str) else ""

        if etype == "way":
            coords = _coords_from_geom_list(elem.get("geometry"))
            is_closed = _is_closed_coords(coords)
            classified = classify_osm_tags(tags, is_closed=is_closed)
            if classified is None:
                stats.elements_skipped += 1
                continue
            layer_name, geom_kind = classified
            raw_geom = _build_way_geometry(coords, geom_kind)
            if raw_geom is None:
                stats.elements_skipped += 1
                continue
            raw_geoms = [raw_geom]
        elif etype == "relation":
            if tags.get("type") not in {"multipolygon", "boundary"} and "building" not in tags and "natural" not in tags and "landuse" not in tags and "leisure" not in tags and "water" not in tags and "waterway" not in tags:
                stats.elements_skipped += 1
                continue
            classified = classify_osm_tags(tags, is_closed=True)
            if classified is None or classified[1] != "polygon":
                stats.elements_skipped += 1
                continue
            layer_name, geom_kind = classified
            rel_polys = _build_relation_polygons(elem.get("members"))
            if not rel_polys:
                stats.elements_skipped += 1
                continue
            raw_geoms = list(rel_polys)
        else:
            stats.elements_skipped += 1
            continue

        highway_val = str(tags.get("highway", "")).lower()

        for raw_geom in raw_geoms:
            projected = project_geometry(raw_geom, transformer)
            projected = _repair_geometry(projected)
            if projected.is_empty:
                continue
            clipped = _repair_geometry(projected.intersection(clip_polygon))
            if clipped.is_empty:
                continue

            if geom_kind == "polygon":
                for poly in _extract_polygons(clipped):
                    if simplify_tolerance > 0:
                        poly = _repair_geometry(poly.simplify(simplify_tolerance, preserve_topology=True))
                    for sub in _extract_polygons(poly):
                        if sub.area < min_area:
                            stats.tiny_polygons_removed += 1
                            continue
                        key = _polygon_dedupe_key(sub)
                        if key in seen_poly_keys[layer_name]:
                            stats.duplicates_removed += 1
                            continue
                        seen_poly_keys[layer_name].add(key)
                        polygons_by_layer[layer_name].append(sub)

                        if raw_name and layer_name in {LAYER_HIDRO_AREA, LAYER_AREA_VERDE}:
                            norm = _normalize_name(raw_name)
                            category = "water_area" if layer_name == LAYER_HIDRO_AREA else "green"
                            entry = named_feature_polygons.setdefault(norm, (raw_name, category, []))
                            entry[2].append(sub)
            else:
                for line in _extract_lines(clipped):
                    if simplify_tolerance > 0:
                        line = line.simplify(simplify_tolerance, preserve_topology=True)
                    if line.is_empty or line.length < min_length:
                        stats.tiny_lines_removed += 1
                        continue
                    key = _line_dedupe_key(line)
                    if key in seen_line_keys[layer_name]:
                        stats.duplicates_removed += 1
                        continue
                    seen_line_keys[layer_name].add(key)
                    lines_by_layer[layer_name].append(line)

                    if layer_name == LAYER_VIAS_EIXO:
                        stats.total_street_segments += 1
                        typed_street_lines.append((highway_val, line))
                        if highway_val in PATH_HIGHWAY_VALUES:
                            footpath_lines.append(line)
                        if raw_name:
                            norm = _normalize_name(raw_name)
                            entry = named_street_lines.setdefault(norm, (raw_name, []))
                            entry[1].append(line)
                        else:
                            stats.unnamed_street_segments += 1
                        if highway_val in BLOCK_DERIVATION_HIGHWAYS:
                            block_street_lines.append(line)
                    elif layer_name == LAYER_HIDRO_LINHA and raw_name:
                        norm = _normalize_name(raw_name)
                        entry = named_feature_lines.setdefault(norm, (raw_name, []))
                        entry[1].append(line)

    if derive_blocks:
        polygons_by_layer[LAYER_QUADRAS_APROX] = _derive_approximate_blocks(
            street_lines=block_street_lines,
            water_polygons=polygons_by_layer[LAYER_HIDRO_AREA],
            clip_polygon=clip_polygon,
            simplify_tolerance=simplify_tolerance,
            min_area=min_area,
            stats=stats,
        )
    else:
        stats.block_derivation_note = "Desativada pelo usuário (`--no-derive-blocks`)."

    road_corridors = _build_road_corridors(
        typed_streets=typed_street_lines,
        clip_polygon=clip_polygon,
        simplify_tolerance=min(0.35, simplify_tolerance * 0.5) if simplify_tolerance > 0 else 0.0,
    )

    labels_by_layer[LAYER_VIAS_NOME] = _generate_street_labels(named_street_lines, stats)
    labels_by_layer[LAYER_TEXTOS] = _generate_feature_labels(
        named_feature_polygons, named_feature_lines, stats
    )

    return NormalizedContext(
        clip_polygon=clip_polygon,
        polygons_by_layer=polygons_by_layer,
        lines_by_layer=lines_by_layer,
        labels_by_layer=labels_by_layer,
        road_corridors=road_corridors,
        footpath_lines=footpath_lines,
        stats=stats,
    )
