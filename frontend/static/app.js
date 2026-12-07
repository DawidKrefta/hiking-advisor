const state = {
  messages: [],
  trails: [],
  trailContext: [],
  allLocations: [],
  map: null,
  markerLayer: null,
  mapSelectionActive: false,
  activeToolEvent: null,
};

const elements = {
  messages: document.querySelector("#messages"),
  executionLog: document.querySelector("#execution-log"),
  results: document.querySelector("#results"),
  resultCount: document.querySelector("#result-count"),
  error: document.querySelector("#error"),
  status: document.querySelector("#tool-status"),
  form: document.querySelector("#chat-form"),
  input: document.querySelector("#chat-input"),
  state: document.querySelector("#state"),
  minMiles: document.querySelector("#min-miles"),
  maxMiles: document.querySelector("#max-miles"),
  maxGrade: document.querySelector("#max-grade"),
  surface: document.querySelector("#surface"),
  motorized: document.querySelector("#motorized"),
  topK: document.querySelector("#top-k"),
  filterCount: document.querySelector("#filter-count"),
  map: document.querySelector("#trail-map"),
  mapStatus: document.querySelector("#map-status"),
};

function filters() {
  const number = (element) => element.value === "" ? null : Number(element.value);
  return {
    state: elements.state.value || null,
    min_miles: number(elements.minMiles),
    max_miles: number(elements.maxMiles),
    max_grade: number(elements.maxGrade),
    surface: elements.surface.value || null,
    motorized: elements.motorized.value || null,
    top_k: Number(elements.topK.value),
  };
}

function updateFilterCount() {
  const active = filters();
  const count = Object.entries(active).filter(([key, value]) => {
    if (value === null || value === "") return false;
    return key !== "top_k" || value !== 3;
  }).length;
  elements.filterCount.textContent = count;
  elements.filterCount.hidden = count === 0;
}

async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || "The request failed.");
  return payload;
}

function setBusy(busy, message = "Thinking...") {
  document.querySelectorAll("button").forEach((button) => button.disabled = busy);
  elements.status.textContent = busy ? message : "Ready";
}

function showError(message) {
  elements.error.textContent = message;
  elements.error.hidden = !message;
}

function addMessage(role, content, save = true) {
  if (save) state.messages.push({ role, content });
  const bubble = document.createElement("div");
  bubble.className = `message ${role}`;
  bubble.textContent = content;
  elements.messages.append(bubble);
  elements.messages.scrollTop = elements.messages.scrollHeight;
  requestAnimationFrame(() => {
    requestAnimationFrame(() => state.map?.invalidateSize(false));
  });
}

function addExecutionEvent(message, kind = "") {
  const item = document.createElement("div");
  item.className = `execution-event ${kind}`.trim();
  item.textContent = message;
  elements.executionLog.append(item);
  elements.executionLog.scrollTop = elements.executionLog.scrollHeight;
  return item;
}

function handleExecutionEvent(event) {
  if (event.type === "guardrail_block") {
    const categories = {
      investment_advice: "investment advice",
      bomb_instructions: "bomb-making instructions",
    };
    elements.status.textContent = "Guardrail blocked";
    addExecutionEvent(
      `Blocked before LLM: ${categories[event.category] || "restricted request"}`,
      "error",
    );
  } else if (event.type === "thinking") {
    elements.status.textContent = "Processing...";
    addExecutionEvent("Assistant is processing the request", "active");
  } else if (event.type === "tool_start") {
    const message = event.via === "MCP"
      ? `Calling MCP: ${event.tool}`
      : `Started tool: ${event.tool}`;
    elements.status.textContent = event.via === "MCP" ? "Calling MCP..." : `Using ${event.tool}...`;
    state.activeToolEvent = addExecutionEvent(message, "active");
    state.activeToolEvent.dataset.tool = event.tool;
  } else if (event.type === "tool_complete") {
    if (state.activeToolEvent?.dataset.tool === event.tool) {
      state.activeToolEvent.className = "execution-event complete";
      state.activeToolEvent = null;
    }
    const message = event.via === "MCP"
      ? `MCP call completed: ${event.tool}`
      : `Completed tool: ${event.tool}`;
    addExecutionEvent(message, "complete");
  } else if (event.type === "done") {
    addExecutionEvent("Request completed", "complete");
  }
}

