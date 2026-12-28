"""Ponte Python <-> JavaScript exposta ao window.pywebview.api."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

import webview

from backend.coords import describe_bbox, describe_polygon, latlon_to_utm, parse_coordinate_query
from backend.exporter import export_area_to_dxf
from backend.geocoder import search_places
from backend.importers import SUPPORTED_EXTENSIONS, import_vector_file


class ZwmapApi:
    """API de ações nativas (diálogos de arquivo, QGIS/GE import, busca, coordenadas, DXF)."""

    def __init__(self, default_out_dir: Path | None = None) -> None:
        self._window: webview.Window | None = None
        self._default_out_dir = default_out_dir or (Path.home() / "Documents" / "zwmap_exports")
        self._import_counter = 0

    def attach_window(self, window: webview.Window) -> None:
        self._window = window

    def get_initial_config(self) -> dict[str, Any]:
        return {
            "default_out_dir": str(self._default_out_dir),
            "supported_extensions": list(SUPPORTED_EXTENSIONS),
            # Centro inicial: Toledo, PR (onde há exemplos do projeto)
            "initial_center": [-24.7232, -53.7430],
            "initial_zoom": 14,
        }

    def search_places(self, query: str, limit: int = 6) -> dict[str, Any]:
        try:
            # Primeiro tenta interpretar como coordenada direta
            coord = parse_coordinate_query(query)
            if coord is not None:
                return {"ok": True, "type": "coordinate", "coordinate": coord, "results": []}
            results = search_places(query, limit=limit)
            return {"ok": True, "type": "places", "results": results}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "results": []}

    def parse_coordinate(self, text: str) -> dict[str, Any]:
        try:
            coord = parse_coordinate_query(text)
            if coord is None:
                return {
                    "ok": False,
                    "error": (
                        "Formato não reconhecido. Ex.: -24.7232, -53.7430 | "
                        "24°43'23\"S 53°44'34\"W | UTM 22S 222500 7262500"
                    ),
                }
            return {"ok": True, "coordinate": coord}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def latlon_to_utm(self, lat: float, lon: float) -> dict[str, Any]:
        try:
            return {"ok": True, **latlon_to_utm(float(lat), float(lon))}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def describe_bbox(self, bbox: list[float], epsg: int | None = None) -> dict[str, Any]:
        try:
            if len(bbox) != 4:
                raise ValueError("BBox deve conter 4 valores.")
            info = describe_bbox(bbox[0], bbox[1], bbox[2], bbox[3], epsg=epsg)
            return {"ok": True, **info}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def describe_polygon(self, polygon: list[list[float]], epsg: int | None = None) -> dict[str, Any]:
        try:
            info = describe_polygon(polygon, epsg=epsg)
            return {"ok": True, **info}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def pick_and_import_files(self) -> dict[str, Any]:
        if self._window is None:
            return {"ok": False, "error": "Janela não inicializada."}
        file_types = (
            "Arquivos GIS/CAD (*.kml;*.kmz;*.geojson;*.json;*.gpx;*.shp;*.zip;*.csv;*.dxf)",
            "Google Earth (*.kml;*.kmz)",
            "QGIS / Vetor (*.geojson;*.json;*.shp;*.zip;*.gpx)",
            "CAD / Planilha (*.dxf;*.csv)",
            "Todos os arquivos (*.*)",
        )
        selected = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=True,
            file_types=file_types,
        )
        if not selected:
            return {"ok": True, "cancelled": True, "layers": [], "errors": []}
        return self.import_files(list(selected))

    def import_files(self, paths: list[str]) -> dict[str, Any]:
        layers: list[dict[str, Any]] = []
        errors: list[str] = []
        for p in paths:
            try:
                layer = import_vector_file(p, color_index=self._import_counter)
                self._import_counter += 1
                layers.append(layer)
            except Exception as exc:
                errors.append(f"{Path(p).name}: {exc}")
        return {"ok": len(layers) > 0 or not errors, "layers": layers, "errors": errors}

    def pick_output_folder(self) -> dict[str, Any]:
        if self._window is None:
            return {"ok": False, "error": "Janela não inicializada."}
        selected = self._window.create_file_dialog(
            webview.FOLDER_DIALOG,
            directory=str(self._default_out_dir) if self._default_out_dir.exists() else str(Path.home()),
        )
        if not selected:
            return {"ok": True, "cancelled": True}
        folder = selected[0] if isinstance(selected, (list, tuple)) else str(selected)
        self._default_out_dir = Path(folder)
        return {"ok": True, "folder": str(folder)}

    def export_dxf(self, params: dict[str, Any]) -> dict[str, Any]:
        try:
            bbox = params.get("bbox")
            out_dir = params.get("out_dir") or str(self._default_out_dir)
            epsg_raw = params.get("epsg")
            epsg = int(epsg_raw) if epsg_raw not in (None, "", 0) else None
            result = export_area_to_dxf(
                bbox_coords=bbox,
                out_dir=out_dir,
                epsg=epsg,
                simplify=float(params.get("simplify", 0.5)),
                min_area=float(params.get("min_area", 4.0)),
                min_length=float(params.get("min_length", 1.0)),
                derive_blocks=bool(params.get("derive_blocks", True)),
                save_raw_json=bool(params.get("save_raw_json", False)),
                timeout=int(params.get("timeout", 60)),
                clip_polygon=params.get("clip_polygon"),
                enabled_layers=params.get("enabled_layers"),
            )
            return result
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def open_path(self, path_str: str) -> dict[str, Any]:
        try:
            target = Path(path_str)
            if not target.exists():
                return {"ok": False, "error": f"Caminho não encontrado: {target}"}
            if os.name == "nt":
                os.startfile(str(target))  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", str(target)])
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
