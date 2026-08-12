// Powers the single-case detail page (case.html): prediction card, Management Controls, notes, delete.

setActiveNav("cases");

const params = new URLSearchParams(window.location.search);
const caseId = Number(params.get("id"));
const pageMessage = document.getElementById("pageMessage");
const caseContent = document.getElementById("caseContent");

// Two staff members per department -- the "Assigned To" dropdown only
// shows names belonging to whichever department is currently selected.
const STAFF_BY_DEPARTMENT = {
  "Auto Loans": ["Damion Reid", "Kerry-Ann Fletcher"],
  "Collections": ["Marcus Reid", "Tanisha Brown"],
  "Consumer Loan Services": ["Aaliyah Grant", "Devon Campbell"],
  "Deposit Accounts": ["Shauna Williams", "Ricardo Gordon"],
  "Digital Banking": ["Jhevaughn Miller", "Alicia Thompson"],
  "Fraud Prevention": ["Sarah Jenkins", "Omar Bailey"],
  "Legal & Regulatory Compliance": ["Nadine Clarke", "Rohan Foster"],
  "Marketing": ["Kimberly Ellis", "Tyrone Barrett"],
  "Member Services Tier 1": ["Latoya Simpson", "Andre Palmer"],
  "Member Services Tier 2": ["Michelle Lawrence", "Kevin Anderson"],
  "Mortgage Services": ["Denise Morrison", "Christopher Wright"],
};

// Real TCCU/CFPB taxonomy -- kept in sync with department_routing.py
// (ALL_DEPARTMENTS / ALL_PRODUCT_LABELS / ALL_ISSUE_LABELS). If those
// change, update the lists here too.
const DEPARTMENTS = [
  "",
  "Auto Loans",
  "Collections",
  "Consumer Loan Services",
  "Deposit Accounts",
  "Digital Banking",
  "Fraud Prevention",
  "Legal & Regulatory Compliance",
  "Marketing",
  "Member Services Tier 1",
  "Member Services Tier 2",
  "Mortgage Services",
];

const PRODUCTS = [
  "",
  "Credit Reporting",
  "Debt Collection",
  "Checking or Savings Account",
  "Credit/Prepaid Card",
  "Mortgage",
  "Money Transfer & Online Payments",
  "Student Loan",
  "Personal/Payday Loan",
  "Vehicle Loan",
];

const ISSUES = [
  "",
  "Account Management",
  "Advertisement and Disclosures",
  "Billing or Transaction Dispute",
  "Credit Monitoring & Report Access",
  "Debt Communication & Harassment",
  "Debt Not Owed & Validation",
  "Fees & Interest",
  "Fraud, Scam or Identity Theft",
  "Hardship",
  "Inaccurate or Improper Reporting",
  "Investigation",
  "Lender Contact",
  "Loan Origination",
  "Loan Servicing",
  "Low Balance",
  "Threats or Legal Action",
  "Unauthorized Transactions",
];

const STATUSES = ["open", "in_progress", "pending_review", "resolved", "closed"];

let composerMode = "staff";

function options(list, selected) {
  return list
    .map((value) => {
      const label = value || "— Not set —";
      return `<option value="${value}" ${value === selected ? "selected" : ""}>${label}</option>`;
    })
    .join("");
}

// Staff options are scoped to whichever department is selected -- a name
// only shows up if it belongs to that department. "Unassigned" is always
// available regardless of department.
function staffOptionsFor(department, selected) {
  const names = STAFF_BY_DEPARTMENT[department] || [];
  return options(["", ...names, "Unassigned"], selected);
}

function refreshAssignedToOptions() {
  const department = document.getElementById("assignedDepartment").value;
  const assignedToEl = document.getElementById("assignedTo");
  const previousValue = assignedToEl.value;
  const validNames = new Set([...(STAFF_BY_DEPARTMENT[department] || []), "Unassigned", ""]);
  const nextSelected = validNames.has(previousValue) ? previousValue : "";
  assignedToEl.innerHTML = staffOptionsFor(department, nextSelected);
}

function predictionField(label, value, confidence) {
  if (value === null || value === undefined || confidence === null || confidence === undefined) {
    return "";
  }
  const displayValue = typeof value === "boolean" ? (value ? "Yes" : "No") : value;
  const tier = confidenceTier(confidence);
  return `
    <div class="prediction-field">
      ${label}
      <span class="val">${displayValue}</span>
      <span class="conf ${tier}">${Math.round(confidence)}%</span>
      ${confidenceBar(confidence)}
    </div>
  `;
}