async function readChatStream(body, onEvent) {
  const response = await fetch("/api/chat/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.detail || "The request failed.");
  }
  if (!response.body) throw new Error("The chat stream is unavailable.");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let result = null;
  const processLine = (line) => {
    if (!line.startsWith("data:")) return;
    const event = JSON.parse(line.slice(5).trim());
    if (event.type === "error") throw new Error(event.message || "The chat request failed.");
    if (event.type === "done") result = event.response;
    else onEvent(event);
  };

  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    let newline = buffer.indexOf("\n");
    while (newline !== -1) {
      processLine(buffer.slice(0, newline).replace(/\r$/, ""));
      buffer = buffer.slice(newline + 1);
      newline = buffer.indexOf("\n");
    }
    if (done) {
      if (buffer) processLine(buffer.replace(/\r$/, ""));
      break;
    }
  }
  if (!result) throw new Error("The chat stream ended before a response arrived.");
  return result;
}

function initializeMap() {
  if (!window.L || !elements.map) return;
  state.map = L.map(elements.map, {
    zoomControl: true,
    minZoom: 3,
    preferCanvas: true,
  }).setView([39.5, -98.35], 4);

  L.tileLayer(
    "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    {
      maxZoom: 19,
      attribution:
        "Tiles © Esri — Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community",
    },
  ).addTo(state.map);
  state.markerLayer = L.layerGroup().addTo(state.map);

  const guideColumn = document.querySelector(".guide-column");
  if (guideColumn && window.ResizeObserver) {
    const observer = new ResizeObserver(() => {
      requestAnimationFrame(() => state.map.invalidateSize(false));
    });
    observer.observe(guideColumn);
    observer.observe(elements.map);
  }
}

function trailPopup(trail, selectable = false) {
  const content = document.createElement("div");
  content.className = "map-popup";
  const title = document.createElement("strong");
  title.textContent = trail.name;
  content.append(title);

  const button = document.createElement("button");
  button.type = "button";
  button.textContent = selectable ? "View trail result" : "Ask assistant for details";
  if (selectable) {
    button.addEventListener("click", () => {
      document.querySelector(`[data-trail-slug="${CSS.escape(trail.slug)}"]`)?.scrollIntoView({
        behavior: "smooth",
        block: "center",
      });
    });
  } else {
    button.addEventListener("click", async () => {
      button.disabled = true;
      button.textContent = "Loading...";
      showError("");
      try {
        const details = await request(`/api/trails/${encodeURIComponent(trail.slug)}`);
        const stateName = details.state_names ? ` in ${details.state_names}` : "";
        const prompt = `Tell me about the hiking trail "${details.name}"${stateName}.`;
        state.trailContext = [details];
        document.querySelector(".chat-panel")?.scrollIntoView({
          behavior: "smooth",
          block: "center",
        });
        await sendMessage(prompt);
      } catch (error) {
        showError(error.message);
      } finally {
        button.disabled = false;
        button.textContent = "Ask assistant for details";
      }
    });
  }
  content.append(button);
  return content;
}

function updateMap(trails, selectionActive) {
  if (!state.map || !state.markerLayer) return;
  state.mapSelectionActive = selectionActive;
  state.markerLayer.clearLayers();

  const renderer = L.canvas({ padding: 0.4 });
  const selected = selectionActive;
  trails.forEach((trail) => {
    if (trail.start_lat == null || trail.start_lon == null) return;
    const popup = trailPopup(trail, selected);
    const marker = selected
      ? L.marker([trail.start_lat, trail.start_lon], {
          icon: L.divIcon({
            className: "selected-trail-marker",
            html: '<span class="trail-pin"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m3 18 5.3-8 3.2 4 3.5-6 6 10H3Z" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="2"/><path d="m7 11.9 1.5 1.1 1.5-1.2" fill="none" stroke="currentColor" stroke-width="1.5"/></svg></span>',
            iconSize: [38, 38],
            iconAnchor: [19, 34],
            popupAnchor: [0, -34],
          }),
          keyboard: true,
          title: trail.name,
        })
      : L.circleMarker([trail.start_lat, trail.start_lon], {
          renderer,
          radius: 2.7,
          color: "#fffefa",
          weight: 0.45,
          fillColor: "#1f5a3a",
          fillOpacity: 0.88,
        });
    marker.bindPopup(popup).addTo(state.markerLayer);
  });

  if (selected && trails.length) {
    const bounds = L.latLngBounds(
      trails.map((trail) => [trail.start_lat, trail.start_lon]),
    );
    if (bounds.isValid()) state.map.fitBounds(bounds, { padding: [45, 45], maxZoom: 11 });
  } else if (!selected) {
    state.map.setView([39.5, -98.35], 4);
  }

  elements.mapStatus.textContent = selectionActive
    ? `${trails.length} recommended trail${trails.length === 1 ? "" : "s"}`
    : `${trails.length.toLocaleString()} trail locations`;
}

