setActiveNav("metrics");

const predictionLogEl = document.getElementById("predictionLog");

function renderPredictionLog(log) {
  if (!log.length) {
    predictionLogEl.innerHTML = `<div class="empty-state">No predictions recorded yet.</div>`;
    return;
  }

  const rows = log
    .map(
      (row) => `
        <tr>
          <td>${padCaseId(row.caseId)}</td>
          <td><strong>${row.clientName}</strong></td>
          <td>${row.field}</td>
          <td class="metric-log-value">${row.predicted}</td>
          <td>
            <div class="metric-conf-cell">
              ${confidenceBar(row.confidence)}
              <span class="conf-pct ${confidenceTier(row.confidence)}">${row.confidence}%</span>
            </div>
          </td>
        </tr>
      `
    )
    .join("");

  predictionLogEl.innerHTML = `
    <table>
      <thead>
        <tr>
          <th>Case</th>
          <th>Client</th>
          <th>Field</th>
          <th>Predicted</th>
          <th>Confidence</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

async function loadMetrics() {
  try {
    const metrics = await api("/api/metrics");
    renderPredictionLog(metrics.log);
  } catch (error) {
    predictionLogEl.innerHTML = `<div class="empty-state">${error.message}</div>`;
  }
}

loadMetrics();
