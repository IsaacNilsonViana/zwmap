"""Importação de arquivos vetoriais do QGIS e Google Earth Pro para GeoJSON WGS84."""

from __future__ import annotations

import csv
import io
import json
import tempfile
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

import ezdxf
from pyproj import CRS, Transformer

SUPPORTED_EXTENSIONS = (
    ".kml",
    ".kmz",
    ".geojson",
    ".json",
    ".gpx",
    ".shp",
    ".zip",
    ".csv",
    ".dxf",
)

LAYER_PALETTE = (
    "#c05a32",  # terracota
    "#1f5c43",  # verde-floresta
    "#2563eb",  # azul técnico
    "#9333ea",  # violeta
    "#b45309",  # âmbar
    "#0f766e",  # teal
)


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _parse_kml_coords(text: str | None) -> list[list[float]]:
    if not text:
        return []
    coords: list[list[float]] = []
    for token in text.replace("\n", " ").replace("\t", " ").split():
        parts = token.split(",")
        if len(parts) < 2:
            continue
        try:
            lon = float(parts[0])
            lat = float(parts[1])
            coords.append([lon, lat])
        except ValueError:
            continue
    return coords


def _parse_kml_geometry(elem: ET.Element) -> dict[str, Any] | None:
    tag = _strip_ns(elem.tag)
    if tag == "Point":
        coord_el = next((c for c in elem.iter() if _strip_ns(c.tag) == "coordinates"), None)
        pts = _parse_kml_coords(coord_el.text if coord_el is not None else None)
        return {"type": "Point", "coordinates": pts[0]} if pts else None

    if tag == "LineString":
        coord_el = next((c for c in elem.iter() if _strip_ns(c.tag) == "coordinates"), None)
        pts = _parse_kml_coords(coord_el.text if coord_el is not None else None)
        return {"type": "LineString", "coordinates": pts} if len(pts) >= 2 else None

    if tag == "Polygon":
        rings: list[list[list[float]]] = []
        outer = next((c for c in elem if _strip_ns(c.tag) == "outerBoundaryIs"), None)
        if outer is not None:
            coord_el = next((c for c in outer.iter() if _strip_ns(c.tag) == "coordinates"), None)
            pts = _parse_kml_coords(coord_el.text if coord_el is not None else None)
            if len(pts) >= 3:
                if pts[0] != pts[-1]:
                    pts.append(pts[0])
                rings.append(pts)
        for inner in elem:
            if _strip_ns(inner.tag) == "innerBoundaryIs":
                coord_el = next((c for c in inner.iter() if _strip_ns(c.tag) == "coordinates"), None)
                pts = _parse_kml_coords(coord_el.text if coord_el is not None else None)
                if len(pts) >= 3:
                    if pts[0] != pts[-1]:
                        pts.append(pts[0])
                    rings.append(pts)
        return {"type": "Polygon", "coordinates": rings} if rings else None

    if tag == "MultiGeometry":
        geoms = []
        for child in elem:
            g = _parse_kml_geometry(child)
            if g is not None:
                geoms.append(g)
        if not geoms:
            return None
        if len(geoms) == 1:
            return geoms[0]
        return {"type": "GeometryCollection", "geometries": geoms}

    return None


def _parse_kml_bytes(data: bytes) -> list[dict[str, Any]]:
    root = ET.fromstring(data)
    features: list[dict[str, Any]] = []
    for elem in root.iter():
        if _strip_ns(elem.tag) != "Placemark":
            continue
        props: dict[str, Any] = {}
        geom: dict[str, Any] | None = None
        for child in elem:
            ctag = _strip_ns(child.tag)
            if ctag == "name" and child.text:
                props["name"] = child.text.strip()
            elif ctag == "description" and child.text:
                props["description"] = child.text.strip()[:300]
            elif ctag == "ExtendedData":
                for data_el in child.iter():
                    if _strip_ns(data_el.tag) in {"Data", "SimpleData"}:
                        key = data_el.attrib.get("name")
                        if not key:
                            continue
                        val_el = next((x for x in data_el if _strip_ns(x.tag) == "value"), None)
                        val = val_el.text if val_el is not None else data_el.text
                        if val is not None:
                            props[key] = val.strip()
            elif ctag in {"Point", "LineString", "Polygon", "MultiGeometry"}:
                geom = _parse_kml_geometry(child)
        if geom is not None:
            features.append({"type": "Feature", "properties": props, "geometry": geom})
    return features


