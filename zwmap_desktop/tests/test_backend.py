"""Testes offline do backend do zwmap Desktop (coordenadas e importação QGIS/Google Earth)."""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

import ezdxf
import pytest

APP_DIR = Path(__file__).resolve().parents[1]
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from backend.coords import describe_bbox, describe_polygon, latlon_to_utm, parse_coordinate_query
from backend.importers import import_vector_file


def test_latlon_to_utm_toledo_pr():
    res = latlon_to_utm(-24.7232, -53.7430)
    assert res["epsg"] == 31982  # SIRGAS 2000 / UTM 22S
    assert res["zone"] == 22
    assert res["hemisphere"] == "S"
    assert 200_000 < res["easting"] < 300_000
    assert 7_200_000 < res["northing"] < 7_300_000


def test_parse_coordinate_formats():
    dec = parse_coordinate_query("-24.7232, -53.7430")
    assert dec is not None
    assert dec["format"] == "decimal"
    assert pytest.approx(dec["lat"], abs=1e-4) == -24.7232

    dms = parse_coordinate_query("""24°43'23.5"S 53°44'34.8"W""")
    assert dms is not None
    assert dms["format"] == "dms"
    assert pytest.approx(dms["lat"], abs=1e-3) == -24.7232
    assert pytest.approx(dms["lon"], abs=1e-3) == -53.7430

    utm = parse_coordinate_query("UTM 22S 222500 7262500")
    assert utm is not None
    assert utm["format"] == "utm"
    assert -25.0 < utm["lat"] < -24.0


def test_describe_bbox():
    info = describe_bbox(-53.7510, -24.7285, -53.7380, -24.7180)
    assert info["epsg"] == 31982
    assert info["within_export_limit"] is True
    assert info["width_m"] > 1000
    assert info["height_m"] > 1000
    assert info["area_ha"] > 100


def test_describe_polygon():
    # Triângulo aproximado em Toledo/PR
    poly = [
        [-53.7500, -24.7250],
        [-53.7400, -24.7250],
        [-53.7450, -24.7180],
    ]
    info = describe_polygon(poly)
    assert info["epsg"] == 31982
    assert info["vertex_count"] == 3
    assert info["within_export_limit"] is True
    assert info["area_ha"] > 10
    assert info["perimeter_m"] > 1000


def test_normalize_clip_polygon_wgs84():
    from zwmap_ctx.layers import LAYER_EDIFICACOES
    from zwmap_ctx.normalize import normalize_osm_data
    from zwmap_ctx.projection import BBox

    bbox = BBox(-53.7500, -24.7250, -53.7400, -24.7180)
    # Edificação no canto superior direito (fora do triângulo inferior esquerdo)
    elements = [
        {
            "type": "way",
            "id": 1,
            "tags": {"building": "yes"},
            "geometry": [
                {"lat": -24.7185, "lon": -53.7408},
                {"lat": -24.7185, "lon": -53.7402},
                {"lat": -24.7181, "lon": -53.7402},
                {"lat": -24.7181, "lon": -53.7408},
                {"lat": -24.7185, "lon": -53.7408},
            ],
        },
        {
            "type": "way",
            "id": 2,
            "tags": {"building": "yes"},
            "geometry": [
                {"lat": -24.7248, "lon": -53.7495},
                {"lat": -24.7248, "lon": -53.7485},
                {"lat": -24.7240, "lon": -53.7485},
                {"lat": -24.7240, "lon": -53.7495},
                {"lat": -24.7248, "lon": -53.7495},
            ],
        },
    ]
    triangle = [
        (-53.7500, -24.7250),
        (-53.7450, -24.7250),
        (-53.7500, -24.7200),
    ]
    normalized = normalize_osm_data(
        elements=elements,
        bbox=bbox,
        epsg=31982,
        clip_polygon_wgs84=triangle,
        derive_blocks=False,
    )
    assert len(normalized.polygons_by_layer[LAYER_EDIFICACOES]) == 1


def test_import_kml_and_kmz(tmp_path: Path):
    kml_content = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <Placemark>
      <name>Lote Teste</name>
      <Polygon>
        <outerBoundaryIs>
          <LinearRing>
            <coordinates>-53.745,-24.725,0 -53.743,-24.725,0 -53.743,-24.723,0 -53.745,-24.723,0 -53.745,-24.725,0</coordinates>
          </LinearRing>
        </outerBoundaryIs>
      </Polygon>
    </Placemark>
    <Placemark>
      <name>Marco</name>
      <Point><coordinates>-53.744,-24.724,0</coordinates></Point>
    </Placemark>
  </Document>
</kml>
"""
    kml_path = tmp_path / "area.kml"
    kml_path.write_text(kml_content, encoding="utf-8")

    layer = import_vector_file(kml_path)
    assert layer["format"] == "KML"
    assert layer["feature_count"] == 2
    assert layer["geometry_types"]["Polygon"] == 1
    assert layer["geometry_types"]["Point"] == 1
    assert layer["bounds"] is not None

    kmz_path = tmp_path / "area.kmz"
    with zipfile.ZipFile(kmz_path, "w") as zf:
        zf.writestr("doc.kml", kml_content)

    kmz_layer = import_vector_file(kmz_path)
    assert kmz_layer["format"] == "KMZ"
    assert kmz_layer["feature_count"] == 2


def test_import_geojson(tmp_path: Path):
    gj = tmp_path / "qgis.geojson"
    gj.write_text(
        """{"type":"FeatureCollection","features":[{"type":"Feature","properties":{"nome":"Eixo"},"geometry":{"type":"LineString","coordinates":[[-53.75,-24.72],[-53.74,-24.72]]}}]}""",
        encoding="utf-8",
    )
    layer = import_vector_file(gj)
    assert layer["format"] == "GEOJSON"
    assert layer["feature_count"] == 1


def test_import_gpx(tmp_path: Path):
    gpx = tmp_path / "rota.gpx"
    gpx.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1"><wpt lat="-24.723" lon="-53.743"><name>Ponto A</name></wpt></gpx>""",
        encoding="utf-8",
    )
    layer = import_vector_file(gpx)
    assert layer["format"] == "GPX"
    assert layer["feature_count"] == 1


def test_import_csv(tmp_path: Path):
    csv_file = tmp_path / "pontos.csv"
    csv_file.write_text("nome;lat;lon\nMarco 1;-24.7232;-53.7430\nMarco 2;-24.7240;-53.7420\n", encoding="utf-8")
    layer = import_vector_file(csv_file)
    assert layer["format"] == "CSV"
    assert layer["feature_count"] == 2


def test_import_dxf(tmp_path: Path):
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_lwpolyline([(222500, 7262500), (222700, 7262500), (222700, 7262700), (222500, 7262700)], close=True)
    dxf_path = tmp_path / "lote.dxf"
    doc.saveas(dxf_path)

    layer = import_vector_file(dxf_path)
    assert layer["format"] == "DXF"
    assert layer["feature_count"] == 1
    lon, lat = layer["geojson"]["features"][0]["geometry"]["coordinates"][0][0]
    assert -56.0 < lon < -50.0
    assert -26.0 < lat < -22.0
