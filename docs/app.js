// zwmap Landing Page — Interatividade real (layers DXF, coordenadas WGS84/UTM, tabs e CLI)

const LAYERS = [
  { id: "CTX_EDIFICACOES", label: "CTX_EDIFICACOES", count: 1156, color: "#e11d48", desc: "Edificações mapeadas" },
  { id: "CTX_VIAS_EIXO", label: "CTX_VIAS_EIXO", count: 183, color: "#f59e0b", desc: "Eixos viários" },
  { id: "CTX_AREA_VERDE", label: "CTX_AREA_VERDE", count: 121, color: "#16a34a", desc: "Parques e vegetação" },
  { id: "CTX_QUADRAS_APROX", label: "CTX_QUADRAS_APROX", count: 91, color: "#b45309", desc: "Quadras aproximadas" },
  { id: "CTX_VIAS_NOME", label: "CTX_VIAS_NOME", count: 47, color: "#e2e8f0", desc: "Nomes de vias" },
  { id: "CTX_HIDRO_AREA", label: "CTX_HIDRO_AREA", count: 10, color: "#2563eb", desc: "Lagos e reservatórios" },
  { id: "CTX_TEXTOS", label: "CTX_TEXTOS", count: 6, color: "#93c5fd", desc: "Rótulos hidro/verde" },
  { id: "CTX_HIDRO_LINHA", label: "CTX_HIDRO_LINHA", count: 4, color: "#38bdf8", desc: "Cursos d'água" },
  { id: "CTX_LIMITES", label: "CTX_LIMITES", count: 1, color: "#a855f7", desc: "Limites administrativos" },
];

// BBox real do exemplo toledo_pr (relatorio.md)
const TOLEDO_BBOX = {
  minLon: -53.7515,
  maxLon: -53.7375,
  minLat: -24.7258,
  maxLat: -24.7204,
  minE: 221651.85,
  maxE: 223080.79,
  minN: 7262616.92,
  maxN: 7263243.33,
};

const WORKFLOW_STEPS = [
  {
    title: "Localize qualquer área e confira coordenadas em tempo real",
    description:
      "Busque endereços e cidades via Nominatim ou cole coordenadas decimais, DMS ou UTM. O cursor mostra WGS84 e SIRGAS 2000 / UTM simultaneamente.",
    bullets: [
      "4 mapas-base integrados: Ruas (OSM), Satélite (ESRI), Claro Técnico e Topográfico.",
      "Modo de inspeção por clique com cópia rápida das coordenadas.",
      "Zero configuração de fuso: zona UTM calculada automaticamente.",
    ],
    codeLabel: "Entradas aceitas na barra de busca",
    code: `-24.72310, -53.74450\n24°43'23"S 53°44'40"W\nUTM 22S 222366 7262930\nLago Municipal de Toledo, PR`,
  },
  {
    title: "Traga seus arquivos do QGIS, Google Earth ou CAD",
    description:
      "Importe camadas de referência para sobrepor no mapa e usar a própria extensão do arquivo como recorte de exportação.",
    bullets: [
      "Suporta .kml, .kmz, .geojson, .json, .shp, .zip (shapefile), .gpx, .csv e .dxf.",
      "Conferência visual antes de gerar o contexto ao redor da área de interesse.",
      "Ideal para projetos de telecom, urbanismo e infraestrutura.",
    ],
    codeLabel: "Fluxo típico com GIS / CAD",
    code: `1. Arraste ou selecione projeto_rede.kml\n2. Confira o alinhamento sobre o satélite\n3. Clique em "Usar extensão da camada"\n4. Exporte o contexto ao redor no mesmo CRS`,
  },
  {
    title: "Recorte com precisão usando retângulo ou polígono livre",
    description:
      "Escolha exatamente o perímetro desejado para manter o DXF leve, rápido de abrir no ZWCAD e focado na região do projeto.",
    bullets: [
      "Seleção por retângulo, polígono livre, tela atual ou camada importada.",
      "Filtro de layers antes da exportação para omitir o que não precisar.",
      "Opções de simplificação geométrica e derivação de quadras aproximadas.",
    ],
    codeLabel: "Parâmetros aplicados no exemplo Toledo",
    code: `Tolerância de simplificação : 0.5 m\nÁrea mínima de polígonos    : 4.0 m²\nComprimento mínimo de linha : 1.0 m\nDerivação de quadras        : Ativada`,
  },
  {
    title: "Receba DXF métrico, prévia visual e relatório auditado",
    description:
      "Cada exportação gera um pacote completo e validado automaticamente pelo ezdxf, pronto para inserção como XREF no ZWCAD ou AutoCAD.",
    bullets: [
      "contexto.dxf em R2010 (AC1024), metros ($INSUNITS=6), 0 erros de auditoria.",
      "previa.png renderizada diretamente a partir do DXF real.",
      "relatorio.md com metadados, CRS, contagem por layer e licença ODbL 1.0.",
    ],
    codeLabel: "Saída gerada em ./toledo_pr/",
    code: `contexto.dxf   # 1.756 entidades · 9 layers\nprevia.png     # conferência visual imediata\nrelatorio.md   # BBox, CRS EPSG:31982, auditoria`,
  },
];

