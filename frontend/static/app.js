const state = {
  messages: [],
  trails: [],
};

const elements = {
  messages: document.querySelector("#messages"),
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
    return key !== "top_k" || value !== 5;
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

function addMessage(role, content) {
  state.messages.push({ role, content });
  const bubble = document.createElement("div");
  bubble.className = `message ${role}`;
  bubble.textContent = content;
  elements.messages.append(bubble);
  elements.messages.scrollTop = elements.messages.scrollHeight;
}

function renderTrails(trails) {
  state.trails = trails;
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
    card.className = "trail-card";
    card.innerHTML = `
      <span class="score">${trail.similarity_score == null ? "Trail match" : `${Math.round(trail.similarity_score * 100)}% semantic match`}</span>
      <h3></h3>
      <p class="forest"></p>
      <div class="trail-meta">
        <div><span>Length</span><strong>${trail.miles ?? "Unknown"} mi</strong></div>
        <div><span>Location</span><strong></strong></div>
        <div><span>Grade</span><strong></strong></div>
        <div><span>Surface</span><strong></strong></div>
        <div><span>Motorized</span><strong>${trail.motorized === "Y" ? "Allowed" : "No"}</strong></div>
      </div>
      <button class="weather-button" type="button">Check current weather</button>
    `;
    card.querySelector("h3").textContent = trail.name;
    card.querySelector(".forest").textContent = trail.forest_name || "Forest not specified";
    const values = card.querySelectorAll(".trail-meta strong");
    values[1].textContent = trail.states;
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
  setBusy(true);
  try {
    const payload = await request("/api/chat", {
      method: "POST",
      body: JSON.stringify({
        messages: state.messages.slice(-20),
        filters: filters(),
        trail_context: state.trails.slice(0, 10),
      }),
    });
    if (payload.trails.length) renderTrails(payload.trails);
    addMessage("assistant", payload.message);
    elements.status.textContent = payload.tools_used.length ? `Used: ${payload.tools_used.join(", ")}` : "Answered";
  } catch (error) {
    showError(error.message);
  } finally {
    setBusy(false);
  }
}

async function loadFilterOptions() {
  try {
    const options = await request("/api/filters");
    for (const [element, values] of [
      [elements.state, options.states],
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
  elements.topK.value = "5";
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
  elements.messages.replaceChildren();
  elements.results.replaceChildren();
  elements.resultCount.textContent = "";
  showError("");
  elements.input.focus();
});

loadFilterOptions();
updateFilterCount();
addMessage("assistant", "Welcome to RidgeLine. Tell me what kind of American hike you are looking for, and I’ll search trails, apply your filters, and check current weather.");
