"use strict";

const $ = (id) => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";
const API_VERSION = 2;
const COLORS = { query: "#4875c7", response: "#13947c", backtrack: "#ba7b32" };
const NAMES = {
  flooding: "Flooding", informed_flooding: "Flooding informado",
  random_walk: "Random walk", informed_random_walk: "Random walk informado",
};
let session = sessionStorage.getItem("p2p-session");
if (!session) {
  session = crypto.randomUUID().replaceAll("-", "");
  sessionStorage.setItem("p2p-session", session);
}
const state = {
  scenarios: [], network: null, selected: null, positions: {}, peers: new Map(), edges: [],
  loading: true, active: false, playing: false, frame: null, lastTime: null,
  batches: [], index: 0, batch: null, particles: [], progress: 0,
  involved: new Set(), foundNode: null, currentNode: null,
  counts: { query: 0, response: 0, backtrack: 0 },
  result: null, updatedNetwork: null, currentSearch: null, lastSearch: null, history: [],
};

function svg(tag, attributes = {}, text = null) {
  const item = document.createElementNS(NS, tag);
  for (const [key, value] of Object.entries(attributes)) item.setAttribute(key, value);
  if (text !== null) item.textContent = text;
  return item;
}

async function api(path, data) {
  const response = await fetch(path, data ? {
    method: "POST", headers: { "Content-Type": "application/json", "X-P2P-Session": session },
    body: JSON.stringify(data),
  } : {});
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || "Não foi possível executar a operação.");
  return body;
}

function showError(error) {
  $("error").textContent = error.message;
  $("error").hidden = false;
}
function status(text, type = "") {
  $("status").textContent = text;
  $("status").className = `status ${type}`;
}
function updateButtons() {
  const blocked = state.loading || state.active;
  $("configuration").disabled = blocked || !state.network;
  $("search").disabled = blocked || !state.network;
  $("clear-cache").disabled = blocked || !state.network;
  $("repeat").disabled = blocked || !state.lastSearch;
  $("pause").disabled = !state.active;
  $("pause").textContent = state.playing ? "Pausar" : "Continuar";
  $("step").disabled = !state.active || state.playing;
  $("finish").disabled = !state.active;
}
function options(id, values, selected) {
  $(id).replaceChildren(...values.map((value) => new Option(value.label ?? value, value.value ?? value)));
  if (selected && [...$(id).options].some((item) => item.value === selected)) $(id).value = selected;
}

function stopFrame() {
  cancelAnimationFrame(state.frame);
  state.lastTime = null;
}
function resetVisual() {
  stopFrame();
  Object.assign(state, {
    active: false, playing: false, batches: [], index: 0, batch: null, progress: 0,
    involved: new Set(), foundNode: null, currentNode: null, result: null,
    counts: { query: 0, response: 0, backtrack: 0 },
  });
  clearParticles();
  updateMetrics();
  $("owner").textContent = "—";
  $("cache-hit").textContent = "—";
  $("timeline-fill").style.width = "0%";
  $("event-progress").textContent = "Nenhuma busca iniciada";
  $("event-log").replaceChildren();
  paintGraph();
}

async function loadScenario() {
  state.loading = true;
  updateButtons();
  $("error").hidden = true;
  try {
    state.network = await api("/api/rede", { scenario: $("scenario").value });
    state.lastSearch = null;
    resetVisual();
    options("origin", state.network.nodes.map((node) => node.id), "n1");
    options("resource", [...new Set(state.network.nodes.flatMap((node) => node.resources))].sort(), "r5");
    state.selected = $("origin").value;
    const scenario = state.scenarios.find((item) => item.id === $("scenario").value);
    $("scenario-description").textContent = scenario.description;
    $("network-title").textContent = scenario.name;
    $("network-description").textContent = `${state.network.nodes.length} peers · ${state.network.edges.length} conexões`;
    $("result-description").textContent = "Escolha uma origem, um recurso e execute a busca. Os nós permanecem fixos enquanto as mensagens percorrem a rede.";
    buildGraph();
    renderInspector();
    status("Pronto");
  } catch (error) {
    state.network = null;
    showError(error);
    status("Erro ao carregar", "failure");
  } finally {
    state.loading = false;
    updateButtons();
  }
}