function renderPredictionCard(caseRow) {
  const p = caseRow.prediction || {};

  // Product and Issue each get their own row of exactly 3 (top, 2nd, 3rd).
  const productRow = [
    predictionField("Product", p.product, p.productConfidence),
    predictionField("Product (2nd)", p.product2, p.product2Confidence),
    predictionField("Product (3rd)", p.product3, p.product3Confidence),
  ]
    .filter(Boolean)
    .join("");

  const issueRow = [
    predictionField("Issue", p.issue, p.issueConfidence),
    predictionField("Issue (2nd)", p.issue2, p.issue2Confidence),
    predictionField("Issue (3rd)", p.issue3, p.issue3Confidence),
  ]
    .filter(Boolean)
    .join("");

  const escalationField = predictionField("At Risk of Escalation", p.isEscalated, p.isEscalatedConfidence);

  if (!productRow && !issueRow && !escalationField) return "";

  // Narrative was too short/generic for the classifier to have real
  // signal on Product/Issue -- those two fields were NOT auto-filled into
  // Management Controls (see db.py's create_case()). Say so plainly
  // rather than let a low-signal guess look authoritative.
  const lowSignalWarning = p.lowSignal
    ? `<div class="prediction-warning">Low confidence: narrative is too short for reliable Product/Issue classification. These were not auto-filled — please set them manually.</div>`
    : "";

  return `
    <div class="timeline-item">
      <div class="timeline-icon icon-system">
        <svg class="icon" viewBox="0 0 24 24"><rect x="4" y="8" width="16" height="12" rx="2"/><path d="M9 8V5a3 3 0 0 1 6 0v3"/><circle cx="9" cy="14" r="1"/><circle cx="15" cy="14" r="1"/></svg>
      </div>
      <div class="timeline-card card-prediction">
        <div class="timeline-head">
          <span class="author">System Intelligence</span>
          <span class="role role-prediction">Prediction</span>
          <span class="time">${formatDateTime(caseRow.createdAt)}</span>
        </div>
        ${lowSignalWarning}
        ${productRow ? `<div class="prediction-row-3">${productRow}</div>` : ""}
        ${issueRow ? `<div class="prediction-row-3">${issueRow}</div>` : ""}
        ${escalationField ? `<div class="prediction-grid">${escalationField}</div>` : ""}
      </div>
    </div>
  `;
}

function noteIcon(type) {
  if (type === "staff") {
    return `<div class="timeline-icon icon-staff"><svg class="icon" viewBox="0 0 24 24"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg></div>`;
  }
  return `<div class="timeline-icon icon-client"><svg class="icon" viewBox="0 0 24 24"><path d="M21 11.5a8.5 8.5 0 0 1-11.5 8L3 21l1.5-6.5A8.5 8.5 0 1 1 21 11.5Z"/></svg></div>`;
}

function noteRole(type) {
  if (type === "staff") return `<span class="role">Staff Note</span>`;
  if (type === "reply") return `<span class="role role-client">Staff Reply</span>`;
  return `<span class="role role-client">Client</span>`;
}

function renderNoteItem(note) {
  const cardClass = note.type === "staff" ? "card-staff" : "card-client";
  return `
    <div class="timeline-item">
      ${noteIcon(note.type)}
      <div class="timeline-card ${cardClass}">
        <div class="timeline-head">
          <span class="author">${note.authorName}</span>
          ${noteRole(note.type)}
          <span class="time">${formatDateTime(note.createdAt)}</span>
        </div>
        <div class="timeline-body">${note.content}</div>
      </div>
    </div>
  `;
}

function renderTimeline(caseRow, notes) {
  const items = [renderPredictionCard(caseRow), ...notes.map(renderNoteItem)].join("");
  return `<div class="timeline">${items}</div>`;
}

