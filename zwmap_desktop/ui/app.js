/* zwmap Desktop — Controlador de Mapa, Coordenadas, QGIS/GE Import e Exportação DXF */

(() => {
  const BASEMAPS = {
    osm: {
      url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
      attribution: "Tiles &copy; Esri &mdash; Source: Esri, DeLorme, NAVTEQ, USGS, Intermap, iPC, NRCAN, Esri Japan, METI, Esri China (Hong Kong), TomTom",
      maxZoom: 19,
    },
    satellite: {
      url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      attribution: "Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics, USDA, USGS, AeroGRID, IGN",
      maxZoom: 19,
    },
    light: {
      url: "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
      attribution: "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ",
      maxZoom: 16,
    },
    topo: {
      url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
      attribution: "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ, TomTom, Intermap, iPC, USGS, FAO, NPS, NRCAN, GeoBase, Kadaster NL",
      maxZoom: 19,
    },
  };

  const state = {
    map: null,
    basemapLayer: null,
    currentBasemap: "osm",
    mode: "pan", // pan | rect | poly | inspect
    bbox: null, // [minLon, minLat, maxLon, maxLat]
    bboxRect: null,
    drawStart: null,
    polyDraftPts: [], // [[lat, lon], ...] enquanto desenha
    polyDraftLine: null,
    polyDraftMarkers: [],
    polyCoords: null, // [[lon, lat], ...] quando concluído
    polyLayer: null,
    inspectMarker: null,
    layers: new Map(), // id -> { meta, leafletLayer, visible }
    lastExport: null,
    initialCenter: [-24.7232, -53.7430],
    initialZoom: 14,
    searchDebounce: null,
    searchResults: [],
  };

  const $ = (id) => document.getElementById(id);

  function api() {
    return window.pywebview && window.pywebview.api ? window.pywebview.api : null;
  }

  function toast(msg, kind = "info") {
    const el = document.createElement("div");
    el.className = `toast ${kind}`;
    el.textContent = msg;
    $("toast-container").appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 200ms";
      setTimeout(() => el.remove(), 220);
    }, 3400);
  }

  // ===== Conversão UTM rápida local (60fps para o HUD sob o cursor) =====
  function quickLatLonToUtm(lat, lon) {
    const a = 6378137.0;
    const f = 1 / 298.257222101; // GRS80 (SIRGAS 2000)
    const e2 = 2 * f - f * f;
    const ePrime2 = e2 / (1 - e2);
    const k0 = 0.9996;
    const zone = Math.max(1, Math.min(60, Math.floor((lon + 180) / 6) + 1));
    const hemi = lat < 0 ? "S" : "N";
    const lonOrigin = (zone - 1) * 6 - 180 + 3;
    const phi = (lat * Math.PI) / 180;
    const lam = (lon * Math.PI) / 180;
    const lam0 = (lonOrigin * Math.PI) / 180;

    const sinP = Math.sin(phi);
    const cosP = Math.cos(phi);
    const tanP = Math.tan(phi);
    const N = a / Math.sqrt(1 - e2 * sinP * sinP);
    const T = tanP * tanP;
    const C = ePrime2 * cosP * cosP;
    const A = cosP * (lam - lam0);
    const M =
      a *
      ((1 - e2 / 4 - (3 * e2 * e2) / 64 - (5 * e2 * e2 * e2) / 256) * phi -
        ((3 * e2) / 8 + (3 * e2 * e2) / 32 + (45 * e2 * e2 * e2) / 1024) * Math.sin(2 * phi) +
        ((15 * e2 * e2) / 256 + (45 * e2 * e2 * e2) / 1024) * Math.sin(4 * phi) -
        ((35 * e2 * e2 * e2) / 3072) * Math.sin(6 * phi));

    let easting =
      k0 * N * (A + ((1 - T + C) * Math.pow(A, 3)) / 6 + ((5 - 18 * T + T * T + 72 * C - 58 * ePrime2) * Math.pow(A, 5)) / 120) +
      500000.0;
    let northing =
      k0 *
      (M +
        N *
          tanP *
          ((A * A) / 2 +
            ((5 - T + 9 * C + 4 * C * C) * Math.pow(A, 4)) / 24 +
            ((61 - 58 * T + T * T + 600 * C - 330 * ePrime2) * Math.pow(A, 6)) / 720));
    if (lat < 0) northing += 10000000.0;
    return { zone, hemi, easting, northing };
  }

  function updateHud(lat, lon) {
    $("hud-latlon").textContent = `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
    const u = quickLatLonToUtm(lat, lon);
    $("hud-epsg").textContent = `UTM ${u.zone}${u.hemi}`;
    $("hud-utm").textContent = `E ${u.easting.toFixed(0)} · N ${u.northing.toFixed(0)}`;
    if (state.map) {
      $("hud-zoom").textContent = String(state.map.getZoom());
    }
  }

  // ===== Inicialização do Mapa =====
  function initMap() {
    state.map = L.map("map", {
      center: state.initialCenter,
      zoom: state.initialZoom,
      zoomControl: false,
      preferCanvas: true,
    });

    setBasemap("osm");

    state.map.on("mousemove", (e) => {
      updateHud(e.latlng.lat, e.latlng.lng);
      if (state.mode === "rect" && state.drawStart) {
        const bounds = L.latLngBounds(state.drawStart, e.latlng);
        drawBboxRect(bounds, true);
      } else if (state.mode === "poly" && state.polyDraftPts.length > 0) {
        renderPolyDraft([...state.polyDraftPts, [e.latlng.lat, e.latlng.lng]]);
      }
    });

    state.map.on("zoomend", () => {
      $("hud-zoom").textContent = String(state.map.getZoom());
    });

    state.map.on("mousedown", (e) => {
      if (state.mode !== "rect") return;
      state.drawStart = e.latlng;
      state.map.dragging.disable();
    });

    state.map.on("mouseup", (e) => {
      if (state.mode !== "rect" || !state.drawStart) return;
      const start = state.drawStart;
      state.drawStart = null;
      state.map.dragging.enable();
      const bounds = L.latLngBounds(start, e.latlng);
      if (
        Math.abs(bounds.getEast() - bounds.getWest()) > 0.0002 &&
        Math.abs(bounds.getNorth() - bounds.getSouth()) > 0.0002
      ) {
        setBbox([bounds.getWest(), bounds.getSouth(), bounds.getEast(), bounds.getNorth()]);
        setMode("pan");
      }
    });

    state.map.on("click", (e) => {
      if (state.mode === "inspect") {
        inspectPoint(e.latlng.lat, e.latlng.lng);
      } else if (state.mode === "poly") {
        addPolyVertex(e.latlng.lat, e.latlng.lng);
      }
    });

    state.map.on("dblclick", (e) => {
      if (state.mode === "poly") {
        L.DomEvent.stop(e);
        if (state.polyDraftPts.length >= 3) {
          finishPolygon();
        }
      }
    });

    updateHud(state.initialCenter[0], state.initialCenter[1]);
  }

  function setBasemap(key) {
    const cfg = BASEMAPS[key] || BASEMAPS.osm;
    if (!cfg || !state.map) return;
    if (state.basemapLayer) state.map.removeLayer(state.basemapLayer);
    state.basemapLayer = L.tileLayer(cfg.url, {
      attribution: cfg.attribution,
      maxZoom: cfg.maxZoom,
    }).addTo(state.map);
    state.basemapLayer.bringToBack();
    state.currentBasemap = key in BASEMAPS ? key : "osm";
    document.querySelectorAll(".basemap-card").forEach((el) => {
      el.classList.toggle("active", el.dataset.basemap === state.currentBasemap);
    });
  }

  function setMode(mode) {
    state.mode = mode;
    const canvas = $("map");
    canvas.classList.toggle("mode-rect", mode === "rect");
    canvas.classList.toggle("mode-poly", mode === "poly");
    canvas.classList.toggle("mode-inspect", mode === "inspect");
    if (state.map) {
      if (mode === "poly") {
        state.map.doubleClickZoom.disable();
      } else {
        state.map.doubleClickZoom.enable();
      }
    }
    if (mode !== "rect" && state.map) {
      state.drawStart = null;
      state.map.dragging.enable();
    }
    $("poly-hint").classList.toggle("hidden", mode !== "poly");
    $("btn-finish-poly").classList.toggle("hidden", !(mode === "poly" && state.polyDraftPts.length >= 3));
    $("tool-pan").classList.toggle("active", mode === "pan");
    $("tool-rect").classList.toggle("active", mode === "rect");
    $("tool-poly").classList.toggle("active", mode === "poly");
    $("tool-inspect").classList.toggle("active", mode === "inspect");
    $("btn-draw-bbox").classList.toggle("active", mode === "rect");
    $("btn-draw-poly").classList.toggle("active", mode === "poly");
  }

  // ===== Desenho de Polígono =====
  function clearPolyDraft() {
    state.polyDraftPts = [];
    if (state.polyDraftLine) {
      state.map.removeLayer(state.polyDraftLine);
      state.polyDraftLine = null;
    }
    state.polyDraftMarkers.forEach((m) => state.map.removeLayer(m));
    state.polyDraftMarkers = [];
    $("btn-finish-poly").classList.add("hidden");
  }

  function renderPolyDraft(latlngs) {
    if (state.polyDraftLine) state.map.removeLayer(state.polyDraftLine);
    if (latlngs.length >= 3) {
      state.polyDraftLine = L.polygon(latlngs, {
        color: "#1f5c43",
        weight: 2,
        dashArray: "6 4",
        fillColor: "#1f5c43",
        fillOpacity: 0.14,
      }).addTo(state.map);
    } else if (latlngs.length >= 2) {
      state.polyDraftLine = L.polyline(latlngs, {
        color: "#1f5c43",
        weight: 2,
        dashArray: "6 4",
      }).addTo(state.map);
    }
  }

  function addPolyVertex(lat, lon) {
    const idx = state.polyDraftPts.length;
    state.polyDraftPts.push([lat, lon]);
    const isFirst = idx === 0;
    const icon = L.divIcon({
      className: "",
      html: `<div class="poly-vertex-dot ${isFirst ? "first" : ""}"></div>`,
      iconSize: [isFirst ? 12 : 10, isFirst ? 12 : 10],
      iconAnchor: [isFirst ? 6 : 5, isFirst ? 6 : 5],
    });
    const marker = L.marker([lat, lon], { icon, interactive: isFirst }).addTo(state.map);
    if (isFirst) {
      marker.on("click", (ev) => {
        L.DomEvent.stop(ev);
        if (state.polyDraftPts.length >= 3) finishPolygon();
      });
    }
    state.polyDraftMarkers.push(marker);
    renderPolyDraft(state.polyDraftPts);
    $("btn-finish-poly").classList.toggle("hidden", state.polyDraftPts.length < 3);
  }

  async function finishPolygon() {
    if (state.polyDraftPts.length < 3) {
      toast("Adicione pelo menos 3 vértices para fechar o polígono.", "error");
      return;
    }
    const ptsLatLon = [...state.polyDraftPts];
    clearPolyDraft();
    setMode("pan");
    await setPolygon(ptsLatLon.map(([lat, lon]) => [lon, lat]), false);
    toast(`Polígono definido (${ptsLatLon.length} vértices).`, "success");
  }

  async function setPolygon(coordsLonLat, fit = false) {
    if (state.bboxRect) {
      state.map.removeLayer(state.bboxRect);
      state.bboxRect = null;
    }
    if (state.polyLayer) {
      state.map.removeLayer(state.polyLayer);
      state.polyLayer = null;
    }
    state.polyCoords = coordsLonLat;
    const latlngs = coordsLonLat.map(([lon, lat]) => [lat, lon]);
    state.polyLayer = L.polygon(latlngs, {
      color: "#1f5c43",
      weight: 2.2,
      dashArray: "8 4",
      fillColor: "#1f5c43",
      fillOpacity: 0.12,
    }).addTo(state.map);

    const bounds = state.polyLayer.getBounds();
    state.bbox = [bounds.getWest(), bounds.getSouth(), bounds.getEast(), bounds.getNorth()];
    $("bbox-min-lon").value = state.bbox[0].toFixed(5);
    $("bbox-min-lat").value = state.bbox[1].toFixed(5);
    $("bbox-max-lon").value = state.bbox[2].toFixed(5);
    $("bbox-max-lat").value = state.bbox[3].toFixed(5);
    if (fit) state.map.fitBounds(bounds, { padding: [50, 50] });

    $("bbox-metrics").classList.remove("hidden");
    $("bbox-status-pill").textContent = `Polígono (${coordsLonLat.length})`;
    $("bbox-status-pill").className = "pill pill-active";

    const bridge = api();
    let okLimit = state.bbox[2] - state.bbox[0] <= 0.5 && state.bbox[3] - state.bbox[1] <= 0.5;
    if (bridge) {
      const epsgVal = $("opt-epsg").value ? Number($("opt-epsg").value) : null;
      const info = await bridge.describe_polygon(coordsLonLat, epsgVal);
      if (info.ok) {
        $("metric-dims").textContent = `Perím. ${info.perimeter_m.toFixed(0)} m`;
        const areaStr = info.area_km2 >= 1 ? `${info.area_km2.toFixed(2)} km²` : `${info.area_ha.toFixed(2)} ha`;
        $("metric-area").textContent = areaStr;
        $("metric-crs").textContent = `EPSG:${info.epsg}`;
        okLimit = info.within_export_limit;
      }
    }

    const warn = $("metric-warning");
    if (!okLimit) {
      warn.textContent = "Área maior que 0,5° por lado. Reduza o polígono para exportar via Overpass.";
      warn.classList.remove("hidden");
      $("bbox-status-pill").textContent = "Muito grande";
      $("bbox-status-pill").className = "pill pill-warn";
    } else {
      warn.classList.add("hidden");
    }

    $("btn-go-export").disabled = !okLimit;
    $("btn-export-dxf").disabled = !okLimit;
    $("export-hint").textContent = okLimit
      ? "Recorte poligonal pronto para extração OpenStreetMap -> DXF métrico."
      : "Reduza o polígono para até 0,5° por lado.";
  }

  // ===== Seleção de Área (BBox) =====
  function drawBboxRect(bounds, temp = false) {
    if (state.bboxRect) state.map.removeLayer(state.bboxRect);
    state.bboxRect = L.rectangle(bounds, {
      color: "#1f5c43",
      weight: temp ? 1.5 : 2,
      dashArray: temp ? "5 4" : "8 4",
      fillColor: "#1f5c43",
      fillOpacity: temp ? 0.14 : 0.1,
    }).addTo(state.map);
  }

  async function setBbox(bboxCoords, fit = false) {
    const [minLon, minLat, maxLon, maxLat] = bboxCoords.map(Number);
    if ([minLon, minLat, maxLon, maxLat].some(Number.isNaN)) return;
    if (minLon >= maxLon || minLat >= maxLat) {
      toast("Bounding box inválido: Min deve ser menor que Max.", "error");
      return;
    }

    if (state.polyLayer) {
      state.map.removeLayer(state.polyLayer);
      state.polyLayer = null;
    }
    state.polyCoords = null;
    clearPolyDraft();
    state.bbox = [minLon, minLat, maxLon, maxLat];
    $("bbox-min-lon").value = minLon.toFixed(5);
    $("bbox-min-lat").value = minLat.toFixed(5);
    $("bbox-max-lon").value = maxLon.toFixed(5);
    $("bbox-max-lat").value = maxLat.toFixed(5);

    const bounds = L.latLngBounds([minLat, minLon], [maxLat, maxLon]);
    drawBboxRect(bounds, false);
    if (fit) state.map.fitBounds(bounds, { padding: [50, 50] });

    $("bbox-metrics").classList.remove("hidden");
    $("bbox-status-pill").textContent = "Ativa";
    $("bbox-status-pill").className = "pill pill-active";

    const bridge = api();
    let okLimit = maxLon - minLon <= 0.5 && maxLat - minLat <= 0.5;
    if (bridge) {
      const epsgVal = $("opt-epsg").value ? Number($("opt-epsg").value) : null;
      const info = await bridge.describe_bbox(state.bbox, epsgVal);
      if (info.ok) {
        $("metric-dims").textContent = `${info.width_m.toFixed(0)} × ${info.height_m.toFixed(0)} m`;
        const areaStr = info.area_km2 >= 1 ? `${info.area_km2.toFixed(2)} km²` : `${info.area_ha.toFixed(2)} ha`;
        $("metric-area").textContent = areaStr;
        $("metric-crs").textContent = `EPSG:${info.epsg}`;
        okLimit = info.within_export_limit;
      }
    }

    const warn = $("metric-warning");
    if (!okLimit) {
      warn.textContent = "Área maior que 0,5° por lado. Reduza o recorte para exportar via Overpass.";
      warn.classList.remove("hidden");
      $("bbox-status-pill").textContent = "Muito grande";
      $("bbox-status-pill").className = "pill pill-warn";
    } else {
      warn.classList.add("hidden");
    }

    $("btn-go-export").disabled = !okLimit;
    $("btn-export-dxf").disabled = !okLimit;
    $("export-hint").textContent = okLimit
      ? "Área pronta para extração vetorial OpenStreetMap -> DXF métrico."
      : "Reduza a área selecionada para até 0,5° por lado.";
  }

  function clearBbox() {
    state.bbox = null;
    state.polyCoords = null;
    clearPolyDraft();
    if (state.bboxRect) {
      state.map.removeLayer(state.bboxRect);
      state.bboxRect = null;
    }
    if (state.polyLayer) {
      state.map.removeLayer(state.polyLayer);
      state.polyLayer = null;
    }
    ["bbox-min-lon", "bbox-min-lat", "bbox-max-lon", "bbox-max-lat"].forEach((id) => ($(id).value = ""));
    $("bbox-metrics").classList.add("hidden");
    $("bbox-status-pill").textContent = "Nenhuma";
    $("bbox-status-pill").className = "pill pill-muted";
    $("btn-go-export").disabled = true;
    $("btn-export-dxf").disabled = true;
    $("export-hint").textContent = "Selecione uma área no mapa para habilitar a exportação via OpenStreetMap / Overpass.";
  }

  // ===== Inspeção de Coordenadas =====
  async function inspectPoint(lat, lon, panTo = false) {
    const pinIcon = L.divIcon({
      className: "zwmap-pin",
      html: `<svg width="24" height="24" viewBox="0 0 24 24" fill="#c05a32" stroke="#ffffff" stroke-width="2"><path d="M12 22s7-6.2 7-12a7 7 0 1 0-14 0c0 5.8 7 12 7 12z"/><circle cx="12" cy="10" r="2.6" fill="#ffffff" stroke="none"/></svg>`,
      iconSize: [24, 24],
      iconAnchor: [12, 22],
    });
    if (state.inspectMarker) state.map.removeLayer(state.inspectMarker);
    state.inspectMarker = L.marker([lat, lon], { icon: pinIcon }).addTo(state.map);
    if (panTo) state.map.setView([lat, lon], Math.max(state.map.getZoom(), 15));

    let epsgLabel = "UTM";
    let utmText = "";
    const bridge = api();
    if (bridge) {
      const res = await bridge.latlon_to_utm(lat, lon);
      if (res.ok) {
        epsgLabel = `EPSG:${res.epsg}`;
        utmText = `E ${res.easting.toFixed(2)} · N ${res.northing.toFixed(2)}`;
      }
    }
    if (!utmText) {
      const u = quickLatLonToUtm(lat, lon);
      epsgLabel = `UTM ${u.zone}${u.hemi}`;
      utmText = `E ${u.easting.toFixed(1)} · N ${u.northing.toFixed(1)}`;
    }

    const latlonStr = `${lat.toFixed(6)}, ${lon.toFixed(6)}`;
    $("inspected-latlon").textContent = latlonStr;
    $("inspected-epsg-tag").textContent = epsgLabel;
    $("inspected-utm").textContent = utmText;
    $("inspected-card").classList.remove("hidden");

    state.inspectMarker
      .bindPopup(
        `<strong>Coordenada inspecionada</strong><br/><span class="mono">WGS84: ${latlonStr}</span><br/><span class="mono">${epsgLabel}: ${utmText}</span>`
      )
      .openPopup();
  }

  // ===== Busca de Localidades & Coordenadas =====
  async function runSearch(query, autoJumpIfCoord = false) {
    const bridge = api();
    const q = query.trim();
    const box = $("search-results");
    if (!q || q.length < 2) {
      box.classList.add("hidden");
      return;
    }
    if (!bridge) {
      toast("API desktop ainda não inicializada.", "error");
      return;
    }

    const res = await bridge.search_places(q, 6);
    if (!res.ok) {
      box.innerHTML = `<div class="search-result-item"><strong>Erro na busca</strong><span>${res.error || "Tente novamente"}</span></div>`;
      box.classList.remove("hidden");
      return;
    }

    if (res.type === "coordinate" && res.coordinate) {
      const c = res.coordinate;
      if (autoJumpIfCoord) {
        inspectPoint(c.lat, c.lon, true);
        box.classList.add("hidden");
        toast(`Movido para ${c.lat.toFixed(5)}, ${c.lon.toFixed(5)}`, "success");
      } else {
        box.innerHTML = "";
        const btn = document.createElement("button");
        btn.className = "search-result-item";
        btn.type = "button";
        btn.innerHTML = `<strong>Ir para coordenada (${c.format.toUpperCase()})</strong><span class="mono">${c.lat.toFixed(6)}, ${c.lon.toFixed(6)} · EPSG:${c.epsg}</span>`;
        btn.onclick = () => {
          inspectPoint(c.lat, c.lon, true);
          box.classList.add("hidden");
        };
        box.appendChild(btn);
        box.classList.remove("hidden");
      }
      return;
    }

    state.searchResults = res.results || [];
    if (!state.searchResults.length) {
      box.innerHTML = `<div class="search-result-item"><strong>Nenhum local encontrado</strong><span>Tente nome da cidade, bairro ou coordenadas.</span></div>`;
      box.classList.remove("hidden");
      return;
    }

    box.innerHTML = "";
    state.searchResults.forEach((item) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "search-result-item";
      btn.innerHTML = `<strong>${escapeHtml(item.name)}</strong><span>${escapeHtml(item.display_name)}</span>`;
      btn.onclick = () => {
        box.classList.add("hidden");
        $("search-input").value = item.name;
        if (item.bbox) {
          const [w, s, e, n] = item.bbox;
          state.map.fitBounds(
            [
              [s, w],
              [n, e],
            ],
            { padding: [40, 40], maxZoom: 16 }
          );
        } else {
          state.map.setView([item.lat, item.lon], 15);
        }
        inspectPoint(item.lat, item.lon, false);
      };
      box.appendChild(btn);
    });
    box.classList.remove("hidden");
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // ===== Importação de Camadas QGIS / Google Earth Pro =====
  async function pickAndImportFiles() {
    const bridge = api();
    if (!bridge) return;
    const res = await bridge.pick_and_import_files();
    if (res.cancelled) return;
    if (res.layers && res.layers.length) {
      res.layers.forEach(addImportedLayer);
      switchTab("layers");
      toast(`${res.layers.length} camada(s) importada(s) com sucesso.`, "success");
    }
    if (res.errors && res.errors.length) {
      res.errors.forEach((err) => toast(err, "error"));
    }
  }

  function addImportedLayer(meta) {
    const layer = L.geoJSON(meta.geojson, {
      style: () => ({
        color: meta.color,
        weight: 2.2,
        opacity: 0.92,
        fillColor: meta.color,
        fillOpacity: 0.16,
      }),
      pointToLayer: (feature, latlng) =>
        L.circleMarker(latlng, {
          radius: 5.5,
          color: "#ffffff",
          weight: 1.5,
          fillColor: meta.color,
          fillOpacity: 0.95,
        }),
      onEachFeature: (feature, lyr) => {
        const props = feature.properties || {};
        const entries = Object.entries(props).slice(0, 8);
        if (entries.length) {
          const rows = entries
            .map(([k, v]) => `<div><strong>${escapeHtml(k)}:</strong> ${escapeHtml(v)}</div>`)
            .join("");
          lyr.bindPopup(`<div><strong>${escapeHtml(meta.name)}</strong><hr style="margin:4px 0;border:none;border-top:1px solid #e5e5e5"/>${rows}</div>`);
        }
      },
    }).addTo(state.map);

    state.layers.set(meta.id, { meta, leafletLayer: layer, visible: true });
    renderLayerList();

    if (meta.bounds) {
      const [w, s, e, n] = meta.bounds;
      state.map.fitBounds(
        [
          [s, w],
          [n, e],
        ],
        { padding: [50, 50], maxZoom: 17 }
      );
    }
  }

  function renderLayerList() {
    const list = $("layers-list");
    const count = state.layers.size;
    $("layers-empty").classList.toggle("hidden", count > 0);
    $("btn-clear-layers").classList.toggle("hidden", count === 0);
    $("layers-badge").textContent = String(count);
    $("layers-badge").classList.toggle("hidden", count === 0);

    list.innerHTML = "";
    state.layers.forEach(({ meta, leafletLayer, visible }, id) => {
      const li = document.createElement("li");
      li.className = "layer-item";
      li.innerHTML = `
        <div class="layer-item-head">
          <input type="checkbox" ${visible ? "checked" : ""} aria-label="Visibilidade da camada ${escapeHtml(meta.name)}" />
          <span class="layer-dot" style="background:${meta.color}"></span>
          <span class="layer-name" title="${escapeHtml(meta.filename)}">${escapeHtml(meta.name)}</span>
        </div>
        <div class="layer-meta">
          <span class="mono">${escapeHtml(meta.format)}</span>
          <span>·</span>
          <span>${meta.feature_count} feição(ões)</span>
          <span>·</span>
          <span class="mono">${escapeHtml(meta.crs_note)}</span>
        </div>
        <div class="layer-actions">
          <button type="button" data-act="zoom">Zoom</button>
          <button type="button" data-act="bbox">Usar área</button>
          <button type="button" data-act="remove" class="danger">Remover</button>
        </div>
      `;

      li.querySelector('input[type="checkbox"]').addEventListener("change", (ev) => {
        const entry = state.layers.get(id);
        if (!entry) return;
        entry.visible = ev.target.checked;
        if (entry.visible) entry.leafletLayer.addTo(state.map);
        else state.map.removeLayer(entry.leafletLayer);
      });

      li.querySelector('[data-act="zoom"]').onclick = () => {
        if (!meta.bounds) return;
        const [w, s, e, n] = meta.bounds;
        state.map.fitBounds(
          [
            [s, w],
            [n, e],
          ],
          { padding: [50, 50], maxZoom: 17 }
        );
      };

      li.querySelector('[data-act="bbox"]').onclick = () => {
        if (!meta.bounds) {
          toast("Esta camada não possui extensão válida.", "error");
          return;
        }
        const [w, s, e, n] = meta.bounds;
        const padLon = Math.max((e - w) * 0.08, 0.0005);
        const padLat = Math.max((n - s) * 0.08, 0.0005);
        setBbox([w - padLon, s - padLat, e + padLon, n + padLat], true);
        switchTab("area");
        toast("Área de seleção ajustada para a camada.", "success");
      };

      li.querySelector('[data-act="remove"]').onclick = () => {
        state.map.removeLayer(leafletLayer);
        state.layers.delete(id);
        renderLayerList();
      };

      list.appendChild(li);
    });
  }

  // ===== Exportação DXF & Preview Modal =====
  function getEnabledLayers() {
    return Array.from(document.querySelectorAll('#export-layers-list input[type="checkbox"]:checked')).map(
      (el) => el.dataset.layer
    );
  }

  async function runExport() {
    if (!state.bbox) {
      toast("Selecione uma área antes de exportar.", "error");
      return;
    }
    const enabledLayers = getEnabledLayers();
    if (!enabledLayers.length) {
      toast("Marque pelo menos uma camada para exportar.", "error");
      return;
    }
    const bridge = api();
    if (!bridge) return;

    $("btn-export-dxf").disabled = true;
    $("export-progress").classList.remove("hidden");

    const params = {
      bbox: state.bbox,
      clip_polygon: state.polyCoords,
      enabled_layers: enabledLayers,
      out_dir: $("export-out-dir").value,
      epsg: $("opt-epsg").value || null,
      simplify: Number($("opt-simplify").value || 0.5),
      min_area: Number($("opt-min-area").value || 4),
      min_length: Number($("opt-min-length").value || 1),
      derive_blocks: $("opt-derive-blocks").checked && enabledLayers.includes("CTX_QUADRAS_APROX"),
      save_raw_json: $("opt-save-raw").checked,
    };

    try {
      const res = await bridge.export_dxf(params);
      if (!res.ok) {
        toast(`Erro ao exportar: ${res.error}`, "error");
        return;
      }
      state.lastExport = res;
      $("last-export-card").classList.remove("hidden");
      $("last-export-meta").textContent = `EPSG:${res.epsg} · ${res.total_entities} entidades · ${res.audit_errors} erro(s)`;
      openPreviewModal(res);
      toast("DXF e prévia gerados com sucesso!", "success");
    } catch (err) {
      toast(`Falha inesperada: ${err}`, "error");
    } finally {
      $("export-progress").classList.add("hidden");
      $("btn-export-dxf").disabled = !state.bbox;
    }
  }

  function openPreviewModal(res) {
    $("preview-subtitle").textContent = `EPSG:${res.epsg} (${res.crs_name}) · ${res.total_entities} entidades · ${res.dxf_path}`;
    $("preview-img").src = res.preview_data_url;

    const banner = $("audit-banner");
    banner.textContent =
      res.audit_errors === 0
        ? `Auditoria DXF aprovada — 0 erros, ${res.total_entities} entidades geradas (${res.raw_elements} elementos OSM brutos).`
        : `Auditoria DXF detectou ${res.audit_errors} erro(s).`;
    banner.classList.toggle("has-errors", res.audit_errors > 0);

    const tbody = $("audit-table-body");
    tbody.innerHTML = "";
    (res.layers || []).forEach((row) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td class="mono">${escapeHtml(row.layer)}</td>
        <td class="num">${row.closed_polylines}</td>
        <td class="num">${row.open_polylines}</td>
        <td class="num">${row.texts}</td>
        <td class="num"><strong>${row.total}</strong></td>
      `;
      tbody.appendChild(tr);
    });

    $("report-pre").textContent = res.report_md || "";
    $("preview-modal").classList.remove("hidden");
  }

  // ===== Abas & Bindings =====
  function switchTab(tabKey) {
    document.querySelectorAll(".tab-btn").forEach((b) => {
      const active = b.dataset.tab === tabKey;
      b.classList.toggle("active", active);
      b.setAttribute("aria-selected", String(active));
    });
    document.querySelectorAll(".tab-panel").forEach((p) => {
      p.classList.toggle("active", p.id === `tab-${tabKey}`);
    });
  }

  function bindEvents() {
    document.querySelectorAll(".tab-btn").forEach((b) => {
      b.addEventListener("click", () => switchTab(b.dataset.tab));
    });

    $("btn-toggle-sidebar").addEventListener("click", () => {
      const collapsed = $("sidebar").classList.toggle("collapsed");
      $("btn-toggle-sidebar").setAttribute("aria-expanded", String(!collapsed));
    });

    document.querySelectorAll(".basemap-card").forEach((el) => {
      el.addEventListener("click", () => setBasemap(el.dataset.basemap));
    });

    // Ferramentas dock + atalhos
    $("tool-pan").addEventListener("click", () => setMode("pan"));
    $("tool-rect").addEventListener("click", () => setMode("rect"));
    $("tool-poly").addEventListener("click", () => {
      clearPolyDraft();
      setMode(state.mode === "poly" ? "pan" : "poly");
      if (state.mode === "poly") toast("Clique no mapa para marcar os vértices do polígono.", "info");
    });
    $("tool-inspect").addEventListener("click", () => setMode("inspect"));
    $("btn-zoom-in").addEventListener("click", () => state.map.zoomIn());
    $("btn-zoom-out").addEventListener("click", () => state.map.zoomOut());
    $("btn-home").addEventListener("click", () => state.map.setView(state.initialCenter, state.initialZoom));

    $("btn-draw-bbox").addEventListener("click", () => {
      clearPolyDraft();
      setMode(state.mode === "rect" ? "pan" : "rect");
      if (state.mode === "rect") toast("Arraste no mapa para selecionar a área.", "info");
    });

    $("btn-draw-poly").addEventListener("click", () => {
      clearPolyDraft();
      setMode(state.mode === "poly" ? "pan" : "poly");
      if (state.mode === "poly") toast("Clique no mapa para marcar os vértices do polígono.", "info");
    });

    $("btn-finish-poly").addEventListener("click", finishPolygon);

    $("btn-layers-all").addEventListener("click", () => {
      document.querySelectorAll('#export-layers-list input[type="checkbox"]').forEach((el) => (el.checked = true));
      $("opt-derive-blocks").checked = true;
    });
    $("btn-layers-none").addEventListener("click", () => {
      document.querySelectorAll('#export-layers-list input[type="checkbox"]').forEach((el) => (el.checked = false));
      $("opt-derive-blocks").checked = false;
    });
    document.querySelector('#export-layers-list input[data-layer="CTX_QUADRAS_APROX"]').addEventListener("change", (ev) => {
      $("opt-derive-blocks").checked = ev.target.checked;
    });
    $("opt-derive-blocks").addEventListener("change", (ev) => {
      document.querySelector('#export-layers-list input[data-layer="CTX_QUADRAS_APROX"]').checked = ev.target.checked;
    });

    $("btn-use-viewport").addEventListener("click", () => {
      const b = state.map.getBounds();
      setBbox([b.getWest(), b.getSouth(), b.getEast(), b.getNorth()]);
      toast("Área ajustada para a visualização atual.", "success");
    });

    $("btn-clear-bbox").addEventListener("click", clearBbox);

    ["bbox-min-lon", "bbox-min-lat", "bbox-max-lon", "bbox-max-lat"].forEach((id) => {
      $(id).addEventListener("change", () => {
        const vals = [
          parseFloat($("bbox-min-lon").value),
          parseFloat($("bbox-min-lat").value),
          parseFloat($("bbox-max-lon").value),
          parseFloat($("bbox-max-lat").value),
        ];
        if (vals.every((v) => !Number.isNaN(v))) setBbox(vals, true);
      });
    });

    $("btn-go-export").addEventListener("click", () => {
      switchTab("export");
      runExport();
    });

    // Busca
    const input = $("search-input");
    input.addEventListener("input", () => {
      $("btn-search-clear").classList.toggle("hidden", !input.value);
      clearTimeout(state.searchDebounce);
      state.searchDebounce = setTimeout(() => runSearch(input.value, false), 320);
    });
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        runSearch(input.value, true);
      } else if (e.key === "Escape") {
        $("search-results").classList.add("hidden");
      }
    });
    $("btn-search-go").addEventListener("click", () => runSearch(input.value, true));
    $("btn-search-clear").addEventListener("click", () => {
      input.value = "";
      $("btn-search-clear").classList.add("hidden");
      $("search-results").classList.add("hidden");
      input.focus();
    });

    // Copiar coordenadas
    $("btn-copy-latlon").addEventListener("click", () => {
      navigator.clipboard?.writeText($("inspected-latlon").textContent);
      toast("Coordenada WGS84 copiada.", "success");
    });
    $("btn-copy-utm").addEventListener("click", () => {
      navigator.clipboard?.writeText(`${$("inspected-epsg-tag").textContent} ${$("inspected-utm").textContent}`);
      toast("Coordenada UTM copiada.", "success");
    });

    // Camadas
    $("btn-import-files").addEventListener("click", pickAndImportFiles);
    $("btn-clear-layers").addEventListener("click", () => {
      state.layers.forEach(({ leafletLayer }) => state.map.removeLayer(leafletLayer));
      state.layers.clear();
      renderLayerList();
    });

    // Exportar
    $("btn-pick-folder").addEventListener("click", async () => {
      const bridge = api();
      if (!bridge) return;
      const res = await bridge.pick_output_folder();
      if (res.ok && res.folder) $("export-out-dir").value = res.folder;
    });
    $("btn-export-dxf").addEventListener("click", runExport);
    $("btn-open-preview").addEventListener("click", () => state.lastExport && openPreviewModal(state.lastExport));
    $("btn-open-folder").addEventListener("click", () => state.lastExport && api()?.open_path(state.lastExport.out_dir));

    // Modal
    $("btn-modal-close").addEventListener("click", () => $("preview-modal").classList.add("hidden"));
    $("btn-modal-open-folder").addEventListener("click", () => state.lastExport && api()?.open_path(state.lastExport.out_dir));
    $("btn-modal-open-dxf").addEventListener("click", () => state.lastExport && api()?.open_path(state.lastExport.dxf_path));
    $("preview-modal").addEventListener("click", (e) => {
      if (e.target === $("preview-modal")) $("preview-modal").classList.add("hidden");
    });
    document.querySelectorAll(".modal-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".modal-tab").forEach((b) => b.classList.toggle("active", b === btn));
        document.querySelectorAll(".mtab-panel").forEach((p) => p.classList.toggle("active", p.id === `mtab-${btn.dataset.mtab}`));
      });
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        clearPolyDraft();
        setMode("pan");
        $("preview-modal").classList.add("hidden");
        $("search-results").classList.add("hidden");
      } else if (e.key === "Enter" && state.mode === "poly" && state.polyDraftPts.length >= 3) {
        e.preventDefault();
        finishPolygon();
      }
    });
  }

  async function initPywebviewConfig() {
    const bridge = api();
    if (!bridge) return;
    const cfg = await bridge.get_initial_config();
    if (cfg.default_out_dir) $("export-out-dir").value = cfg.default_out_dir;
    if (cfg.initial_center) {
      state.initialCenter = cfg.initial_center;
      state.initialZoom = cfg.initial_zoom || 14;
      if (state.map) state.map.setView(state.initialCenter, state.initialZoom);
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    initMap();
    bindEvents();
    if (api()) {
      initPywebviewConfig();
    } else {
      window.addEventListener("pywebviewready", initPywebviewConfig);
    }
  });
})();