// O SVG é criado apenas na troca de topologia. Durante a busca, só mudam
// classes de estado e coordenadas dos pequenos marcadores de mensagens.
function buildGraph() {
  state.peers.clear();
  state.edges = [];
  const nodes = state.network.nodes;
  const scenario = state.scenarios.find((item) => item.id === $("scenario").value);
  state.positions = {};
  if (scenario.layout === "grid") {
    nodes.forEach((node, index) => {
      state.positions[node.id] = { x: 100 + (index % 4) * 185, y: 90 + Math.floor(index / 4) * 180 };
    });
  } else if (scenario.layout === "clusters") {
    // Dois grupos, com os hubs mais próximos do centro e os peers ao redor.
    const positions = {
      n1: [225, 280], n2: [140, 85], n3: [70, 220], n4: [120, 425],
      n5: [285, 455], n6: [320, 105], n7: [535, 280], n8: [450, 85],
      n9: [640, 125], n10: [690, 330], n11: [600, 465], n12: [430, 440],
    };
    for (const [id, [x, y]] of Object.entries(positions)) state.positions[id] = { x, y };
  } else {
    nodes.forEach((node, index) => {
      const angle = -Math.PI / 2 + index * 2 * Math.PI / nodes.length;
      state.positions[node.id] = { x: 380 + 264 * Math.cos(angle), y: 280 + 200 * Math.sin(angle) };
    });
  }
  const connections = svg("g");
  const peers = svg("g");
  const particles = svg("g", { id: "particles", "pointer-events": "none" });
  for (const [source, target] of state.network.edges) {
    const a = state.positions[source];
    const b = state.positions[target];
    const element = svg("line", { x1: a.x, y1: a.y, x2: b.x, y2: b.y, class: "edge" });
    connections.append(element);
    state.edges.push({ source, target, element });
  }
  for (const node of nodes) {
    const point = state.positions[node.id];
    const element = svg("g", { transform: `translate(${point.x} ${point.y})`,
      role: "button", tabindex: "0", class: "peer",
      "aria-label": `${node.id}; recursos ${node.resources.join(", ")}; selecionar nó` });
    element.append(svg("circle", { r: 38, class: "resource-ring" }));
    element.append(svg("circle", { r: 30, class: "node-circle" }));
    element.append(svg("text", { class: "node-id", y: 1 }, node.id));
    element.append(svg("text", { class: "node-resources", y: 54 }, node.resources.join(", ")));
    element.append(svg("text", { class: "origin-label", y: -46 }, "ORIGEM"));
    element.addEventListener("click", () => selectNode(node.id));
    element.addEventListener("keydown", (event) => {
      if (["Enter", " "].includes(event.key)) { event.preventDefault(); selectNode(node.id); }
    });
    state.peers.set(node.id, element);
    peers.append(element);
  }
  $("graph").replaceChildren(connections, particles, peers);
  paintGraph();
}

function sameEdge(edge, source, target) {
  return (edge.source === source && edge.target === target) || (edge.source === target && edge.target === source);
}
function paintGraph() {
  if (!state.network) return;
  for (const node of state.network.nodes) {
    const element = state.peers.get(node.id);
    if (!element) continue;
    const classes = ["peer"];
    if (node.id === $("origin").value) classes.push("origin");
    if (node.id === state.selected) classes.push("selected");
    if (state.involved.has(node.id)) classes.push("involved");
    if (node.id === state.foundNode) classes.push("found");
    if (node.id === state.currentNode && state.active) classes.push("current");
    if (node.resources.includes($("resource").value)) classes.push("has-resource");
    element.setAttribute("class", classes.join(" "));
    element.setAttribute("aria-pressed", String(node.id === state.selected));
  }
  for (const edge of state.edges) {
    let className = "edge";
    const message = state.batch?.find((event) => event.source && sameEdge(edge, event.source, event.target));
    if (message) className += ` ${message.type}`;
    else if (!state.active && state.result?.found) {
      const path = state.result.path;
      if (path.some((node, index) => index && sameEdge(edge, path[index - 1], node))) className += " route";
    }
    edge.element.setAttribute("class", className);
  }
}
function selectNode(id) {
  if (state.loading) return;
  state.selected = id;
  if (!state.active) {
    $("origin").value = id;
    resetVisual();
    status("Pronto");
    $("result-description").textContent = `A próxima busca começará em ${id}.`;
  }
  paintGraph();
  renderInspector();
}
function renderInspector() {
  const node = state.network?.nodes.find((item) => item.id === state.selected);
  if (!node) return;
  $("inspector-title").textContent = node.id;
  const neighbors = state.network.edges.flatMap(([a, b]) => a === node.id ? [b] : b === node.id ? [a] : []);
  $("node-neighbors").textContent = `Vizinhos: ${neighbors.join(", ")}`;
  $("local-resources").replaceChildren(...node.resources.map((resource) => {
    const item = document.createElement("span");
    item.className = `chip ${resource === $("resource").value ? "target" : ""}`;
    item.textContent = resource;
    return item;
  }));
  $("node-cache").replaceChildren(...Object.entries(node.cache).map(([resource, owner]) => {
    const row = document.createElement("div"); row.className = "cache-row";
    const a = document.createElement("span"); a.textContent = resource;
    const b = document.createElement("span"); b.textContent = `em ${owner}`;
    row.append(a, b); return row;
  }));
}

