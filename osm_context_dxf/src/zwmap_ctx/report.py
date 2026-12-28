"""Geração do relatório técnico em Markdown (`relatorio.md`)."""

from __future__ import annotations

from pathlib import Path

from zwmap_ctx.dxf_writer import DxfValidationResult
from zwmap_ctx.layers import (
    ALL_LAYERS,
    LAYER_AREA_VERDE,
    LAYER_CONFIG,
    LAYER_EDIFICACOES,
    LAYER_HIDRO_AREA,
    LAYER_HIDRO_LINHA,
    LAYER_LIMITES,
    LAYER_QUADRAS_APROX,
    LAYER_TEXTOS,
    LAYER_VIAS_EIXO,
    LAYER_VIAS_NOME,
)
from zwmap_ctx.normalize import NormalizedContext
from zwmap_ctx.osm_fetch import FetchResult
from zwmap_ctx.projection import BBox, CRSSelection


def _format_extents(extents: tuple[float, float, float, float] | None) -> str:
    if extents is None:
        return "Sem entidades"
    min_x, min_y, max_x, max_y = extents
    width = max_x - min_x
    height = max_y - min_y
    return (
        f"E: `{min_x:,.2f}` a `{max_x:,.2f}` m (Δ {width:,.1f} m) | "
        f"N: `{min_y:,.2f}` a `{max_y:,.2f}` m (Δ {height:,.1f} m)"
    )


def _detect_gaps(
    validation: DxfValidationResult,
    normalized: NormalizedContext,
) -> list[str]:
    gaps: list[str] = []
    counts = validation.counts_by_layer
    stats = normalized.stats

    if counts[LAYER_VIAS_EIXO].total == 0:
        gaps.append("Nenhuma via (`CTX_VIAS_EIXO`) encontrada no bbox.")
    elif stats.total_street_segments > 0 and stats.unnamed_street_segments > 0:
        pct = 100.0 * stats.unnamed_street_segments / stats.total_street_segments
        gaps.append(
            f"**Vias sem nome:** {stats.unnamed_street_segments} de {stats.total_street_segments} "
            f"segmentos viários ({pct:.1f}%) vieram sem tag `name` no OSM."
        )

    if counts[LAYER_EDIFICACOES].total == 0:
        gaps.append("**Edificações:** nenhuma edificação (`CTX_EDIFICACOES`) mapeada no OSM para esta área.")
    elif counts[LAYER_EDIFICACOES].total < 10:
        gaps.append(
            f"**Edificações esparsas:** apenas {counts[LAYER_EDIFICACOES].total} polígono(s) em `CTX_EDIFICACOES` "
            "(comum em cidades com mapeamento colaborativo incompleto)."
        )

    if counts[LAYER_HIDRO_LINHA].total == 0 and counts[LAYER_HIDRO_AREA].total == 0:
        gaps.append("**Hidrografia:** nenhum curso ou espelho d'água encontrado no OSM para esta área.")
    elif counts[LAYER_HIDRO_LINHA].total == 0:
        gaps.append("**Hidrografia linear:** nenhum eixo em `CTX_HIDRO_LINHA` (apenas área d'água presente).")

    if counts[LAYER_AREA_VERDE].total == 0:
        gaps.append("**Área verde:** nenhum parque/vegetação encontrado em `CTX_AREA_VERDE`.")

    if counts[LAYER_LIMITES].total == 0:
        gaps.append("**Limites administrativos:** nenhuma linha em `CTX_LIMITES` no recorte consultado.")

    if counts[LAYER_QUADRAS_APROX].total == 0:
        gaps.append(f"**Quadras aproximadas:** {stats.block_derivation_note}")
    else:
        gaps.append(
            f"**Quadras aproximadas:** {counts[LAYER_QUADRAS_APROX].total} polígono(s) derivado(s) da malha viária "
            f"({stats.block_derivation_note}). Podem englobar praças, áreas abertas ou fundir quadras com vias interrompidas."
        )

    if counts[LAYER_VIAS_NOME].total == 0 and counts[LAYER_VIAS_EIXO].total > 0:
        gaps.append("**Nomes de vias:** nenhum texto gerado em `CTX_VIAS_NOME`.")
    if counts[LAYER_TEXTOS].total == 0:
        gaps.append("**Textos de hidrografia/verde:** nenhum nome encontrado para `CTX_TEXTOS`.")

    if stats.labels_suppressed_duplicates > 0:
        gaps.append(
            f"**Deduplicação de rótulos:** {stats.labels_suppressed_duplicates} texto(s) repetido(s) "
            "foram suprimidos por proximidade."
        )

    return gaps


