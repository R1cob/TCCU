// Powers the full Cases list page (cases.html): fetches all cases and hands them to case_table.js to render.

setActiveNav("cases");

const casesTableEl = document.getElementById("casesTable");

const directory = initCaseDirectory({
  tableEl: casesTableEl,
  searchEl: document.getElementById("search"),
  statusFilterEl: document.getElementById("statusFilter"),
});

async function loadCases() {
  try {
    const cases = await api("/api/cases");
    directory.setCases(cases);
  } catch (error) {
    casesTableEl.innerHTML = `<div class="empty-state">${error.message}</div>`;
  }
}

loadCases();
