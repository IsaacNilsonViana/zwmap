"""Testes offline de geração e validação programática do DXF."""

import json
from pathlib import Path

import ezdxf

from zwmap_ctx.dxf_writer import validate_dxf, write_context_dxf
from zwmap_ctx.layers import (
    ALL_LAYERS,
    LAYER_AREA_VERDE,
    LAYER_EDIFICACOES,
    LAYER_HIDRO_AREA,
    LAYER_HIDRO_LINHA,
    LAYER_LIMITES,
    LAYER_QUADRAS_APROX,
    LAYER_TEXTOS,
    LAYER_VIAS_EIXO,
    LAYER_VIAS_NOME,
)
from zwmap_ctx.normalize import normalize_osm_data
from zwmap_ctx.projection import BBox

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "osm_sample.json"
FIXTURE_BBOX = BBox.parse("-53.7470,-24.7250,-53.7410,-24.7210")


def test_write_and_validate_dxf(tmp_path: Path):
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    normalized = normalize_osm_data(
        elements=payload["elements"],
        bbox=FIXTURE_BBOX,
        epsg=31982,
        simplify_tolerance=0.5,
        min_area=4.0,
        min_length=1.0,
        derive_blocks=True,
    )

    dxf_path = tmp_path / "contexto.dxf"
    write_context_dxf(normalized, dxf_path)
    validation = validate_dxf(dxf_path)

    assert validation.audit_errors == 0
    assert validation.insunits == 6
    assert validation.measurement == 1
    for layer_name in ALL_LAYERS:
        assert layer_name in validation.layers_present

    # Polygon layers -> closed polylines (multipolygon building adds 1 hole ring => 3 closed)
    assert validation.counts_by_layer[LAYER_EDIFICACOES].closed_polylines == 3
    assert validation.counts_by_layer[LAYER_HIDRO_AREA].closed_polylines == 1
    assert validation.counts_by_layer[LAYER_AREA_VERDE].closed_polylines == 1
    assert validation.counts_by_layer[LAYER_QUADRAS_APROX].closed_polylines == 1

    # Line layers -> open polylines
    assert validation.counts_by_layer[LAYER_VIAS_EIXO].open_polylines == 5
    assert validation.counts_by_layer[LAYER_HIDRO_LINHA].open_polylines == 1
    assert validation.counts_by_layer[LAYER_LIMITES].open_polylines == 1

    # Text layers
    assert validation.counts_by_layer[LAYER_VIAS_NOME].texts == 4
    assert validation.counts_by_layer[LAYER_TEXTOS].texts == 3

    # Direct check of LWPOLYLINE flags via ezdxf
    doc = ezdxf.readfile(dxf_path)
    for entity in doc.modelspace():
        if entity.dxftype() == "LWPOLYLINE":
            if entity.dxf.layer in {
                LAYER_EDIFICACOES,
                LAYER_HIDRO_AREA,
                LAYER_AREA_VERDE,
                LAYER_QUADRAS_APROX,
            }:
                assert entity.closed is True
            elif entity.dxf.layer in {LAYER_VIAS_EIXO, LAYER_HIDRO_LINHA, LAYER_LIMITES}:
                assert entity.closed is False
