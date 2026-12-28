# Relatório de Extração de Contexto OSM para DXF

## 1. Metadados da Consulta

- **Fonte:** OpenStreetMap (Fixture offline)
- **Endpoint / origem:** `offline:exemplos\toledo_urbana\osm_raw.json`
- **Data/hora da consulta:** `2026-12-27T19:34:36Z`
- **Elementos brutos retornados:** 16115
- **Arquivo DXF:** `contexto.dxf` (versão `AC1024`)
- **Prévia visual:** `previa.png`
- **Status de validação no ZWCAD:** DXF validado apenas por leitura programática (`ezdxf`). **Aguarda teste manual de abertura no ZWCAD.**

## 2. Área e Sistema de Coordenadas (CRS)

- **BBox (WGS84 / EPSG:4326):** `-53.7515,-24.7258,-53.7375,-24.7204` (`min_lon,min_lat,max_lon,max_lat`)
- **Dimensões aproximadas:** 1,428.9 m × 626.8 m (0.848 km² / 84.8 ha)
- **CRS de saída:** `EPSG:31982` — SIRGAS 2000 / UTM zone 22S
- **Datum:** Sistema de Referencia Geocentrico para las AmericaS 2000
- **Zona UTM / Hemisfério:** 22S
- **Modo de seleção:** Automático
- **Justificativa:** Centro do bbox (-53.7445, -24.7231) na região da América do Sul/Brasil; selecionado automaticamente SIRGAS 2000 / UTM zona 22S.

## 3. Parâmetros de Processamento

- **Tolerância de simplificação:** `0.5` m (`preserve_topology=True`)
- **Área mínima de polígonos:** `4.0` m²
- **Comprimento mínimo de linhas:** `1.0` m
- **Derivação de quadras aproximadas:** `Ativada`

## 4. Validação e Contagem de Entidades no DXF

- **Unidade do cabeçalho DXF:** `$INSUNITS=6` (6 = metros), `$MEASUREMENT=1` (1 = métrico)
- **Auditoria `ezdxf`:** OK (0 erros) (correções automáticas: 0)
- **Extensão geométrica:** E: `221,651.85` a `223,080.79` m (Δ 1,428.9 m) | N: `7,262,616.92` a `7,263,243.33` m (Δ 626.4 m)
- **Total de entidades no Model Space:** **1756**

| Layer | Polilinhas fechadas | Polilinhas abertas | Textos | Total | Descrição |
| --- | ---: | ---: | ---: | ---: | --- |
| `CTX_VIAS_EIXO` | 0 | 183 | 0 | **183** | Eixos viários (highway=*) |
| `CTX_VIAS_NOME` | 0 | 0 | 47 | **47** | Nomes de vias (somente quando existentes na fonte OSM) |
| `CTX_QUADRAS_APROX` | 47 | 0 | 0 | **91** | Quadras aproximadas derivadas da malha viária (não é cadastro oficial) |
| `CTX_EDIFICACOES` | 578 | 0 | 0 | **1156** | Edificações mapeadas no OpenStreetMap |
| `CTX_HIDRO_LINHA` | 0 | 4 | 0 | **4** | Cursos d'água lineares (rios, córregos, canais, drenagens) |
| `CTX_HIDRO_AREA` | 5 | 0 | 0 | **10** | Espelhos d'água, lagos, reservatórios e leitos de rio |
| `CTX_AREA_VERDE` | 61 | 0 | 0 | **121** | Áreas verdes, parques, florestas, campos e vegetação pública |
| `CTX_LIMITES` | 0 | 1 | 0 | **1** | Limites administrativos (boundary=administrative) |
| `CTX_TEXTOS` | 0 | 0 | 6 | **6** | Nomes de hidrografia e áreas verdes (somente quando existentes no OSM) |

### Estatísticas de Limpeza

- Elementos ignorados por tag/geometria não aplicável: 5
- Polígonos minúsculos removidos (`< 4.0` m²): 5
- Linhas minúsculas removidas (`< 1.0` m): 0
- Geometrias duplicadas removidas: 0
- Rótulos gerados em `CTX_VIAS_NOME` / `CTX_TEXTOS`: 53
- Rótulos duplicados suprimidos por proximidade: 11

## 5. Lacunas e Observações na Área

- **Vias sem nome:** 104 de 183 segmentos viários (56.8%) vieram sem tag `name` no OSM.
- **Quadras aproximadas:** 91 polígono(s) derivado(s) da malha viária (60 face(s) analisada(s), 44 mantida(s) (rejeitadas — área: 16, forma: 0, água: 0).). Podem englobar praças, áreas abertas ou fundir quadras com vias interrompidas.
- **Deduplicação de rótulos:** 11 texto(s) repetido(s) foram suprimidos por proximidade.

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