// ===== Inicializar Lista de Layers Interativos =====
const layerListEl = document.getElementById("layerList");
const activeCountEl = document.getElementById("activeEntitiesCount");
const toggleAllBtn = document.getElementById("toggleAllLayers");
const svgOverlay = document.getElementById("cadSvgOverlay");

const layerState = new Map(LAYERS.map((l) => [l.id, true]));

function formatInt(n) {
  return n.toLocaleString("pt-BR");
}

function updateLayerTotals() {
  let total = 0;
  let allOn = true;
  for (const layer of LAYERS) {
    const on = layerState.get(layer.id);
    if (on) {
      total += layer.count;
    } else {
      allOn = false;
    }
    const group = svgOverlay.querySelector(`[data-layer-group="${layer.id}"]`);
    if (group) {
      group.classList.toggle("layer-off", !on);
    }
  }
  activeCountEl.textContent = `${formatInt(total)} entidades visíveis`;
  toggleAllBtn.textContent = allOn ? "Ocultar todos" : "Mostrar todos";
}

function renderLayers() {
  layerListEl.innerHTML = "";
  for (const layer of LAYERS) {
    const li = document.createElement("li");
    const label = document.createElement("label");
    label.className = "layer-row";
    label.title = layer.desc;

    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = layerState.get(layer.id);
    cb.addEventListener("change", () => {
      layerState.set(layer.id, cb.checked);
      updateLayerTotals();
    });

    const swatch = document.createElement("span");
    swatch.className = "layer-swatch";
    swatch.style.background = layer.color;

    const name = document.createElement("span");
    name.className = "layer-name mono";
    name.textContent = layer.label;

    const count = document.createElement("span");
    count.className = "layer-count mono";
    count.textContent = formatInt(layer.count);

    label.append(cb, swatch, name, count);
    li.appendChild(label);
    layerListEl.appendChild(li);
  }
  updateLayerTotals();
}

toggleAllBtn.addEventListener("click", () => {
  const someOff = LAYERS.some((l) => !layerState.get(l.id));
  for (const layer of LAYERS) {
    layerState.set(layer.id, someOff);
  }
  renderLayers();
});

renderLayers();

// ===== Modos de Mapa Base =====
const viewport = document.getElementById("cadViewport");
document.querySelectorAll(".mode-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".mode-btn").forEach((b) => b.classList.remove("is-active"));
    btn.classList.add("is-active");
    const mode = btn.dataset.mode;
    viewport.classList.remove("mode-tecnico", "mode-blueprint", "mode-zwcad", "mode-topo");
    viewport.classList.add(`mode-${mode}`);
  });
});

// ===== Slider Comparação Base <-> DXF =====
const compareRange = document.getElementById("compareRange");
const overlayClip = document.getElementById("mapOverlayClip");
const compareDivider = document.getElementById("compareDivider");