def _parse_kmz(path: Path) -> list[dict[str, Any]]:
    features: list[dict[str, Any]] = []
    with zipfile.ZipFile(path, "r") as zf:
        kml_names = [n for n in zf.namelist() if n.lower().endswith(".kml")]
        if not kml_names:
            raise ValueError("Arquivo KMZ não contém nenhum documento .kml interno.")
        # Prioriza doc.kml quando existir
        kml_names.sort(key=lambda n: (0 if Path(n).name.lower() == "doc.kml" else 1, n))
        for name in kml_names:
            features.extend(_parse_kml_bytes(zf.read(name)))
    return features


def _parse_gpx(path: Path) -> list[dict[str, Any]]:
    root = ET.fromstring(path.read_bytes())
    features: list[dict[str, Any]] = []
    for elem in root:
        tag = _strip_ns(elem.tag)
        if tag == "wpt":
            lat = float(elem.attrib["lat"])
            lon = float(elem.attrib["lon"])
            name_el = next((c for c in elem if _strip_ns(c.tag) == "name"), None)
            props = {"name": name_el.text.strip()} if name_el is not None and name_el.text else {}
            features.append(
                {
                    "type": "Feature",
                    "properties": props,
                    "geometry": {"type": "Point", "coordinates": [lon, lat]},
                }
            )
        elif tag == "rte":
            pts = []
            for pt in elem:
                if _strip_ns(pt.tag) == "rtept":
                    pts.append([float(pt.attrib["lon"]), float(pt.attrib["lat"])])
            if len(pts) >= 2:
                name_el = next((c for c in elem if _strip_ns(c.tag) == "name"), None)
                props = {"name": name_el.text.strip()} if name_el is not None and name_el.text else {}
                features.append(
                    {
                        "type": "Feature",
                        "properties": props,
                        "geometry": {"type": "LineString", "coordinates": pts},
                    }
                )
        elif tag == "trk":
            name_el = next((c for c in elem if _strip_ns(c.tag) == "name"), None)
            props = {"name": name_el.text.strip()} if name_el is not None and name_el.text else {}
            for seg in elem:
                if _strip_ns(seg.tag) != "trkseg":
                    continue
                pts = [
                    [float(pt.attrib["lon"]), float(pt.attrib["lat"])]
                    for pt in seg
                    if _strip_ns(pt.tag) == "trkpt"
                ]
                if len(pts) >= 2:
                    features.append(
                        {
                            "type": "Feature",
                            "properties": props,
                            "geometry": {"type": "LineString", "coordinates": pts},
                        }
                    )
    return features


def _transform_coords_recursive(obj: Any, transformer: Transformer) -> Any:
    if not isinstance(obj, (list, tuple)) or not obj:
        return obj
    if isinstance(obj[0], (int, float)):
        x, y = float(obj[0]), float(obj[1])
        lon, lat = transformer.transform(x, y)
        return [lon, lat]
    return [_transform_coords_recursive(item, transformer) for item in obj]


def _maybe_reproject_geometry(geom: dict[str, Any], source_crs: CRS | None) -> dict[str, Any]:
    if source_crs is None:
        return geom
    wgs84 = CRS.from_epsg(4326)
    if source_crs.equals(wgs84):
        return geom
    transformer = Transformer.from_crs(source_crs, wgs84, always_xy=True)
    if geom["type"] == "GeometryCollection":
        return {
            "type": "GeometryCollection",
            "geometries": [_maybe_reproject_geometry(g, source_crs) for g in geom.get("geometries", [])],
        }
    return {
        "type": geom["type"],
        "coordinates": _transform_coords_recursive(geom["coordinates"], transformer),
    }


def _parse_shapefile(shp_path: Path) -> tuple[list[dict[str, Any]], str]:
    import shapefile  # pyshp

    prj_path = shp_path.with_suffix(".prj")
    source_crs: CRS | None = None
    crs_note = "EPSG:4326 (assumido)"
    if prj_path.exists():
        try:
            source_crs = CRS.from_wkt(prj_path.read_text(encoding="utf-8", errors="ignore"))
            crs_note = source_crs.to_string() or source_crs.name
        except Exception:
            source_crs = None

    sf = shapefile.Reader(str(shp_path))
    field_names = [f[0] for f in sf.fields[1:]]
    features: list[dict[str, Any]] = []
    for sr in sf.iterShapeRecords():
        geom = sr.shape.__geo_interface__
        geom = _maybe_reproject_geometry(geom, source_crs)
        props: dict[str, Any] = {}
        for k, v in zip(field_names, sr.record):
            if v is not None:
                props[k] = v if isinstance(v, (str, int, float, bool)) else str(v)
        features.append({"type": "Feature", "properties": props, "geometry": geom})
    return features, crs_note