function updateMetrics() {
  const counts = state.counts;
  $("messages").textContent = counts.query + counts.response + counts.backtrack;
  $("involved").textContent = state.involved.size;
  $("query-count").textContent = counts.query;
  $("response-count").textContent = counts.response;
  $("backtrack-count").textContent = counts.backtrack;
}
function groupEvents(events) {
  const groups = [];
  for (const event of events) {
    if (!groups.length || groups.at(-1)[0].round !== event.round) groups.push([]);
    groups.at(-1).push(event);
  }
  return groups;
}
async function search(parameters = null) {
  if (state.loading || state.active || !$("search-form").reportValidity()) return;
  const payload = parameters || {
    scenario: $("scenario").value, node: $("origin").value, resource: $("resource").value,
    algorithm: $("algorithm").value, ttl: Number($("ttl").value),
    seed: $("seed").value === "" ? null : Number($("seed").value),
    backtracking: $("backtracking").checked,
  };
  $("origin").value = payload.node; $("resource").value = payload.resource;
  $("algorithm").value = payload.algorithm; $("ttl").value = payload.ttl;
  $("seed").value = payload.seed ?? ""; $("backtracking").checked = payload.backtracking;
  updateDescriptions();
  state.selected = payload.node;
  resetVisual(); state.loading = true; updateButtons(); $("error").hidden = true;
  try {
    const data = await api("/api/buscar", payload);
    if (data.api_version !== API_VERSION) {
      throw new Error("O servidor Python está desatualizado. Encerre o processo anterior com Ctrl+C, execute make visual e recarregue a página.");
    }
    state.result = data.result; state.updatedNetwork = data.network;
    state.batches = groupEvents(data.result.events);
    state.currentSearch = { ...payload }; state.lastSearch = { ...payload };
    state.active = true; state.playing = true;
    state.involved = new Set([payload.node]); state.currentNode = payload.node;
    status("Em execução", "running");
    $("result-description").textContent = "Acompanhe as mensagens. Consultas da mesma camada são exibidas juntas. Retornos de backtracking aparecem em âmbar.";
    updateMetrics(); renderInspector(); beginBatch(); scheduleFrame();
  } catch (error) { showError(error); status("Falha na busca", "failure"); }
  finally { state.loading = false; updateButtons(); }
}

