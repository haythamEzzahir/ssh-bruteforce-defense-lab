const DEFAULT_API = localStorage.getItem("apiBase") || "http://localhost:8000";
const apiInput = document.getElementById("api-base");
apiInput.value = DEFAULT_API;
apiInput.addEventListener("change", () => {
  localStorage.setItem("apiBase", apiInput.value.replace(/\/$/, ""));
  refresh();
});

function apiBase() {
  return (apiInput.value || DEFAULT_API).replace(/\/$/, "");
}

async function get(path) {
  const res = await fetch(`${apiBase()}${path}`);
  if (!res.ok) throw new Error(`${res.status} ${path}`);
  return res.json();
}

async function loadData() {
  const base = apiBase();
  // Fallback: "mock" loads local sample file for demo without backend.
  if (base === "mock") {
    const sample = await getLocalSample();
    return {
      topIps: sample.topIps || [],
      banned: sample.banned || [],
      recent: sample.recent || [],
      overTime: sample.attemptsOverTime || [],
    };
  }
  const [topIps, banned, recent, overTime] = await Promise.all([
    get("/stats/top-ips"),
    get("/stats/banned"),
    get("/events/recent"),
    get("/stats/attempts-over-time"),
  ]);
  return { topIps, banned, recent, overTime };
}

async function getLocalSample() {
  const res = await fetch("./events.sample.json");
  if (!res.ok) throw new Error("events.sample.json not found");
  return res.json();
}

function rows(html) { return html || '<tr><td colspan="4" class="empty">No data</td></tr>'; }

function renderChart(points) {
  const el = document.getElementById("chart");
  if (!points.length) { el.innerHTML = '<span class="empty">No attempts yet</span>'; return; }
  const max = Math.max(...points.map(p => p.count), 1);
  el.innerHTML = points.slice(-40).map(p => {
    const h = Math.max(4, Math.round((p.count / max) * 140));
    const label = (p.time || "").slice(11, 16);
    return `<div class="bar-wrap" title="${p.time}: ${p.count}">
      <div class="bar" style="height:${h}px"></div>
      <div class="bar-label">${label}</div>
    </div>`;
  }).join("");
}

async function refresh() {
  const status = document.getElementById("status");
  try {
    const { topIps, banned, recent, overTime } = await loadData();

    const hasBan = banned.length > 0;
    const recentFail = recent.some(e => e.type === "failed_login");
    status.className = "status " + (hasBan ? "protected" : (recentFail ? "attack" : "neutral"));
    status.textContent = hasBan ? "PROTECTED - active ban in place" : (recentFail ? "UNDER ATTACK - failed logins detected" : "IDLE - no recent attacks");

    document.querySelector("#top-ips tbody").innerHTML = rows(
      topIps.map(r => `<tr><td>${r.ip}</td><td>${r.count}</td></tr>`).join("")
    );
    document.querySelector("#banned tbody").innerHTML = rows(
      banned.map(r => `<tr><td>${r.ip}</td><td>${r.since || ""}</td></tr>`).join("")
    );
    document.querySelector("#recent tbody").innerHTML = rows(
      recent.map(r => `<tr><td>${r.timestamp || ""}</td><td>${r.type || ""}</td><td>${r.ip || ""}</td><td>${r.username || ""}</td></tr>`).join("")
    );
    renderChart(overTime);
    const mode = apiBase() === "mock" ? " (mock data)" : "";
    document.getElementById("last-update").textContent = "Last update: " + new Date().toLocaleTimeString() + mode;
  } catch (e) {
    status.className = "status neutral";
    status.textContent = "API unreachable - check backend URL/CORS (or set API base to 'mock')";
    document.getElementById("last-update").textContent = "Error: " + e.message;
  }
}

refresh();
setInterval(refresh, 3000);
