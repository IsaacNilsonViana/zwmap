"""Testes offline de projeção e seleção automática de CRS."""

import pytest
from shapely.geometry import Point

from zwmap_ctx.projection import BBox, build_transformer, project_geometry, select_crs


def test_parse_bbox_valid_and_invalid():
    bbox = BBox.parse("-53.7470,-24.7250,-53.7410,-24.7210")
    assert bbox.min_lon == pytest.approx(-53.7470)
    assert bbox.max_lat == pytest.approx(-24.7210)
    assert bbox.center() == pytest.approx((-53.7440, -24.7230))

    with pytest.raises(ValueError):
        BBox.parse("-53.7,-24.7,-53.7")
    with pytest.raises(ValueError):
        BBox.parse("-53.7,-24.7,-53.8,-24.6")


@pytest.mark.parametrize(
    ("bbox_str", "expected_epsg"),
    [
        ("-53.7510,-24.7285,-53.7380,-24.7180", 31982),  # Toledo / PR -> SIRGAS 2000 / UTM 22S
        ("-54.60,-25.56,-54.56,-25.52", 31981),          # Foz do Iguaçu / PR -> SIRGAS 2000 / UTM 21S
        ("-46.65,-23.56,-46.61,-23.53", 31983),          # São Paulo -> SIRGAS 2000 / UTM 23S
        ("139.68,35.67,139.72,35.70", 32654),            # Tóquio -> WGS 84 / UTM 54N
        ("-0.14,51.49,-0.10,51.52", 32630),              # Londres -> WGS 84 / UTM 30N
        ("151.19,-33.88,151.23,-33.85", 32756),          # Sydney -> WGS 84 / UTM 56S
    ],
)
def test_auto_select_crs(bbox_str, expected_epsg):
    crs = select_crs(BBox.parse(bbox_str))
    assert crs.epsg == expected_epsg
    assert crs.source == "Automático"


def test_explicit_epsg_override_and_reject_geographic():
    bbox = BBox.parse("-53.75,-24.73,-53.74,-24.72")
    crs = select_crs(bbox, epsg=32722)
    assert crs.epsg == 32722
    assert crs.source == "Explícito (--epsg)"

    with pytest.raises(ValueError, match="projetado"):
        select_crs(bbox, epsg=4326)


def test_project_known_coordinate_toledo_pr():
    transformer = build_transformer(31982)
    projected = project_geometry(Point(-53.7445, -24.72325), transformer)
    # Coordenada aproximada do centro/Lago de Toledo em SIRGAS 2000 / UTM 22S
    assert 221_000.0 <= projected.x <= 224_000.0
    assert 7_262_000.0 <= projected.y <= 7_264_500.0
