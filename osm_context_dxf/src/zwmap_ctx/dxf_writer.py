"""Escrita e validação programática do arquivo DXF de contexto para ZWCAD."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ezdxf
from ezdxf import units, zoom
from ezdxf.enums import TextEntityAlignment

from zwmap_ctx.layers import (
    ALL_LAYERS,
    COLOR_GREEN_TEXT_RGB,
    COLOR_WATER_LINE_RGB,
    COLOR_WATER_TEXT_RGB,
    DXF_LAYERS,
    LAYER_AREA_VERDE,
    LAYER_CONFIG,
    LAYER_EDIFICACOES,
    LAYER_FUNDO,
    LAYER_HIDRO_AREA,
    LAYER_HIDRO_LINHA,
    LAYER_LIMITES,
    LAYER_QUADRAS_APROX,
    LAYER_TEXTOS,
    LAYER_VIAS_EIXO,
    LAYER_VIAS_FAIXA,
    LAYER_VIAS_NOME,
)
from zwmap_ctx.normalize import NormalizedContext


@dataclass(frozen=True)
class LayerCounts:
    """Contagem detalhada de entidades por layer lida do DXF."""

    open_polylines: int = 0
    closed_polylines: int = 0
    texts: int = 0
    other: int = 0

    @property
    def total(self) -> int:
        return self.open_polylines + self.closed_polylines + self.texts + self.other


@dataclass(frozen=True)
class DxfValidationResult:
    """Resumo da releitura e auditoria programática do DXF gerado."""

    path: Path
    dxf_version: str
    insunits: int | None
    measurement: int | None
    audit_errors: int
    audit_fixes: int
    layers_present: tuple[str, ...]
    counts_by_layer: dict[str, LayerCounts]
    extents: tuple[float, float, float, float] | None

    @property
    def total_entities(self) -> int:
        return sum(c.total for c in self.counts_by_layer.values())


def _ring_points_2d(coords: Any) -> list[tuple[float, float]]:
    pts = [(float(c[0]), float(c[1])) for c in coords]
    if len(pts) >= 2 and pts[0] == pts[-1]:
        pts = pts[:-1]
    return pts


def _add_solid_hatch(
    msp: Any,
    layer_name: str,
    poly: Any,
    rgb_fill: tuple[int, int, int],
) -> bool:
    """Adiciona HATCH sólido (True Color RGB) respeitando buracos/ilhas internas."""
    ext_pts = _ring_points_2d(poly.exterior.coords)
    if len(ext_pts) < 3:
        return False
    hatch = msp.add_hatch(dxfattribs={"layer": layer_name})
    hatch.rgb = rgb_fill
    hatch.set_solid_fill(rgb=rgb_fill)
    # 0 = normal/outer-inner style (alterna entre exterior e ilhas internas)
    hatch.dxf.hatch_style = 0
    hatch.paths.add_polyline_path(ext_pts, is_closed=True, flags=1)
    for interior in poly.interiors:
        hole_pts = _ring_points_2d(interior.coords)
        if len(hole_pts) >= 3:
            hatch.paths.add_polyline_path(hole_pts, is_closed=True, flags=0)
    return True


def _add_polygon_with_fill(
    msp: Any,
    layer_name: str,
    poly: Any,
    rgb_fill: tuple[int, int, int] | None,
    rgb_edge: tuple[int, int, int] | None = None,
    add_outline: bool = True,
) -> int:
    count = 0
    if rgb_fill is not None and _add_solid_hatch(msp, layer_name, poly, rgb_fill):
        count += 1
    if add_outline:
        ext_pts = _ring_points_2d(poly.exterior.coords)
        if len(ext_pts) >= 3:
            attribs: dict[str, Any] = {"layer": layer_name}
            pl = msp.add_lwpolyline(ext_pts, close=True, dxfattribs=attribs)
            if rgb_edge is not None:
                pl.rgb = rgb_edge
            count += 1
        for interior in poly.interiors:
            hole_pts = _ring_points_2d(interior.coords)
            if len(hole_pts) >= 3:
                attribs = {"layer": layer_name}
                pl = msp.add_lwpolyline(hole_pts, close=True, dxfattribs=attribs)
                if rgb_edge is not None:
                    pl.rgb = rgb_edge
                count += 1
    return count


def _label_rgb(layer_name: str, category: str) -> tuple[int, int, int] | None:
    if layer_name == LAYER_TEXTOS:
        if category == "water_area":
            return COLOR_WATER_TEXT_RGB
        if category == "water_line":
            return COLOR_WATER_LINE_RGB
        if category == "green":
            return COLOR_GREEN_TEXT_RGB
    style = LAYER_CONFIG[layer_name]
    return style.rgb_edge


def write_context_dxf(normalized: NormalizedContext, output_path: Path) -> Path:
    """Gera `contexto.dxf` em metros, R2010, com layers, True Color RGB e preenchimentos estilo mapa."""
    doc = ezdxf.new("R2010", setup=True)
    doc.units = units.M
    doc.header["$INSUNITS"] = 6  # Metros
    doc.header["$MEASUREMENT"] = 1  # Métrico
    doc.header["$LUNITS"] = 2  # Decimal

    for layer_name in DXF_LAYERS:
        style = LAYER_CONFIG[layer_name]
        if layer_name not in doc.layers:
            layer = doc.layers.add(
                name=layer_name,
                color=style.aci_color,
                linetype=style.linetype if style.linetype in doc.linetypes else "CONTINUOUS",
            )
            if style.rgb_edge is not None:
                layer.rgb = style.rgb_edge

    msp = doc.modelspace()
    entity_count = 0

    # 1. Fundo base (solo creme suave)
    fundo_style = LAYER_CONFIG[LAYER_FUNDO]
    entity_count += _add_polygon_with_fill(
        msp,
        LAYER_FUNDO,
        normalized.clip_polygon,
        rgb_fill=fundo_style.rgb_fill,
        rgb_edge=fundo_style.rgb_edge,
        add_outline=False,
    )

    # 2. Polígonos de fundo (quadras -> áreas verdes -> espelhos d'água)
    for layer_name in (LAYER_QUADRAS_APROX, LAYER_AREA_VERDE, LAYER_HIDRO_AREA):
        style = LAYER_CONFIG[layer_name]
        for poly in normalized.polygons_by_layer.get(layer_name, []):
            entity_count += _add_polygon_with_fill(
                msp,
                layer_name,
                poly,
                rgb_fill=style.rgb_fill,
                rgb_edge=style.rgb_edge,
                add_outline=True,
            )

    # 3. Cursos d'água lineares (abaixo das pontes/vias)
    hidro_style = LAYER_CONFIG[LAYER_HIDRO_LINHA]
    for line in normalized.lines_by_layer.get(LAYER_HIDRO_LINHA, []):
        pts = [(float(c[0]), float(c[1])) for c in line.coords]
        if len(pts) >= 2:
            pl = msp.add_lwpolyline(pts, close=False, dxfattribs={"layer": LAYER_HIDRO_LINHA})
            if hidro_style.rgb_edge is not None:
                pl.rgb = hidro_style.rgb_edge
            entity_count += 1

    # 4. Faixas viárias preenchidas (brancas com borda cinza suave, cruzamentos unificados)
    faixa_style = LAYER_CONFIG[LAYER_VIAS_FAIXA]
    for corridor in normalized.road_corridors:
        entity_count += _add_polygon_with_fill(
            msp,
            LAYER_VIAS_FAIXA,
            corridor,
            rgb_fill=faixa_style.rgb_fill,
            rgb_edge=faixa_style.rgb_edge,
            add_outline=True,
        )

    # 4b. Passeios / ciclovias / caminhos de parque (tracejados finos, como no mapa)
    for path_line in normalized.footpath_lines:
        pts = [(float(c[0]), float(c[1])) for c in path_line.coords]
        if len(pts) >= 2:
            pl = msp.add_lwpolyline(
                pts,
                close=False,
                dxfattribs={
                    "layer": LAYER_VIAS_FAIXA,
                    "linetype": "DASHED" if "DASHED" in doc.linetypes else "CONTINUOUS",
                },
            )
            pl.rgb = (186, 181, 173)
            entity_count += 1

    # 5. Eixos viários originais (preservados em cor suave para referência/snap)
    vias_style = LAYER_CONFIG[LAYER_VIAS_EIXO]
    for line in normalized.lines_by_layer.get(LAYER_VIAS_EIXO, []):
        pts = [(float(c[0]), float(c[1])) for c in line.coords]
        if len(pts) >= 2:
            pl = msp.add_lwpolyline(pts, close=False, dxfattribs={"layer": LAYER_VIAS_EIXO})
            if vias_style.rgb_edge is not None:
                pl.rgb = vias_style.rgb_edge
            entity_count += 1

    # 6. Edificações preenchidas (bege suave com borda sutil)
    edif_style = LAYER_CONFIG[LAYER_EDIFICACOES]
    for poly in normalized.polygons_by_layer.get(LAYER_EDIFICACOES, []):
        entity_count += _add_polygon_with_fill(
            msp,
            LAYER_EDIFICACOES,
            poly,
            rgb_fill=edif_style.rgb_fill,
            rgb_edge=edif_style.rgb_edge,
            add_outline=True,
        )

    # 7. Limites administrativos
    lim_style = LAYER_CONFIG[LAYER_LIMITES]
    for line in normalized.lines_by_layer.get(LAYER_LIMITES, []):
        pts = [(float(c[0]), float(c[1])) for c in line.coords]
        if len(pts) >= 2:
            pl = msp.add_lwpolyline(pts, close=False, dxfattribs={"layer": LAYER_LIMITES})
            if lim_style.rgb_edge is not None:
                pl.rgb = lim_style.rgb_edge
            entity_count += 1

    # 8. Textos (nomes de vias, hidrografia e parques)
    for text_layer in (LAYER_VIAS_NOME, LAYER_TEXTOS):
        style = LAYER_CONFIG[text_layer]
        default_height = style.text_height or 4.5
        for label in normalized.labels_by_layer.get(text_layer, []):
            text_entity = msp.add_text(
                label.text,
                dxfattribs={
                    "layer": text_layer,
                    "height": label.height or default_height,
                    "rotation": label.angle_deg,
                },
            )
            rgb = _label_rgb(text_layer, label.category)
            if rgb is not None:
                text_entity.rgb = rgb
            text_entity.set_placement((label.x, label.y), align=TextEntityAlignment.MIDDLE_CENTER)
            entity_count += 1

    if entity_count > 0:
        zoom.extents(msp)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(output_path)
    return output_path


def validate_dxf(dxf_path: Path) -> DxfValidationResult:
    """Relê o DXF salvo, audita estrutura e contabiliza entidades por layer."""
    doc = ezdxf.readfile(dxf_path)
    auditor = doc.audit()

    layer_stats: dict[str, list[int]] = {name: [0, 0, 0, 0] for name in ALL_LAYERS}
    min_x: float | None = None
    min_y: float | None = None
    max_x: float | None = None
    max_y: float | None = None

    def _update_bounds(x: float, y: float) -> None:
        nonlocal min_x, min_y, max_x, max_y
        min_x = x if min_x is None else min(min_x, x)
        min_y = y if min_y is None else min(min_y, y)
        max_x = x if max_x is None else max(max_x, x)
        max_y = y if max_y is None else max(max_y, y)

    for entity in doc.modelspace():
        layer = entity.dxf.layer
        bucket = layer_stats.setdefault(layer, [0, 0, 0, 0])
        dxftype = entity.dxftype()
        if dxftype == "LWPOLYLINE":
            if entity.closed:
                bucket[1] += 1
            else:
                bucket[0] += 1
            for pt in entity.get_points("xy"):
                _update_bounds(float(pt[0]), float(pt[1]))
        elif dxftype == "TEXT":
            bucket[2] += 1
            ins = entity.dxf.insert
            _update_bounds(float(ins.x), float(ins.y))
        else:
            bucket[3] += 1

    counts = {
        name: LayerCounts(
            open_polylines=vals[0],
            closed_polylines=vals[1],
            texts=vals[2],
            other=vals[3],
        )
        for name, vals in layer_stats.items()
    }
    extents = (
        (min_x, min_y, max_x, max_y)
        if min_x is not None and min_y is not None and max_x is not None and max_y is not None
        else None
    )

    return DxfValidationResult(
        path=dxf_path,
        dxf_version=doc.dxfversion,
        insunits=doc.header.get("$INSUNITS"),
        measurement=doc.header.get("$MEASUREMENT"),
        audit_errors=len(auditor.errors),
        audit_fixes=len(auditor.fixes),
        layers_present=tuple(layer.dxf.name for layer in doc.layers),
        counts_by_layer=counts,
        extents=extents,
    )
