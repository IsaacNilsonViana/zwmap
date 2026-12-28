"""Gera um GIF animado realista demonstrando o fluxo de uso do zwmap Desktop.
Usa o mapa real `previa.png` (Lago Municipal de Toledo - PR) e a logo oficial `zwmap_logo.png`.
"""
from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(r"C:\Users\Isaac Nilson Viana\Documents\zwmap")
PREVIA_PATH = ROOT / "osm_context_dxf" / "exemplos" / "toledo_pr" / "previa.png"
LOGO_PATH = ROOT / "zwmap_desktop" / "ui" / "assets" / "zwmap_logo.png"
OUT_DIR = ROOT / "docs" / "assets"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_GIF = OUT_DIR / "zwmap-demo.gif"

W, H = 960, 560

# Cores oficiais do zwmap (styles.css)
BG = (245, 242, 236)
SURFACE = (250, 248, 245)
CARD = (255, 255, 255)
INK = (29, 36, 32)
MUTED = (86, 97, 91)
SUBTLE = (120, 130, 124)
BORDER = (212, 210, 204)
ACCENT = (31, 92, 67)
ACCENT_SOFT = (224, 237, 231)
AMBER = (180, 83, 9)
BLUE = (43, 108, 176)


def load_font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
    candidates = []
    if mono:
        candidates = [
            r"C:\Windows\Fonts\consolab.ttf" if bold else r"C:\Windows\Fonts\consola.ttf",
            r"C:\Windows\Fonts\CascadiaMono.ttf",
            r"C:\Windows\Fonts\lucon.ttf",
        ]
    else:
        candidates = [
            r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        ]
    for path in candidates:
        p = Path(path)
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


FONT_SM = load_font(11)
FONT_SM_B = load_font(11, bold=True)
FONT_MD = load_font(13)
FONT_MD_B = load_font(13, bold=True)
FONT_LG_B = load_font(16, bold=True)
FONT_MONO = load_font(11, mono=True)
FONT_MONO_B = load_font(11, bold=True, mono=True)


def cover_resize(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    iw, ih = img.size
    scale = max(target_w / iw, target_h / ih)
    nw, nh = int(iw * scale), int(ih * scale)
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - target_w) // 2
    top = (nh - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def draw_cursor(draw: ImageDraw.ImageDraw, x: int, y: int, crosshair: bool = False) -> None:
    if crosshair:
        draw.line((x - 10, y, x + 10, y), fill=ACCENT, width=2)
        draw.line((x, y - 10, x, y + 10), fill=ACCENT, width=2)
        draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill=CARD, outline=ACCENT, width=2)
    else:
        pts = [(x, y), (x, y + 16), (x + 4, y + 12), (x + 8, y + 19), (x + 11, y + 17), (x + 7, y + 10), (x + 13, y + 10)]
        draw.polygon(pts, fill=INK, outline=CARD)


def map_coords(mx: int, my: int, map_w: int, map_h: int) -> tuple[float, float, float, float]:
    # BBox real de toledo_pr
    min_lon, max_lon = -53.7515, -53.7375
    min_lat, max_lat = -24.7258, -24.7204
    min_e, max_e = 221651.85, 223080.79
    min_n, max_n = 7262616.92, 7263243.33
    rx = max(0.0, min(1.0, mx / map_w))
    ry = max(0.0, min(1.0, 1.0 - my / map_h))
    lon = min_lon + (max_lon - min_lon) * rx
    lat = min_lat + (max_lat - min_lat) * ry
    e = min_e + (max_e - min_e) * rx
    n = min_n + (max_n - min_n) * ry
    return lat, lon, e, n


def draw_rounded_shadow_rect(base: Image.Image, box: tuple[int, int, int, int], radius: int = 10, fill=SURFACE, outline=BORDER) -> None:
    d = ImageDraw.Draw(base)
    x0, y0, x1, y1 = box
    d.rounded_rectangle((x0, y0 + 2, x1, y1 + 2), radius=radius, fill=(215, 212, 205))
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=1)


def ease_out(t: float) -> float:
    return 1.0 - (1.0 - t) ** 3


