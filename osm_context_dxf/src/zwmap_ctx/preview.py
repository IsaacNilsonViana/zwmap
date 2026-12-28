"""Renderização de prévia visual PNG (estilo VersaTiles Colorful) diretamente a partir do DXF."""

from __future__ import annotations

from pathlib import Path

import ezdxf
import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath

from zwmap_ctx.layers import (
    COLOR_LAND_HEX,
    DXF_LAYERS,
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


def _rgb_to_hex(rgb: tuple[int, int, int] | None, fallback: str) -> str:
    if rgb is None:
        return fallback
    r, g, b = rgb
    return f"#{r:02x}{g:02x}{b:02x}"


def _hatch_to_compound_path(entity) -> MplPath | None:
    """Converte um HATCH DXF (com anel externo e buracos/ilhas) em compound Path do Matplotlib."""
    vertices: list[tuple[float, float]] = []
    codes: list[int] = []

    for p in entity.paths:
        pts_raw = getattr(p, "vertices", None)
        if not pts_raw:
            continue
        pts = [(float(pt[0]), float(pt[1])) for pt in pts_raw]
        if len(pts) < 3:
            continue
        if pts[0] != pts[-1]:
            pts.append(pts[0])
        vertices.extend(pts)
        codes.append(MplPath.MOVETO)
        codes.extend([MplPath.LINETO] * (len(pts) - 2))
        codes.append(MplPath.CLOSEPOLY)

    if not vertices:
        return None
    return MplPath(vertices, codes)


def _entity_rgb_hex(entity, fallback: str) -> str:
    rgb = getattr(entity, "rgb", None)
    if rgb is not None:
        return _rgb_to_hex((int(rgb[0]), int(rgb[1]), int(rgb[2])), fallback)
    return fallback


def render_dxf_preview(
    dxf_path: Path,
    png_path: Path,
    crs_label: str,
    title: str = "Prévia de Contexto OSM -> DXF",
) -> Path:
    """Relê o DXF e renderiza uma prévia PNG limpa inspirada no estilo VersaTiles Colorful."""
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()

    entities_by_layer: dict[str, list] = {name: [] for name in DXF_LAYERS}
    for entity in msp:
        entities_by_layer.setdefault(entity.dxf.layer, []).append(entity)

    min_x: float | None = None
    min_y: float | None = None
    max_x: float | None = None
    max_y: float | None = None

    def _track(x: float, y: float) -> None:
        nonlocal min_x, min_y, max_x, max_y
        min_x = x if min_x is None else min(min_x, x)
        min_y = y if min_y is None else min(min_y, y)
        max_x = x if max_x is None else max(max_x, x)
        max_y = y if max_y is None else max(max_y, y)

    # Descobre extents a partir das geometrias
    for entity in msp:
        dxftype = entity.dxftype()
        if dxftype == "LWPOLYLINE":
            for p in entity.get_points("xy"):
                _track(float(p[0]), float(p[1]))
        elif dxftype == "HATCH":
            for hp in entity.paths:
                for pt in getattr(hp, "vertices", ()):
                    _track(float(pt[0]), float(pt[1]))

    if min_x is not None and min_y is not None and max_x is not None and max_y is not None:
        span_x = max(max_x - min_x, 10.0)
        span_y = max(max_y - min_y, 10.0)
        aspect = span_x / span_y
    else:
        span_x = span_y = 100.0
        aspect = 1.6

    fig_w = 14.0
    fig_h = max(6.0, min(14.0, fig_w / max(aspect, 0.5)))

    fig = plt.figure(figsize=(fig_w, fig_h), dpi=200, facecolor=COLOR_LAND_HEX)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_facecolor(COLOR_LAND_HEX)

    has_road_corridors = len(entities_by_layer.get(LAYER_VIAS_FAIXA, [])) > 0

    for layer_name in DXF_LAYERS:
        style = LAYER_CONFIG.get(layer_name)
        if style is None:
            continue
        layer_entities = entities_by_layer.get(layer_name, [])

        # 1. HATCHes (preenchimentos sólidos com suporte a buracos/ilhas)
        for entity in layer_entities:
            if entity.dxftype() != "HATCH":
                continue
            path = _hatch_to_compound_path(entity)
            if path is None:
                continue
            fill_hex = _entity_rgb_hex(entity, style.preview_fill or COLOR_LAND_HEX)
            patch = PathPatch(
                path,
                facecolor=fill_hex,
                edgecolor="none",
                linewidth=0.0,
                alpha=style.preview_alpha,
                zorder=style.zorder,
            )
            ax.add_patch(patch)

        # 2. LWPOLYLINEs (bordas sutis e linhas)
        for entity in layer_entities:
            if entity.dxftype() != "LWPOLYLINE":
                continue
            pts = [(float(p[0]), float(p[1])) for p in entity.get_points("xy")]
            if not pts:
                continue

            if entity.closed and len(pts) >= 3:
                if layer_name == LAYER_FUNDO:
                    continue
                edge_hex = _entity_rgb_hex(entity, style.preview_edge)
                xs = [p[0] for p in pts] + [pts[0][0]]
                ys = [p[1] for p in pts] + [pts[0][1]]
                ax.plot(
                    xs,
                    ys,
                    color=edge_hex,
                    linewidth=style.preview_linewidth,
                    alpha=style.preview_alpha,
                    solid_joinstyle="round",
                    zorder=style.zorder + 0.1,
                )
            elif len(pts) >= 2:
                # Se já temos faixas viárias brancas (CTX_VIAS_FAIXA), não sobrepomos eixos escuros
                if layer_name == LAYER_VIAS_EIXO and has_road_corridors:
                    continue
                edge_hex = _entity_rgb_hex(entity, style.preview_edge)
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                ent_ltype = str(entity.dxf.get("linetype", "BYLAYER")).upper()
                is_dashed = ent_ltype == "DASHED" or (
                    ent_ltype == "BYLAYER" and style.linetype == "DASHED"
                )
                linestyle = (0, (3.0, 2.5)) if is_dashed else "-"
                ax.plot(
                    xs,
                    ys,
                    color=edge_hex,
                    linewidth=style.preview_linewidth if not is_dashed else 0.55,
                    linestyle=linestyle,
                    alpha=style.preview_alpha if not is_dashed else 0.85,
                    solid_capstyle="round",
                    solid_joinstyle="round",
                    zorder=style.zorder + 0.1,
                )

    if min_x is not None and min_y is not None and max_x is not None and max_y is not None:
        ax.set_xlim(min_x, max_x)
        ax.set_ylim(min_y, max_y)
    else:
        ax.text(
            0.5,
            0.5,
            "Sem entidades geométricas no DXF",
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=12,
            color="#666666",
        )

    # 3. Textos limpos com halo sutil (sem caixas retangulares brancas)
    for text_layer, fontsize, weight, halo_w in (
        (LAYER_VIAS_NOME, 6.2, "normal", 1.8),
        (LAYER_TEXTOS, 7.6, "bold", 2.2),
    ):
        style = LAYER_CONFIG[text_layer]
        text_entities = [e for e in entities_by_layer.get(text_layer, []) if e.dxftype() == "TEXT"]
        for entity in text_entities[:180]:
            pos = entity.get_placement()[1] or entity.dxf.insert
            rot = float(entity.dxf.rotation or 0.0)
            color_hex = _entity_rgb_hex(entity, style.preview_edge)
            txt = entity.dxf.text
            if text_layer == LAYER_TEXTOS and rot == 0.0 and len(txt) > 18 and " " in txt:
                words = txt.split()
                mid = len(words) // 2
                txt = " ".join(words[:mid]) + "\n" + " ".join(words[mid:])

            ax.text(
                float(pos.x),
                float(pos.y),
                txt,
                fontsize=fontsize,
                fontweight=weight,
                fontfamily="DejaVu Sans",
                color=color_hex,
                rotation=rot,
                rotation_mode="anchor",
                ha="center",
                va="center",
                zorder=style.zorder,
                clip_on=True,
                path_effects=[pe.withStroke(linewidth=halo_w, foreground="#ffffff", alpha=0.88)],
            )

    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")

    png_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(png_path, dpi=200, facecolor=COLOR_LAND_HEX)
    plt.close(fig)
    return png_path