def _parse_shapefile_zip(zip_path: Path) -> tuple[list[dict[str, Any]], str]:
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zip_path, "r") as zf:
            # Pode ser KMZ renomeado ou shapefile zipado
            names = zf.namelist()
            shp_members = [n for n in names if n.lower().endswith(".shp")]
            if not shp_members:
                kml_members = [n for n in names if n.lower().endswith(".kml")]
                if kml_members:
                    return _parse_kmz(zip_path), "EPSG:4326 (KML)"
                raise ValueError("Arquivo .zip não contém um Shapefile (.shp) válido.")
            zf.extractall(tmp)
        target_shp = Path(tmp) / shp_members[0]
        return _parse_shapefile(target_shp)


def _parse_geojson(path: Path) -> tuple[list[dict[str, Any]], str]:
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    features: list[dict[str, Any]] = []
    if payload.get("type") == "FeatureCollection":
        features = [f for f in payload.get("features", []) if f.get("geometry")]
    elif payload.get("type") == "Feature" and payload.get("geometry"):
        features = [payload]
    elif payload.get("type") in {
        "Point",
        "MultiPoint",
        "LineString",
        "MultiLineString",
        "Polygon",
        "MultiPolygon",
        "GeometryCollection",
    }:
        features = [{"type": "Feature", "properties": {}, "geometry": payload}]
    else:
        raise ValueError("JSON não está no formato GeoJSON reconhecido.")
    return features, "EPSG:4326 (GeoJSON)"


def _parse_csv(path: Path) -> tuple[list[dict[str, Any]], str]:
    raw_text = path.read_text(encoding="utf-8-sig", errors="replace")
    sample = raw_text[:4096]
    dialect = csv.Sniffer().sniff(sample, delimiters=",;\t") if sample else csv.excel
    reader = csv.DictReader(io.StringIO(raw_text), dialect=dialect)
    if not reader.fieldnames:
        raise ValueError("CSV sem cabeçalho de colunas.")

    lower_map = {h.strip().lower(): h for h in reader.fieldnames if h}
    lat_col = next((lower_map[k] for k in ("lat", "latitude", "y", "lat_dd") if k in lower_map), None)
    lon_col = next((lower_map[k] for k in ("lon", "lng", "long", "longitude", "x", "lon_dd") if k in lower_map), None)
    if not lat_col or not lon_col:
        raise ValueError(
            "CSV precisa de colunas de latitude/longitude (ex.: lat/lon, latitude/longitude ou y/x)."
        )

    features: list[dict[str, Any]] = []
    for row in reader:
        try:
            lat = float(str(row[lat_col]).strip().replace(",", "."))
            lon = float(str(row[lon_col]).strip().replace(",", "."))
        except (TypeError, ValueError):
            continue
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            continue
        props = {k.strip(): v for k, v in row.items() if k and v not in (None, "")}
        features.append(
            {
                "type": "Feature",
                "properties": props,
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
            }
        )
    if not features:
        raise ValueError("Nenhuma coordenada WGS84 válida encontrada no CSV.")
    return features, "EPSG:4326 (CSV)"


def _parse_dxf(path: Path, epsg: int | None = None) -> tuple[list[dict[str, Any]], str]:
    doc = ezdxf.readfile(path)
    msp = doc.modelspace()
    # Se o usuário não informar EPSG, verifica se os pontos já estão em graus ou se usa SIRGAS 2000 / UTM 22S
    sample_x: list[float] = []
    sample_y: list[float] = []
    for e in msp:
        if e.dxftype() == "LWPOLYLINE":
            pts = list(e.get_points("xy"))
            if pts:
                sample_x.append(float(pts[0][0]))
                sample_y.append(float(pts[0][1]))
        elif e.dxftype() == "POINT":
            sample_x.append(float(e.dxf.location.x))
            sample_y.append(float(e.dxf.location.y))
        if len(sample_x) >= 10:
            break

    source_crs: CRS | None = None
    crs_note = "EPSG:4326"
    if epsg is not None:
        source_crs = CRS.from_epsg(epsg)
        crs_note = f"EPSG:{epsg} (informado)"
    elif sample_x and max(abs(x) for x in sample_x) > 180:
        source_crs = CRS.from_epsg(31982)
        crs_note = "EPSG:31982 (SIRGAS 2000 / UTM 22S — padrão DXF)"

    features: list[dict[str, Any]] = []
    for e in msp:
        dxftype = e.dxftype()
        layer = str(e.dxf.layer)
        geom: dict[str, Any] | None = None
        if dxftype == "LWPOLYLINE":
            pts = [[float(p[0]), float(p[1])] for p in e.get_points("xy")]
            if len(pts) < 2:
                continue
            if e.closed and len(pts) >= 3:
                if pts[0] != pts[-1]:
                    pts.append(pts[0])
                geom = {"type": "Polygon", "coordinates": [pts]}
            else:
                geom = {"type": "LineString", "coordinates": pts}
        elif dxftype == "LINE":
            s, t = e.dxf.start, e.dxf.end
            geom = {"type": "LineString", "coordinates": [[float(s.x), float(s.y)], [float(t.x), float(t.y)]]}
        elif dxftype == "POINT":
            loc = e.dxf.location
            geom = {"type": "Point", "coordinates": [float(loc.x), float(loc.y)]}
        if geom is None:
            continue
        geom = _maybe_reproject_geometry(geom, source_crs)
        features.append({"type": "Feature", "properties": {"layer": layer}, "geometry": geom})
    return features, crs_note


