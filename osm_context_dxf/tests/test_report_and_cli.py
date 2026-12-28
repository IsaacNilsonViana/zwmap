"""Teste ponta a ponta da CLI em modo offline gerando DXF, relatório e PNG."""

from pathlib import Path

from zwmap_ctx.cli import main

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "osm_sample.json"


def test_cli_offline_end_to_end(tmp_path: Path):
    out_dir = tmp_path / "saida"
    exit_code = main(
        [
            "--bbox",
            "-53.7470,-24.7250,-53.7410,-24.7210",
            "--out",
            str(out_dir),
            "--input-json",
            str(FIXTURE_PATH),
            "--simplify",
            "0.5",
        ]
    )
    assert exit_code == 0

    dxf_path = out_dir / "contexto.dxf"
    report_path = out_dir / "relatorio.md"
    preview_path = out_dir / "previa.png"

    assert dxf_path.exists() and dxf_path.stat().st_size > 0
    assert report_path.exists() and report_path.stat().st_size > 0
    assert preview_path.exists() and preview_path.stat().st_size > 0

    report_text = report_path.read_text(encoding="utf-8")
    assert "EPSG:31982" in report_text
    assert "-53.7470,-24.7250,-53.7410,-24.7210" in report_text
    assert "OpenStreetMap" in report_text
    assert "ODbL" in report_text
    assert "CTX_VIAS_EIXO" in report_text
    assert "CTX_QUADRAS_APROX" in report_text
    assert "Aguarda teste manual de abertura no ZWCAD" in report_text