def write_report_md(
    output_path: Path,
    bbox: BBox,
    crs: CRSSelection,
    fetch_result: FetchResult,
    normalized: NormalizedContext,
    validation: DxfValidationResult,
    simplify_tolerance: float,
    min_area: float,
    min_length: float,
    derive_blocks: bool,
    preview_path: Path | None,
) -> Path:
    """Escreve o relatório técnico em Markdown com contagens, lacunas e licença ODbL."""
    bounds = normalized.clip_polygon.bounds
    width_m = bounds[2] - bounds[0]
    height_m = bounds[3] - bounds[1]
    area_km2 = normalized.clip_polygon.area / 1_000_000.0
    area_ha = normalized.clip_polygon.area / 10_000.0

    stats = normalized.stats
    gaps = _detect_gaps(validation, normalized)

    rows = []
    for layer_name in ALL_LAYERS:
        c = validation.counts_by_layer[layer_name]
        desc = LAYER_CONFIG[layer_name].description
        rows.append(
            f"| `{layer_name}` | {c.closed_polylines} | {c.open_polylines} | {c.texts} | **{c.total}** | {desc} |"
        )
    table_body = "\n".join(rows)
    gaps_body = "\n".join(f"- {item}" for item in gaps) if gaps else "- Nenhuma lacuna automática detectada."

    preview_line = f"`{preview_path.name}`" if preview_path is not None else "Não gerada (`--no-preview`)"
    mode_label = "Fixture offline" if fetch_result.is_offline else "Consulta online Overpass API"
    audit_status = (
        "OK (0 erros)"
        if validation.audit_errors == 0
        else f"ATENÇÃO ({validation.audit_errors} erro(s))"
    )

    content = f"""# Relatório de Extração de Contexto OSM para DXF

## 1. Metadados da Consulta

- **Fonte:** OpenStreetMap ({mode_label})
- **Endpoint / origem:** `{fetch_result.endpoint}`
- **Data/hora da consulta:** `{fetch_result.fetched_at_iso}`
- **Elementos brutos retornados:** {fetch_result.element_count}
- **Arquivo DXF:** `{validation.path.name}` (versão `{validation.dxf_version}`)
- **Prévia visual:** {preview_line}
- **Status de validação no ZWCAD:** DXF validado apenas por leitura programática (`ezdxf`). **Aguarda teste manual de abertura no ZWCAD.**

## 2. Área e Sistema de Coordenadas (CRS)

- **BBox (WGS84 / EPSG:4326):** `{bbox.to_string()}` (`min_lon,min_lat,max_lon,max_lat`)
- **Dimensões aproximadas:** {width_m:,.1f} m × {height_m:,.1f} m ({area_km2:.3f} km² / {area_ha:.1f} ha)
- **CRS de saída:** `EPSG:{crs.epsg}` — {crs.name}
- **Datum:** {crs.datum}
- **Zona UTM / Hemisfério:** {f"{crs.zone}{crs.hemisphere}" if crs.zone and crs.hemisphere else "N/A (EPSG explícito)"}
- **Modo de seleção:** {crs.source}
- **Justificativa:** {crs.rationale}

## 3. Parâmetros de Processamento

- **Tolerância de simplificação:** `{simplify_tolerance}` m (`preserve_topology=True`)
- **Área mínima de polígonos:** `{min_area}` m²
- **Comprimento mínimo de linhas:** `{min_length}` m
- **Derivação de quadras aproximadas:** `{"Ativada" if derive_blocks else "Desativada"}`

## 4. Validação e Contagem de Entidades no DXF

- **Unidade do cabeçalho DXF:** `$INSUNITS={validation.insunits}` (6 = metros), `$MEASUREMENT={validation.measurement}` (1 = métrico)
- **Auditoria `ezdxf`:** {audit_status} (correções automáticas: {validation.audit_fixes})
- **Extensão geométrica:** {_format_extents(validation.extents)}
- **Total de entidades no Model Space:** **{validation.total_entities}**

| Layer | Polilinhas fechadas | Polilinhas abertas | Textos | Total | Descrição |
| --- | ---: | ---: | ---: | ---: | --- |
{table_body}

### Estatísticas de Limpeza

- Elementos ignorados por tag/geometria não aplicável: {stats.elements_skipped}
- Polígonos minúsculos removidos (`< {min_area}` m²): {stats.tiny_polygons_removed}
- Linhas minúsculas removidas (`< {min_length}` m): {stats.tiny_lines_removed}
- Geometrias duplicadas removidas: {stats.duplicates_removed}
- Rótulos gerados em `CTX_VIAS_NOME` / `CTX_TEXTOS`: {validation.counts_by_layer[LAYER_VIAS_NOME].texts + validation.counts_by_layer[LAYER_TEXTOS].texts}
- Rótulos duplicados suprimidos por proximidade: {stats.labels_suppressed_duplicates}

## 5. Lacunas e Observações na Área

{gaps_body}

## 6. Limites Honestos e Uso Recomendado

- Este arquivo DXF é uma **referência de contexto separada**, para inserção/xref no ZWCAD — não substitui o desenho final de projeto nem bases oficiais de concessionárias.
- A cobertura do OpenStreetMap varia fortemente por cidade/bairro: edificações, nomes de rua, áreas verdes e pequenos cursos d'água podem estar ausentes ou desatualizados.
- `CTX_QUADRAS_APROX` é uma aproximação geométrica derivada da malha viária (`polygonize`). **Não é quadra nem lote cadastral oficial.**
- `CTX_AREA_VERDE` representa mapeamento colaborativo de parques/vegetação e **não comprova limite legal ambiental ou APP.**
- `CTX_HIDRO_LINHA` e `CTX_HIDRO_AREA` podem omitir córregos estreitos, nascentes ou drenagens pluviais.
- **Curvas de nível / topografia** não fazem parte desta primeira entrega.

## 7. Atribuição e Licença

- Os dados vetoriais utilizados provêm do **OpenStreetMap**:
  **© OpenStreetMap contributors**, licenciados sob **Open Database License (ODbL 1.0)**.
- Referência oficial: https://www.openstreetmap.org/copyright
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8")
    return output_path
