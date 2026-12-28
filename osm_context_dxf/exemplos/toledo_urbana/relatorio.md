# Relatório de Extração de Contexto OSM para DXF

## 1. Metadados da Consulta

- **Fonte:** OpenStreetMap (Consulta online Overpass API)
- **Endpoint / origem:** `https://overpass-api.de/api/interpreter`
- **Data/hora da consulta:** `2026-12-27T16:36:29-03:00`
- **Elementos brutos retornados:** 16115
- **Arquivo DXF:** `contexto.dxf` (versão `AC1024`)
- **Prévia visual:** Não gerada (`--no-preview`)
- **Status de validação no ZWCAD:** DXF validado apenas por leitura programática (`ezdxf`). **Aguarda teste manual de abertura no ZWCAD.**

## 2. Área e Sistema de Coordenadas (CRS)

- **BBox (WGS84 / EPSG:4326):** `-53.7900,-24.7600,-53.6900,-24.6800` (`min_lon,min_lat,max_lon,max_lat`)
- **Dimensões aproximadas:** 10,298.7 m × 9,067.2 m (89.757 km² / 8975.7 ha)
- **CRS de saída:** `EPSG:31982` — SIRGAS 2000 / UTM zone 22S
- **Datum:** Sistema de Referencia Geocentrico para las AmericaS 2000
- **Zona UTM / Hemisfério:** N/A (EPSG explícito)
- **Modo de seleção:** Explícito (--epsg)
- **Justificativa:** CRS informado manualmente via linha de comando e validado como projetado em metros.

## 3. Parâmetros de Processamento

- **Tolerância de simplificação:** `1.0` m (`preserve_topology=True`)
- **Área mínima de polígonos:** `10.0` m²
- **Comprimento mínimo de linhas:** `5.0` m
- **Derivação de quadras aproximadas:** `Desativada`

## 4. Validação e Contagem de Entidades no DXF

- **Unidade do cabeçalho DXF:** `$INSUNITS=6` (6 = metros), `$MEASUREMENT=1` (1 = métrico)
- **Auditoria `ezdxf`:** OK (0 erros) (correções automáticas: 0)
- **Extensão geométrica:** E: `217,664.98` a `227,960.93` m (Δ 10,296.0 m) | N: `7,258,747.99` a `7,267,804.99` m (Δ 9,057.0 m)
- **Total de entidades no Model Space:** **18368**

| Layer | Polilinhas fechadas | Polilinhas abertas | Textos | Total | Descrição |
| --- | ---: | ---: | ---: | ---: | --- |
| `CTX_VIAS_EIXO` | 0 | 4510 | 0 | **4510** | Eixos viários (highway=*) |
| `CTX_VIAS_NOME` | 0 | 0 | 2230 | **2230** | Nomes de vias (somente quando existentes na fonte OSM) |
| `CTX_QUADRAS_APROX` | 0 | 0 | 0 | **0** | Quadras aproximadas derivadas da malha viária (não é cadastro oficial) |
| `CTX_EDIFICACOES` | 10554 | 0 | 0 | **10554** | Edificações mapeadas no OpenStreetMap |
| `CTX_HIDRO_LINHA` | 0 | 50 | 0 | **50** | Cursos d'água lineares (rios, córregos, canais, drenagens) |
| `CTX_HIDRO_AREA` | 260 | 0 | 0 | **260** | Espelhos d'água, lagos, reservatórios e leitos de rio |
| `CTX_AREA_VERDE` | 651 | 0 | 0 | **651** | Áreas verdes, parques, florestas, campos e vegetação pública |
| `CTX_LIMITES` | 0 | 71 | 0 | **71** | Limites administrativos (boundary=administrative) |
| `CTX_TEXTOS` | 0 | 0 | 42 | **42** | Nomes de hidrografia e áreas verdes (somente quando existentes no OSM) |

### Estatísticas de Limpeza

- Elementos ignorados por tag/geometria não aplicável: 5
- Polígonos minúsculos removidos (`< 10.0` m²): 1
- Linhas minúsculas removidas (`< 5.0` m): 35
- Geometrias duplicadas removidas: 1
- Rótulos gerados em `CTX_VIAS_NOME` / `CTX_TEXTOS`: 2272
- Rótulos duplicados suprimidos por proximidade: 312

## 5. Lacunas e Observações na Área

- **Vias sem nome:** 2308 de 4510 segmentos viários (51.2%) vieram sem tag `name` no OSM.
- **Quadras aproximadas:** Desativada pelo usuário (`--no-derive-blocks`).
- **Deduplicação de rótulos:** 312 texto(s) repetido(s) foram suprimidos por proximidade.

## 6. Limites Honestos e Uso Recomendado

- Este arquivo DXF é uma **referência de contexto separada**, para inserção/xref no ZWCAD — não substitui o desenho final de projeto nem bases oficiais de concessionárias.
- A cobertura do OpenStreetMap varia fortemente por cidade/bairro: edificações, nomes de rua, áreas verdes e pequenos cursos d'água podem estar ausentes ou desatualizados.
- `CTX_QUADRAS_APROX` é uma aproximação geométrica derivada da malha viária (`polygonize`). **Não é quadra nem lote cadastral oficial.**
- `CTX_AREA_VERDE` representa mapeamento colaborativo de parques/vegetação e **não comprova limite legal ambiental ou APP.**
- `CTX_HIDRO_LINHA` e `CTX_HIDRO_AREA` podem omitir córregos estreitos, nascentes ou drenagens pluviais.
- **Curvas de nível / topografia** não fazem parte desta primeira entrega.

## 7. Atribuição e Licença

- Os dados vetoriais utilizados provêm do **OpenStreetMap**:
  **© OpenStreetMap contributors**, licenciados sob **Open Database License (ODbL 1.0)**.
- Referência oficial: https://www.openstreetmap.org/copyright
