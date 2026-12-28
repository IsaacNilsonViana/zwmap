# zwmap Desktop

Aplicativo desktop para Windows (Python + `pywebview`/Edge WebView2 + Leaflet) integrado ao motor `zwmap-ctx` para:

- **Navegação de mapa** com 4 mapas-base (OpenStreetMap, Satélite ESRI, Claro Técnico, Topográfico).
- **Verificação de coordenadas** em tempo real sob o cursor (`WGS84` + `SIRGAS 2000 / UTM`) e modo de inspeção por clique com cópia rápida.
- **Pesquisa de localidades e coordenadas** (Nominatim / OpenStreetMap + suporte a decimal, DMS e UTM).
- **Importação de arquivos do QGIS e Google Earth Pro**: `.kml`, `.kmz`, `.geojson`, `.json`, `.shp`, `.zip` (shapefile), `.gpx`, `.csv` e `.dxf`.
- **Seleção de área** desenhando retângulo no mapa, usando a tela atual, ou ajustando à extensão de uma camada importada.
- **Exportação DXF e Preview** integrados diretamente ao `zwmap-ctx` (`contexto.dxf`, `previa.png`, `relatorio.md`), com visualização da prévia, tabela de auditoria por layer e botões para abrir o DXF ou a pasta.

## Como executar

Dê um duplo clique em `run_zwmap_desktop.bat` ou rode:

```powershell
.\osm_context_dxf\.venv\Scripts\python.exe .\zwmap_desktop\app.py
```

## Testes offline

```powershell
.\osm_context_dxf\.venv\Scripts\python.exe -m pytest .\zwmap_desktop\tests -v
```