function updateCompare(val) {
  const pct = Number(val);
  const clipRight = 100 - pct;
  overlayClip.style.clipPath = `inset(0 ${clipRight}% 0 0)`;
  compareDivider.style.left = `${pct}%`;
  compareDivider.classList.toggle("is-visible", pct > 0 && pct < 100);
}

compareRange.addEventListener("input", (e) => updateCompare(e.target.value));
updateCompare(compareRange.value);

// ===== Realce vetorial toggle =====
const highlightBtn = document.getElementById("toggleHighlight");
let highlightOn = true;
highlightBtn.addEventListener("click", () => {
  highlightOn = !highlightOn;
  svgOverlay.classList.toggle("is-hidden", !highlightOn);
  highlightBtn.textContent = `Realce vetorial: ${highlightOn ? "ON" : "OFF"}`;
});

// ===== Crosshair & Coordenadas em tempo real =====
const crossX = document.getElementById("crosshairX");
const crossY = document.getElementById("crosshairY");
const hudWgs = document.getElementById("hudWgs");
const hudUtm = document.getElementById("hudUtm");

viewport.addEventListener("mousemove", (e) => {
  const rect = viewport.getBoundingClientRect();
  const x = Math.max(0, Math.min(rect.width, e.clientX - rect.left));
  const y = Math.max(0, Math.min(rect.height, e.clientY - rect.top));
  crossX.style.top = `${y}px`;
  crossY.style.left = `${x}px`;

  const rx = x / rect.width;
  const ry = 1 - y / rect.height;

  const lat = TOLEDO_BBOX.minLat + (TOLEDO_BBOX.maxLat - TOLEDO_BBOX.minLat) * ry;
  const lon = TOLEDO_BBOX.minLon + (TOLEDO_BBOX.maxLon - TOLEDO_BBOX.minLon) * rx;
  const east = TOLEDO_BBOX.minE + (TOLEDO_BBOX.maxE - TOLEDO_BBOX.minE) * rx;
  const north = TOLEDO_BBOX.minN + (TOLEDO_BBOX.maxN - TOLEDO_BBOX.minN) * ry;

  hudWgs.textContent = `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
  hudUtm.textContent = `E ${Math.round(east).toLocaleString("pt-BR")} · N ${Math.round(north).toLocaleString("pt-BR")} m`;
});

// ===== Workflow Tabs =====
const tabBtns = document.querySelectorAll(".tab-btn");
const workflowPanel = document.getElementById("workflowPanel");

function renderStep(index) {
  const step = WORKFLOW_STEPS[index];
  workflowPanel.innerHTML = `
    <div>
      <h3>${step.title}</h3>
      <p>${step.description}</p>
      <ul class="workflow-bullets">
        ${step.bullets.map((b) => `<li>${b}</li>`).join("")}
      </ul>
    </div>
    <div class="workflow-code mono">
      <span class="workflow-code-label">${step.codeLabel}</span>
      <pre style="margin:0;white-space:pre-wrap;">${step.code}</pre>
    </div>
  `;
}

tabBtns.forEach((btn) => {
  btn.addEventListener("click", () => {
    tabBtns.forEach((b) => {
      b.classList.remove("is-active");
      b.setAttribute("aria-selected", "false");
    });
    btn.classList.add("is-active");
    btn.setAttribute("aria-selected", "true");
    renderStep(Number(btn.dataset.step));
  });
});

renderStep(0);

// ===== Conversor Interativo WGS84 -> DMS & UTM (GRS80 / SIRGAS 2000) =====
const convLat = document.getElementById("convLat");
const convLon = document.getElementById("convLon");
const outDms = document.getElementById("outDms");
const outUtm = document.getElementById("outUtm");

function toDms(deg, isLat) {
  const dir = isLat ? (deg >= 0 ? "N" : "S") : deg >= 0 ? "E" : "W";
  const abs = Math.abs(deg);
  const d = Math.floor(abs);
  const mFull = (abs - d) * 60;
  const m = Math.floor(mFull);
  const s = (mFull - m) * 60;
  return `${d}°${String(m).padStart(2, "0")}'${s.toFixed(1).padStart(4, "0")}"${dir}`;
}

function wgs84ToUtm(latDeg, lonDeg) {
  const a = 6378137.0; // GRS80 (SIRGAS 2000)
  const f = 1 / 298.257222101;
  const k0 = 0.9996;
  const e2 = 2 * f - f * f;
  const ep2 = e2 / (1 - e2);

  const zone = Math.floor((lonDeg + 180) / 6) + 1;
  const lon0 = ((zone - 1) * 6 - 180 + 3) * (Math.PI / 180);
  const lat = latDeg * (Math.PI / 180);
  const lon = lonDeg * (Math.PI / 180);

  const sinLat = Math.sin(lat);
  const cosLat = Math.cos(lat);
  const tanLat = Math.tan(lat);

  const N = a / Math.sqrt(1 - e2 * sinLat * sinLat);
  const T = tanLat * tanLat;
  const C = ep2 * cosLat * cosLat;
  const A = cosLat * (lon - lon0);

  const M =
    a *
    ((1 - e2 / 4 - (3 * e2 * e2) / 64 - (5 * e2 * e2 * e2) / 256) * lat -
      ((3 * e2) / 8 + (3 * e2 * e2) / 32 + (45 * e2 * e2 * e2) / 1024) * Math.sin(2 * lat) +
      ((15 * e2 * e2) / 256 + (45 * e2 * e2 * e2) / 1024) * Math.sin(4 * lat) -
      ((35 * e2 * e2 * e2) / 3072) * Math.sin(6 * lat));

  const easting =
    k0 *
      N *
      (A +
        ((1 - T + C) * Math.pow(A, 3)) / 6 +
        ((5 - 18 * T + T * T + 72 * C - 58 * ep2) * Math.pow(A, 5)) / 120) +
    500000.0;

  let northing =
    k0 *
    (M +
      N *
        tanLat *
        ((A * A) / 2 +
          ((5 - T + 9 * C + 4 * C * C) * Math.pow(A, 4)) / 24 +
          ((61 - 58 * T + T * T + 600 * C - 330 * ep2) * Math.pow(A, 6)) / 720));

  const hemi = latDeg < 0 ? "S" : "N";
  if (latDeg < 0) northing += 10000000.0;

  return { zone, hemi, easting, northing };
}

function updateConverter() {
  const lat = parseFloat(convLat.value);
  const lon = parseFloat(convLon.value);
  if (Number.isNaN(lat) || Number.isNaN(lon) || lat < -80 || lat > 84 || lon < -180 || lon > 180) {
    outDms.textContent = "Coordenada inválida";
    outUtm.textContent = "Informe lat (-80 a 84) e lon (-180 a 180)";
    return;
  }
  outDms.textContent = `${toDms(lat, true)} ${toDms(lon, false)}`;
  const utm = wgs84ToUtm(lat, lon);
  outUtm.textContent = `${utm.zone}${utm.hemi} · E ${utm.easting.toLocaleString("pt-BR", {
    maximumFractionDigits: 1,
  })} m · N ${utm.northing.toLocaleString("pt-BR", { maximumFractionDigits: 1 })} m`;
}

convLat.addEventListener("input", updateConverter);
convLon.addEventListener("input", updateConverter);

document.getElementById("presetToledo").addEventListener("click", () => {
  convLat.value = "-24.72310";
  convLon.value = "-53.74450";
  updateConverter();
});

document.getElementById("presetSp").addEventListener("click", () => {
  convLat.value = "-23.55052";
  convLon.value = "-46.63331";
  updateConverter();
});

updateConverter();

// ===== Copiar snippet CLI =====
const copyCliBtn = document.getElementById("copyCliBtn");
const cliSnippet = document.getElementById("cliSnippet");

copyCliBtn.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(cliSnippet.textContent);
    copyCliBtn.textContent = "Copiado!";
    setTimeout(() => {
      copyCliBtn.textContent = "Copiar comando";
    }, 1800);
  } catch {
    copyCliBtn.textContent = "Erro ao copiar";
  }
});
