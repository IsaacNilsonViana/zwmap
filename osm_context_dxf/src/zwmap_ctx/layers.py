"""Configuração central de layers DXF, cores (estilo VersaTiles Colorful) e regras OSM."""

from __future__ import annotations

from dataclasses import dataclass

LAYER_FUNDO = "CTX_FUNDO"
LAYER_VIAS_FAIXA = "CTX_VIAS_FAIXA"
LAYER_VIAS_EIXO = "CTX_VIAS_EIXO"
LAYER_VIAS_NOME = "CTX_VIAS_NOME"
LAYER_QUADRAS_APROX = "CTX_QUADRAS_APROX"
LAYER_EDIFICACOES = "CTX_EDIFICACOES"
LAYER_HIDRO_LINHA = "CTX_HIDRO_LINHA"
LAYER_HIDRO_AREA = "CTX_HIDRO_AREA"
LAYER_AREA_VERDE = "CTX_AREA_VERDE"
LAYER_LIMITES = "CTX_LIMITES"
LAYER_TEXTOS = "CTX_TEXTOS"

# Layers principais originais (mantidos para compatibilidade com relatórios e testes)
ALL_LAYERS: tuple[str, ...] = (
    LAYER_VIAS_EIXO,
    LAYER_VIAS_NOME,
    LAYER_QUADRAS_APROX,
    LAYER_EDIFICACOES,
    LAYER_HIDRO_LINHA,
    LAYER_HIDRO_AREA,
    LAYER_AREA_VERDE,
    LAYER_LIMITES,
    LAYER_TEXTOS,
)

# Layers adicionais de representação cartográfica preenchida (estilo VersaTiles Colorful)
VISUAL_LAYERS: tuple[str, ...] = (
    LAYER_FUNDO,
    LAYER_VIAS_FAIXA,
)

DXF_LAYERS: tuple[str, ...] = (
    LAYER_FUNDO,
    LAYER_QUADRAS_APROX,
    LAYER_AREA_VERDE,
    LAYER_HIDRO_AREA,
    LAYER_HIDRO_LINHA,
    LAYER_VIAS_FAIXA,
    LAYER_VIAS_EIXO,
    LAYER_EDIFICACOES,
    LAYER_LIMITES,
    LAYER_VIAS_NOME,
    LAYER_TEXTOS,
)

# Paleta de cores inspirada no estilo VersaTiles Colorful
COLOR_LAND_HEX = "#f5f2ec"
COLOR_LAND_RGB = (245, 242, 236)
COLOR_BLOCK_FILL_HEX = "#f2eee7"
COLOR_BLOCK_FILL_RGB = (242, 238, 231)
COLOR_BLOCK_EDGE_HEX = "#e4dfd7"
COLOR_BLOCK_EDGE_RGB = (228, 223, 215)
COLOR_GREEN_FILL_HEX = "#cbe4b5"
COLOR_GREEN_FILL_RGB = (203, 228, 181)
COLOR_GREEN_EDGE_HEX = "#b4d29b"
COLOR_GREEN_EDGE_RGB = (180, 210, 155)
COLOR_WATER_FILL_HEX = "#b0d2f5"
COLOR_WATER_FILL_RGB = (176, 210, 245)
COLOR_WATER_EDGE_HEX = "#8eb9e5"
COLOR_WATER_EDGE_RGB = (142, 185, 229)
COLOR_WATER_LINE_HEX = "#7ab3ef"
COLOR_WATER_LINE_RGB = (122, 179, 239)
COLOR_ROAD_FILL_HEX = "#ffffff"
COLOR_ROAD_FILL_RGB = (255, 255, 255)
COLOR_ROAD_CASING_HEX = "#d4cfc7"
COLOR_ROAD_CASING_RGB = (212, 207, 199)
COLOR_PATH_HEX = "#bab5ad"
COLOR_PATH_RGB = (186, 181, 173)
COLOR_BUILDING_FILL_HEX = "#ebe2d8"
COLOR_BUILDING_FILL_RGB = (235, 226, 216)
COLOR_BUILDING_EDGE_HEX = "#d5c9bc"
COLOR_BUILDING_EDGE_RGB = (213, 201, 188)
COLOR_BOUNDARY_HEX = "#b8a6bc"
COLOR_BOUNDARY_RGB = (184, 166, 188)
COLOR_STREET_TEXT_HEX = "#383838"
COLOR_STREET_TEXT_RGB = (56, 56, 56)
COLOR_WATER_TEXT_HEX = "#4b739c"
COLOR_WATER_TEXT_RGB = (75, 115, 156)
COLOR_GREEN_TEXT_HEX = "#4d7044"
COLOR_GREEN_TEXT_RGB = (77, 112, 68)


