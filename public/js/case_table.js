// Shared component: renders the cases table and handles search/status filtering, reused by dashboard and case list pages.

function renderCaseTable(target, cases) {
  if (!cases.length) {
    target.innerHTML = `<div class="empty-state">No cases match your filters.</div>`;
    return;
  }

  const rows = cases
    .map(
      (item) => `
        <tr>
          <td>${padCaseId(item.id)}</td>
          <td><strong>${item.clientName}</strong></td>
          <td>${item.product || "—"}</td>
          <td>${item.issue || "—"}</td>
          <td><span class="${badgeClass(item.status)}">${formatStatus(item.status)}</span></td>
          <td>${item.isEscalated ? `<span class="flag-yes">Yes</span>` : `<span class="flag-no">No</span>`}</td>
          <td>${item.assignedDepartment || "—"}</td>
          <td>${formatDate(item.dateOfIncident)}</td>
          <td><a href="/case.html?id=${item.id}">Open</a></td>
        </tr>
      `
    )
    .join("");

  target.innerHTML = `
    <table>
      <thead>
        <tr>
          <th>Case ID</th>
          <th>Client</th>
          <th>Product</th>
          <th>Issue</th>
          <th>Status</th>
          <th>At Risk of Escalation</th>
          <th>Department</th>
          <th>Date</th>
          <th>Action</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

function filterCases(allCases, { search, status }) {
  const term = (search || "").trim().toLowerCase();
  return allCases.filter((item) => {
    if (status && status !== "all" && item.status !== status) return false;
    if (term && !item.clientName.toLowerCase().includes(term)) return false;
    return true;
  });
}

function initCaseDirectory({ tableEl, searchEl, statusFilterEl }) {
  let allCases = [];

  function render() {
    const filtered = filterCases(allCases, {
      search: searchEl.value,
      status: statusFilterEl.value,
    });
    renderCaseTable(tableEl, filtered);
  }

  [searchEl, statusFilterEl].forEach((el) => {
    el.addEventListener("input", render);
    el.addEventListener("change", render);
  });

  return {
    setCases(cases) {
      allCases = cases;
      render();
    },
  };
}
