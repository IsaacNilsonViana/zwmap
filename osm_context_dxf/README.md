# zwmap-ctx — Protótipo Local de Contexto OSM para ZWCAD

CLI em Python para extrair camadas vetoriais públicas do **OpenStreetMap** (via Overpass API), reprojetar para CRS métrico (SIRGAS 2000 / UTM no Brasil e América do Sul, ou WGS 84 / UTM fora da região), recortar no bounding box e gerar:

- `contexto.dxf` — DXF R2010 em metros, layers separados, pronto para abrir/inserir como referência no ZWCAD;
- `relatorio.md` — fonte, data/hora, bbox, CRS, contagem validada por layer, lacunas detectadas e atribuição ODbL;
- `previa.png` — prévia visual gerada a partir do próprio DXF.

## Instalação (Python 3.12 64-bit)

```powershell
cd osm_context_dxf
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## Uso

```powershell
.venv\Scripts\python.exe -m zwmap_ctx `
  --bbox -53.7510,-24.7285,-53.7380,-24.7180 `
  --out exemplos\toledo_pr
```

Opções úteis:

- `--epsg 31982` — força um EPSG métrico específico (opcional; padrão automático por UTM).
- `--simplify 0.5` — tolerância de simplificação em metros (padrão: `0.5`).
- `--min-area 4.0` — área mínima em m² para manter polígonos.
- `--min-length 1.0` — comprimento mínimo em m para manter linhas.
- `--no-derive-blocks` — desativa a geração de `CTX_QUADRAS_APROX`.
- `--no-preview` — pula a geração de `previa.png`.
- `--input-json caminho.json` — roda offline sobre um JSON no formato Overpass (`out geom`).
- `--save-raw-json` — salva `osm_raw.json` na pasta de saída.

## Layers Gerados

| Layer | Conteúdo | Geometria |
| --- | --- | --- |
| `CTX_VIAS_EIXO` | Eixos viários (`highway=*`) | `LWPOLYLINE` aberta |
| `CTX_VIAS_NOME` | Nomes de vias reais do OSM | `TEXT` |
| `CTX_QUADRAS_APROX` | Quadras aproximadas derivadas da malha viária | `LWPOLYLINE` fechada |
| `CTX_EDIFICACOES` | Edificações (`building=*`) | `LWPOLYLINE` fechada |
| `CTX_HIDRO_LINHA` | Cursos d'água lineares (`waterway=*`) | `LWPOLYLINE` aberta |
| `CTX_HIDRO_AREA` | Lagos, reservatórios e espelhos d'água | `LWPOLYLINE` fechada |
| `CTX_AREA_VERDE` | Parques, florestas, campos e vegetação | `LWPOLYLINE` fechada |
| `CTX_LIMITES` | Limites administrativos (`boundary=administrative`) | `LWPOLYLINE` aberta |
| `CTX_TEXTOS` | Nomes de hidrografia e áreas verdes | `TEXT` |

## Testes Offline

```powershell
.venv\Scripts\python.exe -m pytest -v
```

## Limites e Licença

- Arquivo de **contexto/referência**, não substitui cadastro oficial de lotes, quadras, APP ou concessionárias.
- Curvas de nível/topografia não fazem parte desta primeira entrega.
- Dados públicos: **© OpenStreetMap contributors**, sob licença **ODbL 1.0** (https://www.openstreetmap.org/copyright).