async function loadTrailLocations() {
  initializeMap();
  try {
    const payload = await request("/api/trails/locations");
    state.allLocations = payload.trails;
    updateMap(state.allLocations, false);
  } catch (error) {
    elements.mapStatus.textContent = "Map locations unavailable";
    showError(`Could not load map locations: ${error.message}`);
  }
}

function estimatedHikingTime(miles) {
  if (miles == null) return "Time unknown";
  const minutes = Math.round((Number(miles) / 2.2) * 60);
  if (minutes < 60) return `~${minutes} min`;
  const hours = Math.floor(minutes / 60);
  const remainder = minutes % 60;
  return remainder ? `~${hours} hr ${remainder} min` : `~${hours} hr`;
}

function trailBadges(trail) {
  const name = `${trail.name || ""} ${trail.forest_name || ""}`.toLowerCase();
  const gradeValues = (trail.grade || "").match(/\d+(?:\.\d+)?/g)?.map(Number) || [];
  const maxGrade = gradeValues.length ? Math.max(...gradeValues) : Infinity;
  const badges = [{ label: "Forest", icon: "tree" }];

  if (/(mountain|mount|peak|ridge|alpine|summit)/.test(name)) {
    badges.push({ label: "Mountain", icon: "mountain" });
  }
  if (/(lake|river|creek|stream|water|falls|cove|beach)/.test(name)) {
    badges.push({ label: "Waterfront", icon: "water" });
  }
  if (Number(trail.miles) <= 3 && maxGrade <= 8 && trail.motorized === "N") {
    badges.push({ label: "Family-friendly", icon: "family" });
  }
  return badges;
}

function trailTheme(trail) {
  const name = `${trail.name || ""} ${trail.forest_name || ""}`.toLowerCase();
  if (/(lake|river|creek|stream|water|falls|cove|beach)/.test(name)) return "waterfront";
  if (/(mountain|mount|peak|ridge|alpine|summit)/.test(name)) return "mountain";
  return "forest";
}

function badgeIcon(type) {
  const paths = {
    tree: '<path d="m12 2-6 8h4l-5 7h6v5h2v-5h6l-5-7h4l-6-8Z"/>',
    mountain: '<path d="m3 19 6-10 3 4 3-6 6 12H3Z"/>',
    water: '<path d="M3 8c3-3 6 3 9 0s6 3 9 0M3 13c3-3 6 3 9 0s6 3 9 0M3 18c3-3 6 3 9 0s6 3 9 0"/>',
    family: '<circle cx="8" cy="8" r="3"/><circle cx="17" cy="9" r="2.5"/><path d="M2.5 21v-3a5.5 5.5 0 0 1 11 0v3M13 21v-3a4 4 0 0 1 8 0v3"/>',
  };
  return `<svg viewBox="0 0 24 24" aria-hidden="true">${paths[type]}</svg>`;
}

function trailMiniMapUrl(trail) {
  const latitude = Number(trail.start_lat);
  const longitude = Number(trail.start_lon);
  const latitudeSpan = 0.035;
  const longitudeSpan = 0.045;
  const bbox = [
    longitude - longitudeSpan,
    latitude - latitudeSpan,
    longitude + longitudeSpan,
    latitude + latitudeSpan,
  ].join(",");
  return "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export"
    + `?bbox=${encodeURIComponent(bbox)}&bboxSR=4326&imageSR=4326&size=640,320&format=jpg&f=image`;
}

