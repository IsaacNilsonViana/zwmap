"""Orquestração da exportação DXF + prévia PNG + relatório MD reutilizando zwmap_ctx."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

from zwmap_ctx.dxf_writer import validate_dxf, write_context_dxf
from zwmap_ctx.layers import (
    ALL_LAYERS,
    LAYER_QUADRAS_APROX,
    LAYER_TEXTOS,
    LAYER_VIAS_EIXO,
    LAYER_VIAS_FAIXA,
    LAYER_VIAS_NOME,
)
from zwmap_ctx.normalize import normalize_osm_data
from zwmap_ctx.osm_fetch import fetch_osm_data, save_osm_json
from zwmap_ctx.preview import render_dxf_preview
from zwmap_ctx.projection import BBox, select_crs
from zwmap_ctx.report import write_report_md


def export_area_to_dxf(
    bbox_coords: list[float],
    out_dir: str | Path,
    *,
    epsg: int | None = None,
    simplify: float = 0.5,
    min_area: float = 4.0,
    min_length: float = 1.0,
    derive_blocks: bool = True,
    save_raw_json: bool = False,
    timeout: int = 60,
    clip_polygon: list[list[float]] | None = None,
    enabled_layers: list[str] | None = None,
) -> dict[str, Any]:
    """Executa o pipeline completo do zwmap_ctx e devolve metadados + preview PNG base64."""
    poly_wgs84: list[tuple[float, float]] | None = None
    if clip_polygon and len(clip_polygon) >= 3:
        poly_wgs84 = [(float(p[0]), float(p[1])) for p in clip_polygon]
        lons = [p[0] for p in poly_wgs84]
        lats = [p[1] for p in poly_wgs84]
        bbox_coords = [min(lons), min(lats), max(lons), max(lats)]

    if len(bbox_coords) != 4:
        raise ValueError("bbox deve conter [min_lon, min_lat, max_lon, max_lat].")

    active_layers = set(enabled_layers) if enabled_layers is not None else set(ALL_LAYERS)
    effective_derive_blocks = bool(derive_blocks) and (LAYER_QUADRAS_APROX in active_layers)

    bbox_str = ",".join(f"{float(v):.6f}" for v in bbox_coords)
    bbox = BBox.parse(bbox_str, max_span_deg=0.5)
    crs = select_crs(bbox, epsg=epsg)

    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    fetch_result = fetch_osm_data(bbox, timeout=timeout)
    if save_raw_json:
        save_osm_json(fetch_result.data, target_dir / "osm_raw.json")

    normalized = normalize_osm_data(
        elements=fetch_result.data.get("elements", []),
        bbox=bbox,
        epsg=crs.epsg,
        simplify_tolerance=float(simplify),
        min_area=float(min_area),
        min_length=float(min_length),
        derive_blocks=effective_derive_blocks,
        clip_polygon_wgs84=poly_wgs84,
    )

    # Filtra camadas desmarcadas pelo usuário
    for layer_name in ALL_LAYERS:
        if layer_name not in active_layers:
            if layer_name in normalized.polygons_by_layer:
                normalized.polygons_by_layer[layer_name] = []
            if layer_name in normalized.lines_by_layer:
                normalized.lines_by_layer[layer_name] = []
            if layer_name in normalized.labels_by_layer:
                normalized.labels_by_layer[layer_name] = []

    if LAYER_VIAS_EIXO not in active_layers and LAYER_VIAS_FAIXA not in active_layers:
        normalized.road_corridors = []
        normalized.footpath_lines = []

    dxf_path = target_dir / "contexto.dxf"
    write_context_dxf(normalized, dxf_path)
    validation = validate_dxf(dxf_path)

    preview_path = target_dir / "previa.png"
    render_dxf_preview(
        dxf_path=dxf_path,
        png_path=preview_path,
        crs_label=f"EPSG:{crs.epsg} — {crs.name}",
        title=f"Contexto OSM ({bbox.to_string()})",
    )

    report_path = target_dir / "relatorio.md"
    write_report_md(
        output_path=report_path,
        bbox=bbox,
        crs=crs,
        fetch_result=fetch_result,
        normalized=normalized,
        validation=validation,
        simplify_tolerance=float(simplify),
        min_area=float(min_area),
        min_length=float(min_length),
        derive_blocks=bool(derive_blocks),
        preview_path=preview_path,
    )

    preview_b64 = base64.b64encode(preview_path.read_bytes()).decode("ascii")
    report_md = report_path.read_text(encoding="utf-8")

    layers_summary = []
    for layer_name in ALL_LAYERS:
        counts = validation.counts_by_layer[layer_name]
        layers_summary.append(
            {
                "layer": layer_name,
                "closed_polylines": counts.closed_polylines,
                "open_polylines": counts.open_polylines,
                "texts": counts.texts,
                "total": counts.total,
            }
        )

    return {
        "ok": True,
        "out_dir": str(target_dir),
        "dxf_path": str(dxf_path),
        "preview_path": str(preview_path),
        "report_path": str(report_path),
        "preview_data_url": f"data:image/png;base64,{preview_b64}",
        "report_md": report_md,
        "bbox": [bbox.min_lon, bbox.min_lat, bbox.max_lon, bbox.max_lat],
        "epsg": crs.epsg,
        "crs_name": crs.name,
        "endpoint": fetch_result.endpoint,
        "fetched_at": fetch_result.fetched_at_iso,
        "selection_mode": "polygon" if poly_wgs84 else "bbox",
        "enabled_layers": sorted(active_layers),
        "raw_elements": fetch_result.element_count,
        "audit_errors": validation.audit_errors,
        "total_entities": validation.total_entities,
        "layers": layers_summary,
    }
