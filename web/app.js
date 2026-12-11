/* No remote assets, API keys, or build tool. Live and replay consume the same frames. */
"use strict";
const $ = (id) => document.getElementById(id);
const sensors = ["temperature", "vibration", "pressure"];
const colors = ["#76e3bb", "#7cb9ec", "#b5a0ed"];
const number = (value) => Number(value).toLocaleString("en-US");
const clock = (timestamp) => new Date(timestamp * 1000).toLocaleTimeString("en-GB");
const charts = {};
const state = {
  mode: "live", socket: null, reconnect: null, replayTimer: null,
  attempts: 0, connected: false, running: true, sample: null, samplePromise: null, frame: 0,
  replayPaused: false, generation: 0, lastMessage: Date.now(), outageSince: Date.now(),
  autoReplay: false, wasRunning: null, lastOnline: null, destroyed: false,
};

function activity(message) {
  const li = document.createElement("li");
  const time = document.createElement("time");
  time.textContent = clock(Date.now() / 1000);
  const text = document.createElement("span");
  text.textContent = message;
  li.append(time, text);
  $("activity").prepend(li);
  while ($("activity").children.length > 5) $("activity").lastChild.remove();
}
function status(text, style) {
  $("connection").textContent = text;
  $("connection").className = `status ${style}`;
}
function notice(message = "") {
  $("notice").hidden = !message;
  $("notice").textContent = message;
}
function buildCharts() {
  if (!window.Chart) {
    notice("Chart.js is missing. Restore web/vendor/chart.umd.min.js; metrics and replay still work.");
    return;
  }
  Chart.defaults.color = "#81979e";
  Chart.defaults.font.family = "'Segoe UI', sans-serif";
  sensors.forEach((sensor, i) => {
    charts[sensor] = new Chart($(`${sensor}-chart`), {
      type: "line",
      data: { labels: [], datasets: [{
        data: [], borderColor: colors[i], backgroundColor: `${colors[i]}12`,
        borderWidth: 1.8, fill: true, tension: 0.35, pointRadius: 0,
        pointHitRadius: 12, spanGaps: false,
      }] },
      options: {
        responsive: true, maintainAspectRatio: false, animation: false,
        plugins: { legend: { display: false }, tooltip: { displayColors: false } },
        interaction: { intersect: false, mode: "index" },
        scales: {
          x: { grid: { display: false }, border: { display: false },
            ticks: { maxTicksLimit: 4, maxRotation: 0, font: { size: 8 } } },
          y: { grid: { color: "#29373b", drawTicks: false }, border: { display: false },
            ticks: { maxTicksLimit: 4, padding: 8, font: { size: 8 } } },
        },
      },
    });
  });
}
function clearCharts() {
  Object.values(charts).forEach((chart) => {
    chart.data.labels = [];
    chart.data.datasets[0].data = [];
    chart.update("none");
  });
  state.wasRunning = null;
  state.lastOnline = null;
}
function controls() {
  const replay = state.mode === "replay";
  $("apply").disabled = replay || !state.connected;
  $("device-count").disabled = replay || !state.connected;
  $("toggle").disabled = replay ? !state.sample : !state.connected;
  $("toggle").textContent = replay
    ? (state.replayPaused ? "Play replay" : "Pause replay")
    : (state.running ? "Stop stream" : "Start stream");
  $("mode").value = state.mode;
  $("source-note").textContent = replay
    ? "Recorded synthetic sample · 60 s loop" : "1 second cadence · per-browser session";
}
function render(frame) {
  if (state.wasRunning === null) $("device-count").value = frame.configured;
  $("online").textContent = number(frame.online);
  $("configured").textContent = `/ ${number(frame.configured)}`;
  $("rate").textContent = number(frame.accepted_per_tick);
  $("accepted").textContent = number(frame.accepted_total);
  $("rejected").textContent = number(frame.rejected_total);
  $("pass-rate").textContent = frame.raw_total
    ? (frame.accepted_total / frame.raw_total * 100).toFixed(1) : "—";
  $("raw-total").textContent = `${number(frame.raw_total)} readings inspected`;
  $("last-update").textContent = `${state.mode === "replay" ? "SAMPLE" : "UPDATED"} ${clock(frame.timestamp)}`;
  for (const [reason, count] of Object.entries(frame.rejected)) {
    $(`${reason}-count`).textContent = number(count);
    $(`${reason}-bar`).style.width = `${frame.rejected_total ? count / frame.rejected_total * 100 : 0}%`;
  }
  sensors.forEach((sensor) => {
    const value = frame.averages[sensor];
    $(`${sensor}-value`).textContent = value === null ? "—" : value.toFixed(1);
    $(`${sensor}-online`).textContent = `${frame.online_by_sensor[sensor]} online`;
    const chart = charts[sensor];
    if (!chart) return;
    chart.data.labels.push(clock(frame.timestamp));
    chart.data.datasets[0].data.push(value);
    if (chart.data.labels.length > 60) {
      chart.data.labels.shift();
      chart.data.datasets[0].data.shift();
    }
    chart.update("none");
  });
  if (state.wasRunning !== frame.running) {
    activity(frame.running ? "Simulator reporting. Quality gates active." : "Simulator stopped. Online devices will age out.");
    state.wasRunning = frame.running;
  }
  if (frame.online === 0 && state.lastOnline > 0) activity("No devices reported within the 5-second window.");
  state.lastOnline = frame.online;
  state.running = frame.running;
  controls();
}
function stopSocket() {
  clearTimeout(state.reconnect);
  state.reconnect = null;
  state.generation += 1;
  if (state.socket) {
    state.socket.onclose = null;
    state.socket.onopen = null;
    state.socket.onmessage = null;
    state.socket.close();
    state.socket = null;
  }
  state.connected = false;
}
function reconnectLater() {
  if (state.destroyed || state.mode !== "live") return;
  clearTimeout(state.reconnect);
  const delay = Math.min(1000 * 2 ** state.attempts++, 15000);
  state.reconnect = setTimeout(connect, delay);
}
function connect() {
  if (state.mode !== "live" || state.destroyed) return;
  const generation = state.generation;
  status(Date.now() - state.outageSince >= 8000 ? "Server asleep · reconnecting" : "Reconnecting", "reconnecting");
  let socket;
  try {
    socket = new WebSocket(`${location.protocol === "https:" ? "wss:" : "ws:"}//${location.host}/ws`);
  } catch {
    reconnectLater();
    return;
  }
  state.socket = socket;
  socket.onopen = () => {
    if (generation !== state.generation) return;
    state.connected = true;
    state.attempts = 0;
    state.lastMessage = Date.now();
    status("Connected", "");
    notice();
    clearCharts();
    activity("WebSocket connected. A new session has started.");
    controls();
  };
  socket.onmessage = (event) => {
    if (generation !== state.generation) return;
    let frame;
    try { frame = JSON.parse(event.data); }
    catch { notice("Received an unreadable server message."); return; }
    state.lastMessage = Date.now();
    if (frame.type === "telemetry") render(frame);
    else if (frame.type === "error") notice(frame.message);
    else if (frame.type === "control") {
      state.running = frame.running;
      $("device-count").value = frame.configured;
      activity(`${frame.action} acknowledged · ${frame.configured} devices configured.`);
      notice();
      controls();
    }
  };
  socket.onerror = () => socket.close();
  socket.onclose = () => {
    if (generation !== state.generation) return;
    if (state.connected) {
      state.outageSince = Date.now();
      activity("Connection lost. Retrying with exponential backoff.");
    }
    state.connected = false;
    status("Reconnecting", "reconnecting");
    $("last-update").textContent = "Disconnected · displayed data is stale";
    controls();
    reconnectLater();
  };
}
async function loadSample() {
  if (state.sample) return state.sample;
  if (!state.samplePromise) {
    state.samplePromise = fetch("./sample.json").then(async (response) => {
      if (!response.ok) throw new Error("Sample fetch failed");
      const sample = await response.json();
      if (sample.schema_version !== 1 || !sample.frames?.length || sample.interval_ms !== 1000) {
        throw new Error("Unsupported sample format");
      }
      state.sample = sample;
      return sample;
    }).catch((error) => {
      state.samplePromise = null;
      throw error;
    });
  }
  return state.samplePromise;
}
async function startReplay(automatic = false) {
  stopSocket();
  clearInterval(state.replayTimer);
  state.mode = "replay";
  state.autoReplay = automatic;
  state.replayPaused = false;
  state.frame = 0;
  clearCharts();
  status(automatic ? "Server asleep · replay" : "Replay · offline sample", "replay");
  notice(automatic
    ? "The live server is unavailable, asleep, or offline. Showing a bundled synthetic recording. Select Live simulation to retry; a free host can take minutes to wake."
    : "Recorded synthetic data, not live traffic. The 60-second loop includes quiet devices and a stopped stream. Counters reset each loop.");
  activity("Replay selected. No backend is needed.");
  controls();
  const generation = state.generation;
  try {
    await loadSample();
    if (generation !== state.generation || state.mode !== "replay") return;
    const advance = () => {
      if (state.replayPaused) return;
      if (state.frame >= state.sample.frames.length) {
        state.frame = 0;
        clearCharts();
        activity("Recorded sample loop restarted. Session counters reset.");
      }
      render(state.sample.frames[state.frame++]);
    };
    advance();
    state.replayTimer = setInterval(advance, state.sample.interval_ms);
    controls();
  } catch {
    if (generation !== state.generation) return;
    notice("Replay could not load. Serve this folder over HTTP, not file://, and check that sample.json exists.");
    status("Replay unavailable", "reconnecting");
  }
}
function startLive() {
  clearInterval(state.replayTimer);
  stopSocket();
  state.mode = "live";
  state.autoReplay = false;
  state.outageSince = Date.now();
  state.attempts = 0;
  notice("Connecting to the live server. If it cannot respond, replay starts after 8 seconds.");
  clearCharts();
  controls();
  connect();
}
function send(payload) {
  if (!state.socket || state.socket.readyState !== WebSocket.OPEN) {
    notice("Not connected. Wait for reconnect or choose recorded replay.");
    return;
  }
  state.socket.send(JSON.stringify(payload));
}
$("apply").addEventListener("click", () => {
  const input = $("device-count");
  if (!input.reportValidity()) return;
  const value = Number(input.value);
  if (!Number.isInteger(value)) { notice("Device count must be a whole number from 1 to 1000."); return; }
  send({ action: "configure", device_count: value });
});
$("toggle").addEventListener("click", () => {
  if (state.mode === "replay") {
    state.replayPaused = !state.replayPaused;
    activity(state.replayPaused ? "Replay paused. Recorded time is frozen." : "Replay resumed.");
    controls();
  } else send({ action: state.running ? "stop" : "start" });
});
$("mode").addEventListener("change", () => {
  if ($("mode").value === "replay") startReplay(); else startLive();
});
const watchdog = setInterval(() => {
  if (state.mode !== "live") return;
  if (state.connected && Date.now() - state.lastMessage > 6000) {
    state.socket.close();
  } else if (!state.connected && Date.now() - state.outageSince >= 8000) {
    startReplay(true);
  }
}, 1000);
window.addEventListener("pagehide", () => {
  state.destroyed = true;
  stopSocket();
  clearInterval(state.replayTimer);
  clearInterval(watchdog);
});
function showIntro() {
  const key = "ltd-intro-seen-v1";
  const modal = $("intro-modal");
  const dismiss = $("intro-dismiss");
  if (!modal || !dismiss || sessionStorage.getItem(key)) return;
  modal.hidden = false;
  document.body.classList.add("intro-open");
  dismiss.focus();
  const close = () => {
    modal.hidden = true;
    document.body.classList.remove("intro-open");
    sessionStorage.setItem(key, "1");
    dismiss.removeEventListener("click", close);
    document.removeEventListener("keydown", onKey);
  };
  const onKey = (event) => { if (event.key === "Escape") close(); };
  dismiss.addEventListener("click", close);
  document.addEventListener("keydown", onKey);
}

buildCharts();
showIntro();
// Preload while the server is reachable: fallback must survive its later loss.
loadSample().catch(() => activity("Recorded fallback could not preload. Select replay to retry."));
if (new URLSearchParams(location.search).get("mode") === "replay" || location.hostname.endsWith(".github.io")) {
  startReplay();
} else startLive();
