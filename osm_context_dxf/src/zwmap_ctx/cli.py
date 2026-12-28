"""Interface de linha de comando (CLI) do protótipo zwmap-ctx."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from zwmap_ctx.dxf_writer import validate_dxf, write_context_dxf
from zwmap_ctx.layers import ALL_LAYERS
from zwmap_ctx.normalize import normalize_osm_data
from zwmap_ctx.osm_fetch import fetch_osm_data, load_osm_json, save_osm_json
from zwmap_ctx.preview import render_dxf_preview
from zwmap_ctx.projection import BBox, select_crs
from zwmap_ctx.report import write_report_md


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zwmap-ctx",
        description=(
            "Extrai contexto vetorial público do OpenStreetMap para um bbox, "
            "reprojeta para CRS métrico e gera contexto.dxf, relatorio.md e previa.png."
        ),
    )
    parser.add_argument(
        "--bbox",
        required=True,
        help="Bounding box WGS84 no formato min_lon,min_lat,max_lon,max_lat",
    )
    parser.add_argument(
        "--out",
        required=True,
        type=Path,
        help="Pasta de saída para contexto.dxf, relatorio.md e previa.png",
    )
    parser.add_argument(
        "--epsg",
        type=int,
        default=None,
        help="EPSG projetado em metros (opcional; se omitido, seleciona UTM automaticamente)",
    )
    parser.add_argument(
        "--simplify",
        type=float,
        default=0.5,
        help="Tolerância de simplificação em metros (padrão: 0.5)",
    )
    parser.add_argument(
        "--min-area",
        type=float,
        default=4.0,
        help="Área mínima em m² para manter polígonos (padrão: 4.0)",
    )
    parser.add_argument(
        "--min-length",
        type=float,
        default=1.0,
        help="Comprimento mínimo em m para manter linhas (padrão: 1.0)",
    )
    parser.add_argument(
        "--no-derive-blocks",
        action="store_true",
        help="Desativa a derivação de quadras aproximadas (CTX_QUADRAS_APROX)",
    )
    parser.add_argument(
        "--no-preview",
        action="store_true",
        help="Não gera a prévia visual PNG (previa.png)",
    )
    parser.add_argument(
        "--overpass-url",
        type=str,
        default=None,
        help="Endpoint Overpass alternativo (opcional)",
    )
    parser.add_argument(
        "--input-json",
        type=Path,
        default=None,
        help="Arquivo JSON local no formato Overpass para execução offline",
    )
    parser.add_argument(
        "--save-raw-json",
        action="store_true",
        help="Salva os dados brutos da consulta como osm_raw.json na pasta de saída",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=60,
        help="Timeout em segundos para consulta Overpass (padrão: 60)",
    )
    return parser


def _normalize_bbox_argv(argv: list[str]) -> list[str]:
    """Permite passar `--bbox -53.7,...` com longitude negativa sem o argparse confundir com flag."""
    normalized: list[str] = []
    i = 0
    while i < len(argv):
        token = argv[i]
        if token == "--bbox" and i + 1 < len(argv) and argv[i + 1].startswith("-"):
            normalized.append(f"--bbox={argv[i + 1]}")
            i += 2
        else:
            normalized.append(token)
            i += 1
    return normalized


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    raw_argv = sys.argv[1:] if argv is None else list(argv)
    args = parser.parse_args(_normalize_bbox_argv(raw_argv))

    try:
        bbox = BBox.parse(args.bbox)
        if args.simplify < 0:
            raise ValueError("--simplify não pode ser negativo.")
        if args.min_area < 0:
            raise ValueError("--min-area não pode ser negativo.")
        if args.min_length < 0:
            raise ValueError("--min-length não pode ser negativo.")

        crs = select_crs(bbox, epsg=args.epsg)

        if args.input_json is not None:
            fetch_result = load_osm_json(args.input_json)
        else:
            fetch_result = fetch_osm_data(
                bbox,
                overpass_url=args.overpass_url,
                timeout=args.timeout,
            )

        out_dir: Path = args.out
        out_dir.mkdir(parents=True, exist_ok=True)

        if args.save_raw_json:
            save_osm_json(fetch_result.data, out_dir / "osm_raw.json")

        derive_blocks = not args.no_derive_blocks
        normalized = normalize_osm_data(
            elements=fetch_result.data.get("elements", []),
            bbox=bbox,
            epsg=crs.epsg,
            simplify_tolerance=args.simplify,
            min_area=args.min_area,
            min_length=args.min_length,
            derive_blocks=derive_blocks,
        )

        dxf_path = out_dir / "contexto.dxf"
        write_context_dxf(normalized, dxf_path)
        validation = validate_dxf(dxf_path)

        preview_path: Path | None = None
        if not args.no_preview:
            preview_path = out_dir / "previa.png"
            render_dxf_preview(
                dxf_path=dxf_path,
                png_path=preview_path,
                crs_label=f"EPSG:{crs.epsg} — {crs.name}",
                title=f"Contexto OSM ({bbox.to_string()})",
            )

        report_path = out_dir / "relatorio.md"
        write_report_md(
            output_path=report_path,
            bbox=bbox,
            crs=crs,
            fetch_result=fetch_result,
            normalized=normalized,
            validation=validation,
            simplify_tolerance=args.simplify,
            min_area=args.min_area,
            min_length=args.min_length,
            derive_blocks=derive_blocks,
            preview_path=preview_path,
        )

        print(f"CRS: EPSG:{crs.epsg} ({crs.name})")
        print(f"Origem: {fetch_result.endpoint} ({fetch_result.element_count} elementos brutos)")
        print(f"DXF: {dxf_path} (auditoria: {validation.audit_errors} erro(s), total: {validation.total_entities} entidades)")
        for layer_name in ALL_LAYERS:
            c = validation.counts_by_layer[layer_name]
            print(f"  {layer_name:<20} fechadas={c.closed_polylines:<4} abertas={c.open_polylines:<4} textos={c.texts:<4} total={c.total}")
        print(f"Relatório: {report_path}")
        if preview_path is not None:
            print(f"Prévia PNG: {preview_path}")
        return 0
    except Exception as exc:  # pragma: no cover - tratado na CLI
        print(f"ERRO: {exc}", file=sys.stderr)
        return 1