function clearParticles() {
  $("particles")?.replaceChildren(); state.particles = [];
}
function beginBatch() {
  if (state.index >= state.batches.length) { finishSearch(); return; }
  state.batch = state.batches[state.index]; state.progress = 0;
  clearParticles();
  for (const event of state.batch) {
    if (!event.source) continue;
    const a = state.positions[event.source]; const b = state.positions[event.target];
    const length = Math.hypot(b.x - a.x, b.y - a.y);
    const ux = (b.x - a.x) / length, uy = (b.y - a.y) / length;
    const dot = svg("circle", { r: 5, fill: COLORS[event.type], stroke: "white", "stroke-width": 2 });
    $("particles").append(dot);
    state.particles.push({ dot, a: { x: a.x + ux * 34, y: a.y + uy * 34 },
      b: { x: b.x - ux * 34, y: b.y - uy * 34 } });
  }
  paintGraph(); drawParticles();
}
function drawParticles() {
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const progress = reduced ? 1 : state.progress;
  for (const { dot, a, b } of state.particles) {
    dot.setAttribute("cx", a.x + (b.x - a.x) * progress);
    dot.setAttribute("cy", a.y + (b.y - a.y) * progress);
  }
  $("timeline-fill").style.width = `${100 * (state.index + state.progress) / Math.max(state.batches.length, 1)}%`;
}
function scheduleFrame() {
  stopFrame();
  if (state.active && state.playing) state.frame = requestAnimationFrame(tick);
}
function tick(time) {
  if (!state.active || !state.playing) return;
  const delta = state.lastTime === null ? 0 : Math.min(time - state.lastTime, 100);
  state.lastTime = time;
  const duration = Number($("speed").value) * (state.particles.length ? 1 : 0.45);
  state.progress = Math.min(1, state.progress + delta / duration);
  drawParticles();
  if (state.progress >= 1) { completeBatch(); if (state.active) beginBatch(); }
  if (state.active && state.playing) state.frame = requestAnimationFrame(tick);
}
function describe(event) {
  if (event.type === "visit") return `${event.node} consulta seus recursos${state.currentSearch.algorithm.startsWith("informed_") ? " e o cache" : ""}.`;
  if (event.type === "query") return `${event.source} → ${event.target}: consulta, TTL ${event.ttl}${event.shorter_path ? " (caminho mais curto; reexplorar)" : event.duplicate ? " (duplicada)" : ""}.`;
  if (event.type === "response") return `${event.source} → ${event.target}: recurso em ${event.owner}.`;
  if (event.type === "backtrack") return `${event.source} → ${event.target}: ${event.reason}${event.ttl !== undefined ? `; TTL disponível neste nó: ${event.ttl}` : ""}.`;
  return event.cache_hit ? `${event.node} conhece a localização pelo cache: ${event.owner}.` : `${event.node} possui o recurso.`;
}
function completeBatch() {
  const fragment = document.createDocumentFragment();
  for (const event of state.batch) {
    if (event.source) {
      state.counts[event.type] += 1;
      state.involved.add(event.source); state.involved.add(event.target);
      state.currentNode = event.target;
    } else if (event.type === "visit") state.currentNode = event.node;
    else if (event.type === "found") {
      state.foundNode = event.node;
      $("cache-hit").textContent = event.cache_hit ? "Sim" : "Não";
    }
    const item = document.createElement("li"); item.className = event.type;
    item.textContent = describe(event); fragment.append(item);
  }
  $("event-log").append(fragment);
  if ($("event-log").closest("details").open) $("event-log").scrollTop = $("event-log").scrollHeight;
  state.index += 1; state.batch = null;
  clearParticles(); updateMetrics(); paintGraph();
  $("event-progress").textContent = `Etapa ${state.index} de ${state.batches.length}`;
}
function finishSearch() {
  stopFrame(); state.active = false; state.playing = false; state.batch = null;
  clearParticles(); state.network = state.updatedNetwork;
  const result = state.result;
  state.counts = { query: result.query_messages, response: result.response_messages, backtrack: result.backtrack_messages };
  updateMetrics();
  $("cache-hit").textContent = result.cache_hit ? "Sim" : "Não";
  $("owner").textContent = result.owner || "—";
  $("timeline-fill").style.width = "100%";
  status(result.found ? "Encontrado" : "Não encontrado", result.found ? "success" : "failure");
  $("result-description").textContent = result.found
    ? `${result.resource} está em ${result.owner}.${result.cache_hit ? " Localização obtida pelo cache." : ""} ${result.messages} mensagens no total: ${result.query_messages} consultas, ${result.response_messages} respostas e ${result.backtrack_messages} retornos.`
    : (result.backtracking
      ? `Recurso não encontrado após esgotar todos os ramos permitidos pelo TTL ${result.ttl}. A busca voltou à origem sem novas alternativas. Recursos fora desse alcance não foram consultados.`
      : `Recurso não encontrado dentro do TTL ${result.ttl}. A busca sem backtracking foi encerrada.`);
  $("event-progress").textContent = `${state.batches.length} etapas concluídas`;
  state.history.unshift({ ...state.currentSearch, result }); state.history = state.history.slice(0, 10);
  renderHistory(); paintGraph(); renderInspector(); updateButtons();
}
function renderHistory() {
  $("history-body").replaceChildren(...state.history.map((entry) => {
    const row = document.createElement("tr");
    const scenario = state.scenarios.find((item) => item.id === entry.scenario);
    const values = [scenario.name, NAMES[entry.algorithm], `${entry.node} / ${entry.resource}`,
      entry.ttl, entry.result.found ? "Encontrado" : "Não encontrado", entry.result.messages,
      entry.result.backtrack_messages, entry.result.nodes_involved, entry.result.cache_hit ? "Sim" : "Não"];
    for (const value of values) { const cell = document.createElement("td"); cell.textContent = value; row.append(cell); }
    return row;
  }));
}
async function clearCache() {
  if (state.loading || state.active) return;
  state.loading = true; updateButtons(); $("error").hidden = true;
  try {
    state.network = await api("/api/limpar", { scenario: $("scenario").value });
    resetVisual(); renderInspector();
    $("result-description").textContent = "Cache aprendido removido. Cada nó conhece apenas seus próprios recursos. Você pode executar a busca novamente.";
    status("Cache limpo");
  } catch (error) { showError(error); }
  finally { state.loading = false; updateButtons(); }
}
function updateDescriptions() {
  const algorithm = $("algorithm").value;
  const walk = algorithm.includes("random_walk");
  $("random-settings").hidden = !walk;
  $("seed").disabled = !walk;
  $("algorithm-description").textContent = walk
    ? `Escolhe um vizinho por vez.${algorithm.startsWith("informed_") ? " Também consulta o cache." : ""}`
    : `Explora os vizinhos por camadas.${algorithm.startsWith("informed_") ? " Também consulta o cache." : ""}`;
  $("backtracking-description").textContent = !$("backtracking").checked
    ? (walk ? "Passeio clássico: pode revisitar nós e para sem retorno ao esgotar o TTL." : "Sem mensagens de retorno quando a busca não encontra o recurso.")
    : (walk
      ? "Volta e tenta os vizinhos restantes até encontrar ou esgotar os ramos. TTL limita a profundidade de cada caminho, não o total de tentativas."
      : "Quando a busca falha, os ramos devolvem a informação de falha pela árvore de descoberta.");
}

