const DEFAULT_API = localStorage.getItem("apiBase") || "http://localhost:8000";
const apiInput = document.getElementById("api-base");
const refreshBtn = document.getElementById("refresh-btn");
const statusEl = document.getElementById("status");
const statusTextEl = statusEl.querySelector(".status-text");

apiInput.value = DEFAULT_API;
apiInput.addEventListener("change", () => {
  localStorage.setItem("apiBase", apiInput.value.replace(/\/$/, ""));
  refresh();
});
refreshBtn.addEventListener("click", () => refresh());

function apiBase() {
  return (apiInput.value || DEFAULT_API).replace(/\/$/, "").trim();
}

function esc(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatTimestamp(value) {
  if (!value) return "-";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleString(undefined, {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function shortTime(value) {
  if (!value) return "";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) {
    const s = String(value);
    return s.slice(11, 16) || s.slice(-5);
  }
  return d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}

function eventLabel(type) {
  const map = {
    failed_login: "Failed login",
    successful_login: "Successful login",
    ban: "IP banned",
    unban: "IP unbanned",
    lockout: "Account lockout",
  };
  return map[type] || (type ? String(type).replace(/_/g, " ") : "Unknown");
}

function badgeClass(type) {
  const map = {
    failed_login: "badge-failed",
    ban: "badge-ban",
    unban: "badge-unban",
    successful_login: "badge-success",
    lockout: "badge-lockout",
  };
  return map[type] || "badge-default";
}

function setStatus(state, text) {
  statusEl.className = `status-pill ${state}`;
  statusTextEl.textContent = text;
}

async function get(path) {
  const res = await fetch(`${apiBase()}${path}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Request failed (${res.status})`);
  return res.json();
}

async function getLocalSample() {
  const res = await fetch("./events.sample.json", { cache: "no-store" });
  if (!res.ok) throw new Error("Sample data file not found");
  return res.json();
}

async function loadData() {
  const base = apiBase();
  if (base === "mock") {
    const sample = await getLocalSample();
    return {
      topIps: Array.isArray(sample.topIps) ? sample.topIps : [],
      banned: Array.isArray(sample.banned) ? sample.banned : [],
      recent: Array.isArray(sample.recent) ? sample.recent : [],
      overTime: Array.isArray(sample.attemptsOverTime) ? sample.attemptsOverTime : [],
      source: "Mock data (events.sample.json)",
    };
  }
  const [topIps, banned, recent, overTime] = await Promise.all([
    get("/stats/top-ips"),
    get("/stats/banned"),
    get("/events/recent"),
    get("/stats/attempts-over-time"),
  ]);
  return {
    topIps: Array.isArray(topIps) ? topIps : [],
    banned: Array.isArray(banned) ? banned : [],
    recent: Array.isArray(recent) ? recent : [],
    overTime: Array.isArray(overTime) ? overTime : [],
    source: base,
  };
}

function renderEmptyRow(colspan, message) {
  return `<tr class="empty-row"><td colspan="${colspan}">${esc(message)}</td></tr>`;
}

function renderTopIps(topIps) {
  const tbody = document.querySelector("#top-ips tbody");
  if (!topIps.length) {
    tbody.innerHTML = renderEmptyRow(3, "No failed login data.");
    return;
  }
  const total = topIps.reduce((sum, r) => sum + Number(r.count || 0), 0) || 1;
  tbody.innerHTML = topIps.slice(0, 8).map((r) => {
    const count = Number(r.count || 0);
    const share = ((count / total) * 100).toFixed(1);
    return `<tr>
      <td class="mono-cell">${esc(r.ip || "-")}</td>
      <td class="num">${count.toLocaleString()}</td>
      <td class="num">${share}%</td>
    </tr>`;
  }).join("");
}

function renderBanned(banned) {
  const tbody = document.querySelector("#banned tbody");
  if (!banned.length) {
    tbody.innerHTML = renderEmptyRow(3, "No active bans.");
    return;
  }
  tbody.innerHTML = banned.map((r) => `<tr>
    <td class="mono-cell">${esc(r.ip || "-")}</td>
    <td>${esc(formatTimestamp(r.since))}</td>
    <td><span class="status-tag">Blocked</span></td>
  </tr>`).join("");
}

function renderRecent(recent) {
  const tbody = document.querySelector("#recent tbody");
  if (!recent.length) {
    tbody.innerHTML = renderEmptyRow(4, "No events recorded.");
    return;
  }
  tbody.innerHTML = recent.slice(0, 20).map((r) => {
    const type = r.type || "";
    return `<tr>
      <td class="mono-cell">${esc(formatTimestamp(r.timestamp))}</td>
      <td><span class="badge ${badgeClass(type)}">${esc(eventLabel(type))}</span></td>
      <td class="mono-cell">${esc(r.ip || "-")}</td>
      <td class="mono-cell">${esc(r.username || "-")}</td>
    </tr>`;
  }).join("");
}

function renderChart(points) {
  const el = document.getElementById("chart");
  const yMax = document.getElementById("y-max");
  const yMid = document.getElementById("y-mid");
  const meta = document.getElementById("chart-meta");

  if (!points.length) {
    el.innerHTML = '<div class="chart-empty">No failed-login activity to display.</div>';
    yMax.textContent = "0";
    yMid.textContent = "0";
    meta.textContent = "No data";
    return;
  }

  const values = points.map((p) => Number(p.count || 0));
  const max = Math.max(...values, 1);
  const mid = Math.ceil(max / 2);
  yMax.textContent = String(max);
  yMid.textContent = String(mid);
  meta.textContent = `${points.length} interval${points.length === 1 ? "" : "s"}`;

  const visible = points.slice(-24);
  el.innerHTML = visible.map((p) => {
    const count = Number(p.count || 0);
    const pct = max > 0 ? (count / max) * 100 : 0;
    const height = count > 0 ? Math.max(3, pct) : 0;
    const label = shortTime(p.time);
    const title = `${p.time || ""}: ${count} attempt${count === 1 ? "" : "s"}`;
    return `<div class="bar-wrap" title="${esc(title)}">
      <div class="bar" style="height:${height}%"></div>
      <div class="bar-label">${esc(label)}</div>
    </div>`;
  }).join("");
}

function updateKpis(topIps, banned, recent, overTime) {
  const totalAttempts = overTime.reduce((sum, p) => sum + Number(p.count || 0), 0);
  const top = topIps[0];

  document.getElementById("kpi-attempts").textContent = totalAttempts.toLocaleString();
  document.getElementById("kpi-banned").textContent = String(banned.length);

  document.getElementById("kpi-top-ip").textContent = top ? (top.ip || "-") : "-";
  document.getElementById("kpi-top-ip-count").textContent = top
    ? `${Number(top.count || 0).toLocaleString()} failed attempts`
    : "No data";

  const last = recent[0];
  document.getElementById("kpi-last").textContent = last ? shortTime(last.timestamp) || "-" : "-";
  document.getElementById("kpi-last-type").textContent = last ? eventLabel(last.type) : "No events";

  document.getElementById("nav-event-count").textContent = String(recent.length);
  document.getElementById("nav-ban-count").textContent = String(banned.length);
  document.getElementById("banned-count").textContent = String(banned.length);
  document.getElementById("recent-count").textContent = String(recent.length);
}

async function refresh() {
  const base = apiBase();
  document.getElementById("source-label").textContent = base === "mock" ? "Mock sample" : (base || "-");

  try {
    const { topIps, banned, recent, overTime, source } = await loadData();

    const hasBan = banned.length > 0;
    const recentFail = recent.some((e) => e.type === "failed_login" || e.type === "lockout");
    if (hasBan) {
      setStatus("protected", "Protected: active ban in place");
    } else if (recentFail) {
      setStatus("attack", "Alert: failed logins detected");
    } else {
      setStatus("neutral", "Monitoring: no active threats");
    }

    renderTopIps(topIps);
    renderBanned(banned);
    renderRecent(recent);
    renderChart(overTime);
    updateKpis(topIps, banned, recent, overTime);

    document.getElementById("source-label").textContent = source;
    document.getElementById("last-update").textContent = new Date().toLocaleString();
  } catch (err) {
    setStatus("neutral", "Disconnected: cannot reach data source");
    document.getElementById("last-update").textContent = err.message || "Error";
    // Keep last rendered data visible; no destructive clear.
  }
}

refresh();
setInterval(refresh, 3000);
