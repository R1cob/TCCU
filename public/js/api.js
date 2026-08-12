async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(data.error || "Something went wrong.");
  }

  return data;
}

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value.includes("T") ? value : `${value}T12:00:00`);
  return date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

function formatDateTime(value) {
  if (!value) return "—";
  const isSqlDateTime = /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/.test(value);
  const iso = isSqlDateTime ? `${value.replace(" ", "T")}Z` : value.includes("T") ? value : `${value}T12:00:00`;
  const date = new Date(iso);
  return date.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function formatStatus(status) {
  return String(status || "open").replaceAll("_", " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function badgeClass(status) {
  return `badge badge-${status || "open"}`;
}

function padCaseId(id) {
  return `#${String(id).padStart(4, "0")}`;
}

function setActiveNav(page) {
  document.querySelectorAll("[data-nav]").forEach((link) => {
    link.classList.toggle("active", link.dataset.nav === page);
  });
}

function renderTopbarDate() {
  const el = document.getElementById("topbarDate");
  if (!el) return;
  el.textContent = new Date().toLocaleDateString(undefined, {
    weekday: "long",
    year: "numeric",
    month: "long",
    day: "numeric",
  });
}

function confidenceTier(value) {
  if (value >= 80) return "conf-high";
  if (value >= 60) return "conf-mid";
  return "conf-low";
}

function confidenceBar(value) {
  const pct = Math.max(0, Math.min(100, Math.round(value || 0)));
  const tier = confidenceTier(pct);
  return `
    <div class="${tier}">
      <div class="conf-bar"><div class="conf-bar-fill" style="width:${pct}%"></div></div>
    </div>
  `;
}

function showMessage(el, text, type = "info") {
  el.textContent = text;
  el.className = `alert alert-${type}`;
  el.classList.remove("hidden");
}

function hideMessage(el) {
  el.classList.add("hidden");
  el.textContent = "";
}

renderTopbarDate();