function renderCase(caseRow, notes) {
  caseContent.innerHTML = `
    <div class="case-layout">
      <aside class="case-side">
        <div class="case-side-id">
          <h2>${padCaseId(caseRow.id)}</h2>
          <span class="${badgeClass(caseRow.status)}">${formatStatus(caseRow.status)}</span>
        </div>
        <p class="case-side-name">${caseRow.clientName}</p>
        <p class="case-side-date">${formatDate(caseRow.dateOfIncident)}</p>
        <div class="case-side-flags">
          <span class="pill ${caseRow.isEscalated ? "pill-red" : "pill-gray"}">${caseRow.isEscalated ? "At Risk of Escalation" : "Not At Risk"}</span>
        </div>

        <p class="section-label">Management Controls</p>

        <div class="control-group">
          <label for="status">Status</label>
          <select id="status">${options(STATUSES.map((s) => s), caseRow.status)}</select>
        </div>
        <div class="control-group">
          <label for="product">Product</label>
          <select id="product">${options(PRODUCTS, caseRow.product)}</select>
        </div>
        <div class="control-group">
          <label for="issue">Issue</label>
          <select id="issue">${options(ISSUES, caseRow.issue)}</select>
        </div>
        <div class="control-group">
          <label for="assignedDepartment">Department</label>
          <select id="assignedDepartment">${options(DEPARTMENTS, caseRow.assignedDepartment || "")}</select>
        </div>
        <div class="control-group">
          <label for="assignedTo">Assigned To</label>
          <select id="assignedTo">${staffOptionsFor(caseRow.assignedDepartment || "", caseRow.assignedTo || "")}</select>
        </div>
        <div class="control-group">
          <label><input type="checkbox" id="isEscalated" ${caseRow.isEscalated ? "checked" : ""}> At Risk of Escalation</label>
        </div>

        <button class="btn btn-primary btn-block" id="saveCase">Save Changes</button>
        <button class="btn btn-danger btn-block" id="deleteCase">Delete Case</button>

        <div class="case-meta-footer">
          <span>Created ${formatDateTime(caseRow.createdAt)}</span>
          <span>Updated ${formatDateTime(caseRow.updatedAt)}</span>
        </div>
      </aside>

      <section>
        ${renderTimeline(caseRow, notes)}

        <div class="composer">
          <div class="composer-tabs">
            <button type="button" class="composer-tab mode-staff ${composerMode === "staff" ? "active" : ""}" data-mode="staff">
              <svg class="icon" viewBox="0 0 24 24"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>
              Staff Note
            </button>
            <button type="button" class="composer-tab mode-client ${composerMode === "reply" ? "active" : ""}" data-mode="reply">
              <svg class="icon" viewBox="0 0 24 24"><path d="M21 11.5a8.5 8.5 0 0 1-11.5 8L3 21l1.5-6.5A8.5 8.5 0 1 1 21 11.5Z"/></svg>
              Reply to Client
            </button>
          </div>
          <div class="composer-box">
            <textarea id="noteContent" placeholder="${composerMode === "staff" ? "Type an internal note (only visible to staff)..." : "Type a reply to the client..."}"></textarea>
            <div class="composer-actions">
              <button type="button" class="composer-attach" aria-label="Attach file">
                <svg class="icon" viewBox="0 0 24 24"><path d="m21 11-9 9a5 5 0 0 1-7-7l9-9a3.5 3.5 0 0 1 5 5l-9 9a2 2 0 0 1-3-3l8-8"/></svg>
              </button>
              <button type="button" class="composer-send" id="sendNote" aria-label="Send">
                <svg class="icon" viewBox="0 0 24 24"><path d="m3 11 18-8-8 18-2-8-8-2Z"/></svg>
              </button>
            </div>
          </div>
        </div>
      </section>
    </div>
  `;

  document.getElementById("saveCase").addEventListener("click", saveCase);
  document.getElementById("deleteCase").addEventListener("click", deleteCase);
  document.getElementById("sendNote").addEventListener("click", addNote);
  document.getElementById("assignedDepartment").addEventListener("change", refreshAssignedToOptions);

  document.querySelectorAll(".composer-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      composerMode = btn.dataset.mode;
      loadCase(false);
    });
  });
}

async function saveCase() {
  hideMessage(pageMessage);

  const patch = {
    status: document.getElementById("status").value,
    product: document.getElementById("product").value,
    issue: document.getElementById("issue").value,
    assignedDepartment: document.getElementById("assignedDepartment").value || null,
    assignedTo: document.getElementById("assignedTo").value || null,
    isEscalated: document.getElementById("isEscalated").checked,
  };

  try {
    await api(`/api/cases/${caseId}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    });
    showMessage(pageMessage, "Case updated successfully.", "success");
    loadCase(false);
  } catch (error) {
    showMessage(pageMessage, error.message, "info");
  }
}

async function deleteCase() {
  hideMessage(pageMessage);

  const confirmed = window.confirm(
    "Delete this case permanently? This removes the case and all its notes from the database and cannot be undone."
  );
  if (!confirmed) return;

  try {
    await api(`/api/cases/${caseId}`, { method: "DELETE" });
    window.location.href = "/cases.html";
  } catch (error) {
    showMessage(pageMessage, error.message, "info");
  }
}

async function addNote() {
  hideMessage(pageMessage);

  const contentEl = document.getElementById("noteContent");
  const content = contentEl.value.trim();
  if (!content) return;

  const type = composerMode === "staff" ? "staff" : "reply";
  const authorName = type === "staff" ? "Rico Blake" : "Rico Blake";

  try {
    await api(`/api/cases/${caseId}/notes`, {
      method: "POST",
      body: JSON.stringify({ content, authorName, type }),
    });
    await loadCase(false);
  } catch (error) {
    showMessage(pageMessage, error.message, "info");
  }
}

async function loadCase(showLoading = true) {
  if (!caseId) {
    caseContent.innerHTML = `<div class="empty-state">Missing case ID. Go back to the dashboard.</div>`;
    return;
  }

  if (showLoading) {
    caseContent.innerHTML = `<p>Loading case...</p>`;
  }

  try {
    const [caseRow, notes] = await Promise.all([
      api(`/api/cases/${caseId}`),
      api(`/api/cases/${caseId}/notes`),
    ]);
    renderCase(caseRow, notes);
  } catch (error) {
    caseContent.innerHTML = `<div class="empty-state">${error.message}</div>`;
  }
}

loadCase();