def main() -> None:
    previa = Image.open(PREVIA_PATH).convert("RGB")
    logo = Image.open(LOGO_PATH).convert("RGBA").resize((24, 24), Image.Resampling.LANCZOS)

    # Fundo do mapa: versão levemente estilizada + versão nítida final
    sidebar_w = 278
    map_x0 = 0
    map_w = W - sidebar_w
    map_h = H - 30  # barra de janela Windows

    map_sharp = cover_resize(previa, map_w, map_h)

    # Versão "mapa base" (leve dessaturação para simular transição base -> DXF)
    map_base_rgba = map_sharp.convert("RGBA")
    tint = Image.new("RGBA", map_sharp.size, (242, 238, 229, 85))
    map_base = Image.alpha_composite(map_base_rgba, tint).convert("RGB")

    # Seleção do bbox sobre o Lago Municipal de Toledo
    sel_x0, sel_y0 = 158, 92
    sel_x1, sel_y1 = 492, 412

    frames: list[Image.Image] = []
    durations: list[int] = []

    layers = [
        ("CTX_VIAS_EIXO", "183", True),
        ("CTX_VIAS_NOME", "47", True),
        ("CTX_QUADRAS_APROX", "91", True),
        ("CTX_EDIFICACOES", "1156", True),
        ("CTX_HIDRO_AREA", "10", True),
        ("CTX_AREA_VERDE", "121", True),
        ("CTX_TEXTOS", "6", True),
    ]

    total_frames = 44
    for i in range(total_frames):
        # Fases:
        # 0..7   : Busca e navegação no mapa (Toledo - PR)
        # 8..18  : Desenhando retângulo de seleção sobre o Lago Municipal
        # 19..27 : Exportando DXF (barra de progresso 0% -> 100%)
        # 28..35 : Prévia DXF pronta + métricas + 1756 entidades
        # 36..43 : Hold final com destaque nos arquivos gerados
        frame = Image.new("RGB", (W, H), BG)
        draw = ImageDraw.Draw(frame)

        # Window chrome bar
        draw.rectangle((0, 0, W, 30), fill=(238, 235, 229))
        draw.line((0, 30, W, 30), fill=BORDER, width=1)
        draw.ellipse((14, 10, 24, 20), fill=(195, 192, 185))
        draw.ellipse((32, 10, 42, 20), fill=(195, 192, 185))
        draw.ellipse((50, 10, 60, 20), fill=(195, 192, 185))
        draw.text((76, 8), "zwmap v0.1.0 — Estúdio Cartográfico Desktop (Windows x64)", fill=MUTED, font=FONT_SM_B)

        # Map area
        if i >= 28:
            map_img = map_sharp.copy()
        else:
            map_img = map_base.copy()
        frame.paste(map_img, (map_x0, 30))

        # Topbar floating chip inside map
        draw_rounded_shadow_rect(frame, (14, 42, 128, 78), radius=8, fill=SURFACE)
        frame.paste(logo, (22, 48), logo)
        draw.text((52, 51), "zwmap", fill=INK, font=FONT_LG_B)

        # Search bar
        draw_rounded_shadow_rect(frame, (136, 42, 434, 78), radius=8, fill=CARD)
        query = "Lago Municipal de Toledo, PR"
        if i < 6:
            typed_len = min(len(query), int((i + 1) * len(query) / 6))
            shown_q = query[:typed_len] + "|"
        else:
            shown_q = query
        draw.text((150, 52), shown_q, fill=INK, font=FONT_MD)

        # Mode badge pill
        if i < 8:
            step_label = "1 · Buscar & Inspecionar"
            pill_bg, pill_fg = SURFACE, MUTED
        elif i < 19:
            step_label = "2 · Selecionar Área (BBox)"
            pill_bg, pill_fg = ACCENT_SOFT, ACCENT
        elif i < 28:
            step_label = "3 · Exportando DXF..."
            pill_bg, pill_fg = (254, 243, 199), AMBER
        else:
            step_label = "4 · DXF Pronto · 0 erros"
            pill_bg, pill_fg = ACCENT, CARD
        draw.rounded_rectangle((444, 46, 636, 74), radius=14, fill=pill_bg, outline=BORDER if i < 28 else ACCENT)
        draw.text((458, 52), step_label, fill=pill_fg, font=FONT_SM_B)

        # Cursor & Selection box
        cur_x, cur_y = 320, 260
        is_crosshair = False
        if i < 8:
            t = ease_out(i / 7.0)
            cur_x = int(200 + 180 * t)
            cur_y = int(170 + 100 * math.sin(t * 2.1))
        elif 8 <= i <= 18:
            is_crosshair = True
            t = ease_out((i - 8) / 10.0)
            bx1 = int(sel_x0 + (sel_x1 - sel_x0) * t)
            by1 = int(sel_y0 + (sel_y1 - sel_y0) * t)
            # Overlay rectangle
            ov = Image.new("RGBA", (map_w, map_h), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            od.rectangle((sel_x0, sel_y0, bx1, by1), fill=(31, 92, 67, 36), outline=(31, 92, 67, 235), width=2)
            # Corner handles
            for cx, cy in [(sel_x0, sel_y0), (bx1, sel_y0), (sel_x0, by1), (bx1, by1)]:
                od.rectangle((cx - 4, cy - 4, cx + 4, cy + 4), fill=(255, 255, 255, 255), outline=(31, 92, 67, 255), width=2)
            frame_rgb = frame.crop((map_x0, 30, map_x0 + map_w, 30 + map_h)).convert("RGBA")
            frame.paste(Image.alpha_composite(frame_rgb, ov).convert("RGB"), (map_x0, 30))
            cur_x, cur_y = bx1, by1 + 30
        elif 19 <= i < 28:
            # Fixed bbox
            ov = Image.new("RGBA", (map_w, map_h), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            od.rectangle((sel_x0, sel_y0, sel_x1, sel_y1), fill=(31, 92, 67, 26), outline=(31, 92, 67, 230), width=2)
            # Scanline animation
            scan_y = int(sel_y0 + ((i - 19) / 8.0) * (sel_y1 - sel_y0))
            od.line((sel_x0, scan_y, sel_x1, scan_y), fill=(31, 92, 67, 255), width=3)
            frame_rgb = frame.crop((map_x0, 30, map_x0 + map_w, 30 + map_h)).convert("RGBA")
            frame.paste(Image.alpha_composite(frame_rgb, ov).convert("RGB"), (map_x0, 30))
            cur_x, cur_y = W - 135, 420
        else:
            # Highlight finished DXF border
            ov = Image.new("RGBA", (map_w, map_h), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            od.rectangle((sel_x0, sel_y0, sel_x1, sel_y1), outline=(31, 92, 67, 210), width=2)
            od.rounded_rectangle((sel_x0 + 8, sel_y0 + 8, sel_x0 + 206, sel_y0 + 32), radius=5, fill=(29, 36, 32, 220))
            od.text((sel_x0 + 16, sel_y0 + 13), "84,8 ha · SIRGAS 2000 / 22S", fill=(255, 255, 255, 255), font=FONT_MONO_B)
            frame_rgb = frame.crop((map_x0, 30, map_x0 + map_w, 30 + map_h)).convert("RGBA")
            frame.paste(Image.alpha_composite(frame_rgb, ov).convert("RGB"), (map_x0, 30))
            cur_x, cur_y = W - 140, 466

        # Live coordinate chip bottom-left
        lat, lon, east, north = map_coords(cur_x if cur_x < map_w else 330, max(0, cur_y - 30), map_w, map_h)
        draw_rounded_shadow_rect(frame, (14, H - 52, 412, H - 14), radius=8, fill=SURFACE)
        draw.text(
            (26, H - 40),
            f"WGS84 {lat:.5f}, {lon:.5f}  ·  E {east:,.0f}  N {north:,.0f} m".replace(",", "."),
            fill=INK,
            font=FONT_MONO,
        )

        # Right sidebar (Inspector & Export panel)
        sx0 = map_w
        draw.rectangle((sx0, 30, W, H), fill=SURFACE)
        draw.line((sx0, 30, sx0, H), fill=BORDER, width=1)

        draw.text((sx0 + 18, 46), "EXPORTAÇÃO DXF", fill=MUTED, font=FONT_SM_B)
        draw.text((sx0 + 18, 64), "SIRGAS 2000 / UTM 22S", fill=INK, font=FONT_MD_B)
        draw.text((sx0 + 18, 84), "EPSG:31982 · AC1024 (metros)", fill=SUBTLE, font=FONT_MONO)

        draw.line((sx0 + 18, 108, W - 18, 108), fill=BORDER, width=1)
        draw.text((sx0 + 18, 118), "LAYERS DO CONTEXTO", fill=MUTED, font=FONT_SM_B)

        ly = 140
        for name, count, active in layers:
            draw.rounded_rectangle((sx0 + 18, ly, W - 18, ly + 28), radius=6, fill=CARD, outline=BORDER)
            check_color = ACCENT if (i >= 18 or active) else BORDER
            draw.rounded_rectangle((sx0 + 26, ly + 7, sx0 + 40, ly + 21), radius=3, fill=check_color)
            draw.text((sx0 + 30, ly + 7), "✓", fill=CARD, font=FONT_SM_B)
            draw.text((sx0 + 48, ly + 7), name, fill=INK, font=FONT_MONO)
            count_text = count if i >= 28 else "—"
            draw.text((W - 58, ly + 7), count_text, fill=ACCENT if i >= 28 else SUBTLE, font=FONT_MONO_B)
            ly += 33

        # Status / Action box at bottom of sidebar
        box_y = 382
        if i < 19:
            draw.rounded_rectangle((sx0 + 18, box_y, W - 18, box_y + 52), radius=8, fill=CARD, outline=BORDER)
            draw.text((sx0 + 30, box_y + 10), "Área selecionada", fill=MUTED, font=FONT_SM)
            area_val = "0,0 ha (desenhe no mapa)" if i < 8 else f"{84.8 * ease_out((i - 8) / 10.0):.1f} ha · 1.429 × 627 m".replace(".", ",")
            draw.text((sx0 + 30, box_y + 27), area_val, fill=INK, font=FONT_MONO_B)
            draw.rounded_rectangle((sx0 + 18, 448, W - 18, 492), radius=8, fill=ACCENT if i >= 16 else (130, 148, 139))
            draw.text((sx0 + 78, 462), "Gerar DXF Métrico", fill=CARD, font=FONT_MD_B)
        elif 19 <= i < 28:
            pct = (i - 19) / 8.0
            draw.rounded_rectangle((sx0 + 18, box_y, W - 18, box_y + 52), radius=8, fill=CARD, outline=ACCENT)
            draw.text((sx0 + 30, box_y + 10), "Processando OpenStreetMap...", fill=ACCENT, font=FONT_SM_B)
            draw.rounded_rectangle((sx0 + 30, box_y + 30, W - 30, box_y + 40), radius=4, fill=ACCENT_SOFT)
            pw = max(12, int((W - 60 - sx0) * pct))
            draw.rounded_rectangle((sx0 + 30, box_y + 30, sx0 + 30 + pw, box_y + 40), radius=4, fill=ACCENT)
            draw.rounded_rectangle((sx0 + 18, 448, W - 18, 492), radius=8, fill=(130, 148, 139))
            draw.text((sx0 + 82, 462), f"Exportando {int(pct * 100)}%", fill=CARD, font=FONT_MD_B)
        else:
            draw.rounded_rectangle((sx0 + 18, box_y, W - 18, box_y + 62), radius=8, fill=ACCENT_SOFT, outline=ACCENT)
            draw.text((sx0 + 30, box_y + 9), "✓ 1.756 entidades · 0 erros", fill=ACCENT, font=FONT_SM_B)
            draw.text((sx0 + 30, box_y + 27), "contexto.dxf · previa.png", fill=INK, font=FONT_MONO)
            draw.text((sx0 + 30, box_y + 42), "relatorio.md  (ODbL 1.0)", fill=MUTED, font=FONT_MONO)
            draw.rounded_rectangle((sx0 + 18, 456, W - 18, 496), radius=8, fill=ACCENT)
            draw.text((sx0 + 68, 468), "Abrir no ZWCAD / Pasta", fill=CARD, font=FONT_MD_B)

        draw.text((sx0 + 18, H - 30), "© OpenStreetMap contributors · ODbL", fill=SUBTLE, font=FONT_SM)

        # Draw cursor on top
        draw_cursor(draw, cur_x, cur_y, crosshair=is_crosshair)

        # Convert to adaptive palette for compact crisp GIF
        frames.append(frame.quantize(colors=128, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE))
        if i in (0, 27):
            durations.append(450)
        elif i >= 36:
            durations.append(240)
        else:
            durations.append(120)

    frames[0].save(
        OUT_GIF,
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    print(f"Saved {OUT_GIF} ({OUT_GIF.stat().st_size / 1024:.1f} KB, {len(frames)} frames)")


if __name__ == "__main__":
    main()