@dataclass(frozen=True)
class LayerStyle:
    """Estilo DXF (ACI + True Color RGB) e visual (prévia PNG) para cada layer."""

    name: str
    description: str
    aci_color: int
    linetype: str
    preview_edge: str
    preview_fill: str | None
    preview_linewidth: float
    preview_alpha: float
    zorder: int
    text_height: float | None = None
    rgb_edge: tuple[int, int, int] | None = None
    rgb_fill: tuple[int, int, int] | None = None


LAYER_CONFIG: dict[str, LayerStyle] = {
    LAYER_FUNDO: LayerStyle(
        name=LAYER_FUNDO,
        description="Base cartográfica de solo/fundo do recorte (estilo mapa)",
        aci_color=254,
        linetype="CONTINUOUS",
        preview_edge=COLOR_LAND_HEX,
        preview_fill=COLOR_LAND_HEX,
        preview_linewidth=0.0,
        preview_alpha=1.0,
        zorder=0,
        rgb_edge=COLOR_LAND_RGB,
        rgb_fill=COLOR_LAND_RGB,
    ),
    LAYER_QUADRAS_APROX: LayerStyle(
        name=LAYER_QUADRAS_APROX,
        description="Quadras aproximadas derivadas da malha viária (não é cadastro oficial)",
        aci_color=254,
        linetype="CONTINUOUS",
        preview_edge=COLOR_BLOCK_EDGE_HEX,
        preview_fill=COLOR_BLOCK_FILL_HEX,
        preview_linewidth=0.35,
        preview_alpha=0.85,
        zorder=1,
        rgb_edge=COLOR_BLOCK_EDGE_RGB,
        rgb_fill=COLOR_BLOCK_FILL_RGB,
    ),
    LAYER_AREA_VERDE: LayerStyle(
        name=LAYER_AREA_VERDE,
        description="Áreas verdes, parques, florestas, campos e vegetação pública",
        aci_color=83,
        linetype="CONTINUOUS",
        preview_edge=COLOR_GREEN_EDGE_HEX,
        preview_fill=COLOR_GREEN_FILL_HEX,
        preview_linewidth=0.35,
        preview_alpha=0.95,
        zorder=2,
        rgb_edge=COLOR_GREEN_EDGE_RGB,
        rgb_fill=COLOR_GREEN_FILL_RGB,
    ),
    LAYER_HIDRO_AREA: LayerStyle(
        name=LAYER_HIDRO_AREA,
        description="Espelhos d'água, lagos, reservatórios e leitos de rio",
        aci_color=141,
        linetype="CONTINUOUS",
        preview_edge=COLOR_WATER_EDGE_HEX,
        preview_fill=COLOR_WATER_FILL_HEX,
        preview_linewidth=0.55,
        preview_alpha=1.0,
        zorder=3,
        rgb_edge=COLOR_WATER_EDGE_RGB,
        rgb_fill=COLOR_WATER_FILL_RGB,
    ),
    LAYER_HIDRO_LINHA: LayerStyle(
        name=LAYER_HIDRO_LINHA,
        description="Cursos d'água lineares (rios, córregos, canais, drenagens)",
        aci_color=151,
        linetype="CONTINUOUS",
        preview_edge=COLOR_WATER_LINE_HEX,
        preview_fill=None,
        preview_linewidth=1.15,
        preview_alpha=0.95,
        zorder=4,
        rgb_edge=COLOR_WATER_LINE_RGB,
    ),
    LAYER_VIAS_FAIXA: LayerStyle(
        name=LAYER_VIAS_FAIXA,
        description="Faixas viárias preenchidas com borda de meio-fio (estilo mapa)",
        aci_color=7,
        linetype="CONTINUOUS",
        preview_edge=COLOR_ROAD_CASING_HEX,
        preview_fill=COLOR_ROAD_FILL_HEX,
        preview_linewidth=0.55,
        preview_alpha=1.0,
        zorder=5,
        rgb_edge=COLOR_ROAD_CASING_RGB,
        rgb_fill=COLOR_ROAD_FILL_RGB,
    ),
    LAYER_VIAS_EIXO: LayerStyle(
        name=LAYER_VIAS_EIXO,
        description="Eixos viários (highway=*)",
        aci_color=253,
        linetype="CONTINUOUS",
        preview_edge=COLOR_PATH_HEX,
        preview_fill=None,
        preview_linewidth=0.55,
        preview_alpha=0.75,
        zorder=6,
        rgb_edge=COLOR_ROAD_CASING_RGB,
    ),
    LAYER_EDIFICACOES: LayerStyle(
        name=LAYER_EDIFICACOES,
        description="Edificações mapeadas no OpenStreetMap",
        aci_color=253,
        linetype="CONTINUOUS",
        preview_edge=COLOR_BUILDING_EDGE_HEX,
        preview_fill=COLOR_BUILDING_FILL_HEX,
        preview_linewidth=0.35,
        preview_alpha=1.0,
        zorder=7,
        rgb_edge=COLOR_BUILDING_EDGE_RGB,
        rgb_fill=COLOR_BUILDING_FILL_RGB,
    ),
    LAYER_LIMITES: LayerStyle(
        name=LAYER_LIMITES,
        description="Limites administrativos (boundary=administrative)",
        aci_color=252,
        linetype="DASHED",
        preview_edge=COLOR_BOUNDARY_HEX,
        preview_fill=None,
        preview_linewidth=0.7,
        preview_alpha=0.55,
        zorder=8,
        rgb_edge=COLOR_BOUNDARY_RGB,
    ),
    LAYER_VIAS_NOME: LayerStyle(
        name=LAYER_VIAS_NOME,
        description="Nomes de vias (somente quando existentes na fonte OSM)",
        aci_color=250,
        linetype="CONTINUOUS",
        preview_edge=COLOR_STREET_TEXT_HEX,
        preview_fill=None,
        preview_linewidth=0.0,
        preview_alpha=1.0,
        zorder=9,
        text_height=4.5,
        rgb_edge=COLOR_STREET_TEXT_RGB,
    ),
    LAYER_TEXTOS: LayerStyle(
        name=LAYER_TEXTOS,
        description="Nomes de hidrografia e áreas verdes (somente quando existentes no OSM)",
        aci_color=142,
        linetype="CONTINUOUS",
        preview_edge=COLOR_WATER_TEXT_HEX,
        preview_fill=None,
        preview_linewidth=0.0,
        preview_alpha=1.0,
        zorder=10,
        text_height=5.5,
        rgb_edge=COLOR_WATER_TEXT_RGB,
    ),
}