$("scenario").addEventListener("change", loadScenario);
$("origin").addEventListener("change", () => selectNode($("origin").value));
$("resource").addEventListener("change", () => { resetVisual(); status("Pronto"); renderInspector(); });
for (const id of ["algorithm", "backtracking", "ttl", "seed"]) {
  $(id).addEventListener("change", () => {
    updateDescriptions(); resetVisual(); status("Pronto");
    $("result-description").textContent = "Configuração atualizada. Execute uma busca para acompanhar o novo resultado.";
  });
}
$("search-form").addEventListener("submit", (event) => { event.preventDefault(); search(); });
$("repeat").addEventListener("click", () => search({ ...state.lastSearch }));
$("clear-cache").addEventListener("click", clearCache);
$("pause").addEventListener("click", () => {
  state.playing = !state.playing;
  if (state.playing) { status("Em execução", "running"); scheduleFrame(); }
  else { stopFrame(); status("Pausado"); }
  updateButtons();
});
$("step").addEventListener("click", () => {
  if (!state.active || state.playing) return;
  completeBatch();
  if (state.index >= state.batches.length) finishSearch(); else beginBatch();
});
$("finish").addEventListener("click", () => {
  stopFrame(); state.playing = false;
  while (state.index < state.batches.length) { if (!state.batch) beginBatch(); completeBatch(); }
  finishSearch();
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden && state.active && state.playing) {
    state.playing = false; stopFrame(); status("Pausado"); updateButtons();
  }
});
async function initialize() {
  updateDescriptions();
  try {
    const data = await api("/api/cenarios");
    if (data.api_version !== API_VERSION) {
      throw new Error("O servidor Python está desatualizado. Encerre-o com Ctrl+C, execute make visual e recarregue a página.");
    }
    state.scenarios = data.scenarios;
    options("scenario", data.scenarios.map((item) => ({ label: item.name, value: item.id })));
    await loadScenario();
  } catch (error) {
    showError(new Error(`Inicie o servidor com “make visual” e abra http://127.0.0.1:8000. ${error.message}`));
    status("Sem conexão", "failure"); state.loading = false; updateButtons();
  }
}
initialize();
