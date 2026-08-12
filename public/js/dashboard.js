setActiveNav("dashboard");

const statsEl = document.getElementById("stats");
const casesTableEl = document.getElementById("casesTable");

const directory = initCaseDirectory({
  tableEl: casesTableEl,
  searchEl: document.getElementById("search"),
  statusFilterEl: document.getElementById("statusFilter"),
});

function renderStats(summary) {
  statsEl.innerHTML = `
    <article class="stat-card">
      <div class="stat-card-top">
        Total Cases
        <span class="stat-icon stat-icon-blue">
          <svg class="icon" viewBox="0 0 24 24"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z"/></svg>
        </span>
      </div>
      <div class="stat-value">${summary.total}</div>
      <div class="stat-foot positive">+${summary.newThisWeek} this week</div>
    </article>
    <article class="stat-card">
      <div class="stat-card-top">
        Open &amp; In Progress
        <span class="stat-icon stat-icon-blue">
          <svg class="icon" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/></svg>
        </span>
      </div>
      <div class="stat-value">${summary.openInProgress}</div>
      <div class="stat-foot">Needs attention</div>
    </article>
    <article class="stat-card">
      <div class="stat-card-top">
        At Risk of Escalation
        <span class="stat-icon stat-icon-red">
          <svg class="icon" viewBox="0 0 24 24"><path d="M4 20 20 4M8 4h12v12"/></svg>
        </span>
      </div>
      <div class="stat-value">${summary.escalatedCount}</div>
      <div class="stat-foot">Supervisor review needed</div>
    </article>
    <article class="stat-card">
      <div class="stat-card-top">
        Needs Triage
        <span class="stat-icon stat-icon-blue">
          <svg class="icon" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 8v4M12 16h.01"/></svg>
        </span>
      </div>
      <div class="stat-value">${summary.needsTriageCount}</div>
      <div class="stat-foot">No department assigned yet</div>
    </article>
  `;
}

async function loadDashboard() {
  try {
    const [summary, cases] = await Promise.all([api("/api/cases/summary"), api("/api/cases")]);
    renderStats(summary);
    directory.setCases(cases);
  } catch (error) {
    casesTableEl.innerHTML = `<div class="empty-state">${error.message}</div>`;
  }
}

loadDashboard();