# Larguras aproximadas das faixas viárias em metros para gerar corredores visuais
ROAD_CORRIDOR_WIDTHS_M: dict[str, float] = {
    "motorway": 16.0,
    "trunk": 15.0,
    "primary": 13.0,
    "secondary": 11.5,
    "tertiary": 10.0,
    "unclassified": 8.0,
    "residential": 8.0,
    "living_street": 7.0,
    "road": 8.0,
    "motorway_link": 8.0,
    "trunk_link": 8.0,
    "primary_link": 7.5,
    "secondary_link": 7.0,
    "tertiary_link": 6.5,
    "service": 4.8,
}

# Caminhos de pedestres/ciclovias desenhados como linhas tracejadas finas
PATH_HIGHWAY_VALUES = frozenset(
    {"footway", "path", "steps", "cycleway", "bridleway", "pedestrian", "track"}
)

# Tags de água em área (polígonos fechados)
WATER_AREA_LANDUSE = frozenset({"reservoir", "basin"})
WATER_AREA_WATERWAY = frozenset({"riverbank", "dock"})

# Tags de área verde / uso do solo vegetado
GREEN_LEISURE = frozenset({"park", "garden", "nature_reserve", "recreation_ground", "common"})
GREEN_LANDUSE = frozenset(
    {"forest", "grass", "meadow", "orchard", "village_green", "recreation_ground", "greenfield"}
)
GREEN_NATURAL = frozenset({"wood", "grassland", "scrub", "heath", "wetland"})

# Valores de highway ignorados por não representarem vias lineares existentes
EXCLUDED_HIGHWAY_VALUES = frozenset(
    {
        "proposed",
        "bus_stop",
        "crossing",
        "elevator",
        "platform",
        "traffic_signals",
        "street_lamp",
        "turning_circle",
        "give_way",
        "stop",
        "speed_camera",
        "mini_roundabout",
    }
)

# Subconjunto da malha viária usado para derivar quadras aproximadas
BLOCK_DERIVATION_HIGHWAYS = frozenset(
    {
        "motorway",
        "trunk",
        "primary",
        "secondary",
        "tertiary",
        "unclassified",
        "residential",
        "living_street",
        "road",
        "pedestrian",
        "motorway_link",
        "trunk_link",
        "primary_link",
        "secondary_link",
        "tertiary_link",
    }
)
