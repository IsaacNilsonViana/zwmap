"""Testes offline de classificação OSM, normalização, quadras aproximadas e rótulos."""

import json
from pathlib import Path

import pytest

from zwmap_ctx.layers import (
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
from zwmap_ctx.normalize import classify_osm_tags, normalize_osm_data
from zwmap_ctx.projection import BBox

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "osm_sample.json"
FIXTURE_BBOX = BBox.parse("-53.7470,-24.7250,-53.7410,-24.7210")


@pytest.mark.parametrize(
    ("tags", "is_closed", "expected"),
    [
        ({"highway": "residential"}, False, (LAYER_VIAS_EIXO, "line")),
        ({"highway": "proposed"}, False, None),
        ({"building": "yes"}, True, (LAYER_EDIFICACOES, "polygon")),
        ({"building": "no"}, True, None),
        ({"waterway": "stream"}, False, (LAYER_HIDRO_LINHA, "line")),
        ({"waterway": "riverbank"}, True, (LAYER_HIDRO_AREA, "polygon")),
        ({"natural": "water"}, True, (LAYER_HIDRO_AREA, "polygon")),
        ({"landuse": "reservoir"}, True, (LAYER_HIDRO_AREA, "polygon")),
        ({"leisure": "park"}, True, (LAYER_AREA_VERDE, "polygon")),
        ({"landuse": "forest"}, True, (LAYER_AREA_VERDE, "polygon")),
        ({"natural": "wood"}, True, (LAYER_AREA_VERDE, "polygon")),
        ({"boundary": "administrative"}, False, (LAYER_LIMITES, "line")),
        ({"amenity": "bench"}, False, None),
    ],
)
def test_classify_osm_tags(tags, is_closed, expected):
    assert classify_osm_tags(tags, is_closed=is_closed) == expected


def test_normalize_fixture_cleaning_blocks_and_labels():
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    result = normalize_osm_data(
        elements=payload["elements"],
        bbox=FIXTURE_BBOX,
        epsg=31982,
        simplify_tolerance=0.5,
        min_area=4.0,
        min_length=1.0,
        derive_blocks=True,
    )

    # 1 duplicate street (id 1005 == id 1001) removed -> 5 unique streets
    assert len(result.lines_by_layer[LAYER_VIAS_EIXO]) == 5
    assert result.stats.duplicates_removed >= 1

    # 1 tiny building (id 2002 < 4 m²) removed -> 1 simple way + 1 multipolygon with hole
    assert len(result.polygons_by_layer[LAYER_EDIFICACOES]) == 2
    assert result.stats.tiny_polygons_removed >= 1
    assert any(len(p.interiors) == 1 for p in result.polygons_by_layer[LAYER_EDIFICACOES])

    # Other geometries present
    assert len(result.lines_by_layer[LAYER_HIDRO_LINHA]) == 1
    assert len(result.polygons_by_layer[LAYER_HIDRO_AREA]) == 1
    assert len(result.polygons_by_layer[LAYER_AREA_VERDE]) == 1
    assert len(result.lines_by_layer[LAYER_LIMITES]) == 1

    # Approximate block derived from the 4 intersecting named streets
    assert len(result.polygons_by_layer[LAYER_QUADRAS_APROX]) == 1

    # Only real names become labels (4 named streets; unnamed service street skipped)
    street_names = {lbl.text for lbl in result.labels_by_layer[LAYER_VIAS_NOME]}
    assert street_names == {
        "Rua Teste Norte",
        "Rua Teste Sul",
        "Avenida Teste Oeste",
        "Avenida Teste Leste",
    }
    feature_names = {lbl.text for lbl in result.labels_by_layer[LAYER_TEXTOS]}
    assert feature_names == {"Córrego Exemplo", "Lago Exemplo", "Parque Exemplo"}