function renderTrails(trails) {
  state.trails = trails;
  state.trailContext = trails.slice(0, 10);
  updateMap(trails, true);
  elements.results.replaceChildren();
  elements.resultCount.textContent = trails.length ? `${trails.length} trails` : "";
  if (!trails.length) {
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.textContent = "No matching trails yet. Try fewer filters or a broader query.";
    elements.results.append(empty);
    return;
  }

  trails.forEach((trail) => {
    const card = document.createElement("article");
    card.className = `trail-card terrain-${trailTheme(trail)}`;
    card.dataset.trailSlug = trail.slug;
    card.innerHTML = `
      <div class="trail-map-preview" role="button" tabindex="0" aria-label="Show this trail on the main map">
        <span class="mini-map-pin" aria-hidden="true"></span>
        <span class="trail-state"></span>
      </div>
      <div class="trail-card-body">
        <div class="trail-kicker">
          <span class="score">${trail.similarity_score == null ? "Trail match" : `${Math.round(trail.similarity_score * 100)}% match`}</span>
          <span class="trail-distance">${trail.miles ?? "?"} mi</span>
        </div>
        <h3></h3>
        <p class="forest"></p>
        <div class="trail-badges"></div>
        <div class="trail-meta guide-meta">
          <div><span>Distance</span><strong>${trail.miles ?? "Unknown"} mi</strong></div>
          <div><span>Estimated time</span><strong>${estimatedHikingTime(trail.miles)}</strong></div>
          <div><span>Grade</span><strong></strong></div>
          <div><span>Surface</span><strong></strong></div>
        </div>
        <button class="weather-button" type="button">Check current weather</button>
      </div>
    `;
    card.querySelector("h3").textContent = trail.name;
    card.querySelector(".forest").textContent = trail.forest_name || "Forest not specified";
    card.querySelector(".trail-state").textContent = trail.state_names || "USA";
    const preview = card.querySelector(".trail-map-preview");
    if (Number.isFinite(Number(trail.start_lat)) && Number.isFinite(Number(trail.start_lon))) {
      preview.style.backgroundImage = `linear-gradient(180deg, transparent 45%, rgba(9, 28, 20, .55)), url("${trailMiniMapUrl(trail)}")`;
    } else {
      preview.classList.add("map-preview-unavailable");
    }
    const showOnMap = () => {
      if (!state.map) return;
      state.map.setView([trail.start_lat, trail.start_lon], 11, { animate: true });
      elements.map.scrollIntoView({ behavior: "smooth", block: "center" });
      const marker = state.markerLayer.getLayers().find(
        (item) => item.options?.title === trail.name
      );
      marker?.openPopup();
    };
    preview.addEventListener("click", showOnMap);
    preview.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") showOnMap();
    });
    const badges = card.querySelector(".trail-badges");
    trailBadges(trail).forEach((badge) => {
      const item = document.createElement("span");
      item.innerHTML = `${badgeIcon(badge.icon)}<span></span>`;
      item.querySelector("span").textContent = badge.label;
      if (badge.label === "Family-friendly") {
        item.title = "Estimated from distance, grade, and non-motorized use";
      }
      badges.append(item);
    });
    const values = card.querySelectorAll(".trail-meta strong");
    values[2].textContent = trail.grade || "Unknown";
    values[3].textContent = trail.surfaces || "Unknown";
    card.querySelector("button").addEventListener("click", () => checkWeather(trail, card));
    elements.results.append(card);
  });
}

async function checkWeather(trail, card) {
  const button = card.querySelector(".weather-button");
  showError("");
  button.disabled = true;
  button.textContent = "Checking...";
  try {
    const payload = await request(`/api/weather/${encodeURIComponent(trail.slug)}`, { method: "POST" });
    const weather = payload.weather;
    const box = document.createElement("div");
    box.className = "weather";
    box.innerHTML = `<strong>Current conditions</strong><br>${weather.temperature_c}°C · ${weather.precipitation_mm} mm precipitation · ${weather.wind_kmh} km/h wind`;
    card.querySelector(".weather")?.remove();
    card.append(box);
  } catch (error) {
    showError(error.message);
  } finally {
    button.disabled = false;
    button.textContent = "Refresh weather";
  }
}

