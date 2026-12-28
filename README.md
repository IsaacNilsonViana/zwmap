<div align="center">
  <img src="zwmap_desktop/ui/assets/zwmap_logo.png" alt="zwmap logo" width="96" height="96" />
  <h1>zwmap</h1>
  <p><strong>Estúdio Cartográfico Desktop para Windows</strong> — Mapa interativo, coordenadas, importação GIS/CAD e exportação <code>.dxf</code> métrica a partir do OpenStreetMap.</p>
  <p>
    <a href="https://github.com/IsaacNilsonViana/zwmap/releases/download/v0.1.0/zwmap.exe"><strong>⬇ Baixar zwmap.exe (Windows x64 · v0.1.0)</strong></a>
    &nbsp;·&nbsp;
    <a href="https://isaacnilsonviana.github.io/zwmap/"><strong>Página de Apresentação</strong></a>
    &nbsp;·&nbsp;
    <a href="https://github.com/IsaacNilsonViana/zwmap/releases/tag/v0.1.0">Notas da Release</a>
    &nbsp;·&nbsp;
    <a href="#documentação">Documentação</a>
  </p>
  <br />
  <img src="docs/assets/zwmap-demo.gif" alt="Demonstração de uso do zwmap" width="820" />
</div>

---

## Download e Execução Rápida

1. Baixe o executável standalone **[zwmap.exe](https://github.com/IsaacNilsonViana/zwmap/releases/download/v0.1.0/zwmap.exe)** (~52 MB).
   - Na cópia local deste projeto, o arquivo também está disponível diretamente na raiz: `./zwmap.exe`.
2. Dê um duplo clique em `zwmap.exe` para abrir o aplicativo — **não precisa instalar Python nem nenhuma biblioteca**.

> **Requisito do sistema:** Windows 10 ou Windows 11 (64-bit) com **Edge WebView2 Runtime** (já pré-instalado na maioria dos sistemas Windows).
> Como o executável não possui assinatura digital comercial, o Windows SmartScreen pode exibir um aviso na primeira execução: clique em **Mais informações → Executar assim mesmo**.

---

## Documentação

### Visão Geral

O **zwmap** une um aplicativo desktop leve em Windows (`pywebview` + Edge WebView2 + Leaflet) ao motor de extração vetorial **`zwmap-ctx`**, permitindo consultar coordenadas, importar camadas do QGIS / Google Earth Pro / CAD e exportar contexto urbano e ambiental do OpenStreetMap em DXF métrico pronto para o **ZWCAD** (ou AutoCAD, LibreCAD, etc.).

### Recursos do zwmap Desktop

- **Navegação de mapa** com 4 mapas-base:
  - Ruas (OpenStreetMap)
  - Satélite (ESRI)
  - Claro Técnico
  - Topográfico
- **Verificação de coordenadas** em tempo real sob o cursor (`WGS84` + `SIRGAS 2000 / UTM`) e modo de inspeção por clique com cópia rápida.
- **Busca de localidades e coordenadas**:
  - Endereços e cidades via Nominatim (OpenStreetMap)
  - Coordenadas decimais (`-24.7232, -53.7430`), DMS (`24°43'23"S 53°44'34"W`) ou UTM (`UTM 22S 222500 7262500`)
- **Importação de arquivos do QGIS, Google Earth Pro e CAD**:
  - `.kml`, `.kmz`, `.geojson`, `.json`, `.shp`, `.zip` (shapefile), `.gpx`, `.csv` e `.dxf`
- **Seleção de área** por retângulo, polígono livre, tela atual ou extensão de uma camada importada.
- **Exportação DXF e auditoria**:
  - `contexto.dxf` — DXF R2010 em metros, separado por layers
  - `previa.png` — prévia visual renderizada diretamente a partir do DXF
  - `relatorio.md` — fonte, data/hora, bbox, CRS, contagem validada por layer e atribuição ODbL
  - Filtro de camadas antes da exportação, visualização da prévia no próprio app e botões para abrir o DXF ou a pasta de saída.

### Layers Gerados no DXF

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

---

### Estrutura do Projeto

```text
zwmap/
├── zwmap.exe                  # Executável standalone (local, fora do Git; disponível em Releases)
├── osm_context_dxf/           # Motor e CLI zwmap-ctx (OSM -> DXF métrico)
│   ├── src/zwmap_ctx/         # Fetch Overpass, normalização, projeção, DXF, preview e relatório
│   ├── exemplos/              # Saídas de exemplo (toledo_pr, toledo_urbana)
│   └── tests/                 # Testes offline do motor
└── zwmap_desktop/             # Interface desktop (pywebview + Leaflet)
    ├── app.py                 # Ponto de entrada do app
    ├── backend/               # Ponte JS <-> Python, importadores, coordenadas, geocoder e exportador
    ├── ui/                    # HTML, CSS, JS, Leaflet e assets (zwmap_logo.png, zwmap.ico)
    ├── tests/                 # Testes offline do backend desktop
    ├── zwmap.spec             # Spec PyInstaller para gerar o zwmap.exe
    └── run_zwmap_desktop.bat  # Atalho para rodar via ambiente virtual local
```

---

### Executar pelo Código-Fonte (Desenvolvimento)

Pré-requisito: **Python 3.12 (64-bit)**.

```powershell
# 1. Crie o ambiente virtual e instale o motor zwmap-ctx + dependências
cd osm_context_dxf
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\python.exe -m pip install pywebview pyshp pyinstaller

# 2. Volte à raiz e execute o aplicativo desktop
cd ..
.\osm_context_dxf\.venv\Scripts\python.exe .\zwmap_desktop\app.py
```

Você também pode iniciar dando duplo clique em `zwmap_desktop\run_zwmap_desktop.bat`.

### Executar os Testes Offline

```powershell
.\osm_context_dxf\.venv\Scripts\python.exe -m pytest .\zwmap_desktop\tests .\osm_context_dxf\tests -v
```

### Gerar o Executável (`zwmap.exe`)

```powershell
.\osm_context_dxf\.venv\Scripts\pyinstaller.exe --clean --noconfirm --distpath ".\dist" --workpath ".\build" ".\zwmap_desktop\zwmap.spec"
Copy-Item ".\dist\zwmap.exe" ".\zwmap.exe" -Force
```

O binário final é gerado em `dist\zwmap.exe` e copiado para a raiz (`zwmap.exe`).

### Uso da CLI (`zwmap-ctx`)

Também é possível usar o motor diretamente pelo terminal sem abrir a interface gráfica:

```powershell
.\osm_context_dxf\.venv\Scripts\python.exe -m zwmap_ctx `
  --bbox -53.7510,-24.7285,-53.7380,-24.7180 `
  --out .\osm_context_dxf\exemplos\toledo_pr
```

Principais opções: `--epsg`, `--simplify`, `--min-area`, `--min-length`, `--no-derive-blocks`, `--no-preview`, `--input-json` e `--save-raw-json`. Mais detalhes em [`osm_context_dxf/README.md`](osm_context_dxf/README.md).

---

### Limites e Licença dos Dados

- O DXF exportado é um arquivo de **contexto/referência** — não substitui cadastro oficial de lotes, quadras, APP ou concessionárias.
- Curvas de nível e topografia ainda não fazem parte desta versão.
- Dados geográficos públicos: **© OpenStreetMap contributors**, sob licença **ODbL 1.0** (https://www.openstreetmap.org/copyright).
