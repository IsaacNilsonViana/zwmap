"""Ponto de entrada do aplicativo desktop zwmap (pywebview + Edge WebView2)."""

from __future__ import annotations

import sys
from pathlib import Path

def _get_base_dir() -> Path:
    """Retorna a pasta base (suporta execução normal e bundle PyInstaller)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent


APP_DIR = _get_base_dir()
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import webview

from backend.api import ZwmapApi


def main() -> None:
    ui_index = APP_DIR / "ui" / "index.html"
    icon_path = APP_DIR / "ui" / "assets" / "zwmap.ico"
    api = ZwmapApi()
    window = webview.create_window(
        title="zwmap — Mapa, Coordenadas & Exportação DXF",
        url=ui_index.as_uri(),
        js_api=api,
        width=1360,
        height=840,
        min_size=(960, 620),
        background_color="#f5f2ec",
        text_select=True,
    )
    api.attach_window(window)
    start_kwargs: dict[str, object] = {"debug": False}
    if icon_path.exists():
        start_kwargs["icon"] = str(icon_path)
    webview.start(**start_kwargs)


if __name__ == "__main__":
    main()