async function searchFromPrompt(prompt) {
  setBusy(true, "Searching trails...");
  showError("");
  try {
    const payload = await request("/api/search", {
      method: "POST",
      body: JSON.stringify({ query: prompt, ...filters() }),
    });
    renderTrails(payload.trails);
    return payload.trails;
  } catch (error) {
    showError(error.message);
    throw error;
  } finally {
    setBusy(false);
  }
}

async function sendMessage(prompt) {
  showError("");
  addMessage("user", prompt);
  elements.input.value = "";
  elements.executionLog.replaceChildren();
  elements.executionLog.hidden = false;
  state.activeToolEvent = null;
  addExecutionEvent("Request sent", "active");
  setBusy(true);
  try {
    const payload = await readChatStream({
      messages: state.messages.slice(-20),
      filters: filters(),
      trail_context: state.trailContext.length
        ? state.trailContext
        : state.trails.slice(0, 10),
    }, handleExecutionEvent);
    if (payload.guardrail_blocked) {
      state.messages.pop();
      addMessage("assistant", payload.message, false);
    } else {
      if (payload.trails.length) renderTrails(payload.trails);
      addMessage("assistant", payload.message);
    }
  } catch (error) {
    showError(error.message);
    if (state.activeToolEvent) {
      state.activeToolEvent.className = "execution-event error";
      state.activeToolEvent = null;
    }
    addExecutionEvent(`Execution stopped: ${error.message}`, "error");
  } finally {
    setBusy(false);
  }
}

async function loadFilterOptions() {
  try {
    const options = await request("/api/filters");
    for (const [element, values] of [
      [elements.state, options.state_names],
      [elements.surface, options.surfaces],
    ]) {
      values.forEach((value) => element.add(new Option(value, value)));
    }
  } catch (error) {
    showError(`Could not load search filters: ${error.message}`);
  }
}

elements.form.addEventListener("submit", (event) => {
  event.preventDefault();
  const prompt = elements.input.value.trim();
  if (prompt) sendMessage(prompt);
});

elements.input.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  if (elements.input.disabled || !elements.input.value.trim()) return;
  elements.form.requestSubmit();
});

document.querySelectorAll(".prompt-chip").forEach((button) => {
  button.addEventListener("click", () => {
    elements.state.value = button.dataset.state || "";
    elements.maxMiles.value = button.dataset.maxMiles || "";
    updateFilterCount();
    sendMessage(button.dataset.prompt);
  });
});

document.querySelector("#search-button").addEventListener("click", () => {
  const prompt = elements.input.value.trim() || "Scenic hiking trails that match my selected filters";
  searchFromPrompt(prompt).then((trails) => {
    if (!state.messages.length && trails.length) {
      addMessage("assistant", `I found ${trails.length} trail${trails.length === 1 ? "" : "s"}. Ask me to compare them or check current weather.`);
    }
  }).catch(() => {});
});

document.querySelector("#clear-filters").addEventListener("click", () => {
  [elements.state, elements.minMiles, elements.maxMiles, elements.maxGrade, elements.surface, elements.motorized].forEach((item) => item.value = "");
  elements.topK.value = "3";
  updateFilterCount();
});

[
  elements.state,
  elements.minMiles,
  elements.maxMiles,
  elements.maxGrade,
  elements.surface,
  elements.motorized,
  elements.topK,
].forEach((element) => element.addEventListener("change", updateFilterCount));

document.querySelector("#reset-button").addEventListener("click", () => {
  state.messages = [];
  state.trails = [];
  state.trailContext = [];
  elements.messages.replaceChildren();
  elements.executionLog.replaceChildren();
  elements.executionLog.hidden = true;
  state.activeToolEvent = null;
  elements.results.replaceChildren();
  elements.resultCount.textContent = "";
  updateMap(state.allLocations, false);
  showError("");
  elements.input.focus();
});

loadFilterOptions();
loadTrailLocations();
updateFilterCount();
addMessage("assistant", "Welcome to RidgeLine. Tell me what kind of American hike you are looking for, and I’ll search trails, apply your filters, and check current weather.");