def _iter_coords(geom: dict[str, Any]):
    gtype = geom.get("type")
    if gtype == "GeometryCollection":
        for g in geom.get("geometries", []):
            yield from _iter_coords(g)
        return
    coords = geom.get("coordinates")
    stack = [coords]
    while stack:
        item = stack.pop()
        if isinstance(item, (list, tuple)) and item:
            if isinstance(item[0], (int, float)):
                yield float(item[0]), float(item[1])
            else:
                stack.extend(item)


def compute_bounds(features: list[dict[str, Any]]) -> list[float] | None:
    min_lon = min_lat = max_lon = max_lat = None
    for f in features:
        geom = f.get("geometry")
        if not geom:
            continue
        for lon, lat in _iter_coords(geom):
            if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
                continue
            min_lon = lon if min_lon is None else min(min_lon, lon)
            min_lat = lat if min_lat is None else min(min_lat, lat)
            max_lon = lon if max_lon is None else max(max_lon, lon)
            max_lat = lat if max_lat is None else max(max_lat, lat)
    if min_lon is None or min_lat is None or max_lon is None or max_lat is None:
        return None
    return [min_lon, min_lat, max_lon, max_lat]


def import_vector_file(
    file_path: str | Path,
    color_index: int = 0,
    dxf_epsg: int | None = None,
) -> dict[str, Any]:
    """Lê um arquivo vetorial (QGIS / Google Earth Pro) e retorna uma camada GeoJSON WGS84."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {path}")

    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Formato '{ext}' não suportado. Use: {', '.join(SUPPORTED_EXTENSIONS)}"
        )

    if ext == ".kml":
        features = _parse_kml_bytes(path.read_bytes())
        crs_note = "EPSG:4326 (KML)"
    elif ext == ".kmz":
        features = _parse_kmz(path)
        crs_note = "EPSG:4326 (KMZ)"
    elif ext in {".geojson", ".json"}:
        features, crs_note = _parse_geojson(path)
    elif ext == ".gpx":
        features = _parse_gpx(path)
        crs_note = "EPSG:4326 (GPX)"
    elif ext == ".shp":
        features, crs_note = _parse_shapefile(path)
    elif ext == ".zip":
        features, crs_note = _parse_shapefile_zip(path)
    elif ext == ".csv":
        features, crs_note = _parse_csv(path)
    elif ext == ".dxf":
        features, crs_note = _parse_dxf(path, epsg=dxf_epsg)
    else:
        raise ValueError(f"Formato não suportado: {ext}")

    if not features:
        raise ValueError(f"Nenhuma geometria válida encontrada em '{path.name}'.")

    geom_types: dict[str, int] = {}
    for f in features:
        gt = f["geometry"]["type"]
        geom_types[gt] = geom_types.get(gt, 0) + 1

    bounds = compute_bounds(features)
    color = LAYER_PALETTE[color_index % len(LAYER_PALETTE)]

    return {
        "id": uuid.uuid4().hex[:10],
        "name": path.stem,
        "filename": path.name,
        "path": str(path),
        "format": ext.lstrip(".").upper(),
        "crs_note": crs_note,
        "color": color,
        "feature_count": len(features),
        "geometry_types": geom_types,
        "bounds": bounds,
        "geojson": {
            "type": "FeatureCollection",
            "features": features,
        },
    }
