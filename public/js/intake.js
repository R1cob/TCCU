setActiveNav("intake");

const form = document.getElementById("intakeForm");
const formView = document.getElementById("formView");
const successView = document.getElementById("successView");
const formMessage = document.getElementById("formMessage");
const refId = document.getElementById("refId");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideMessage(formMessage);

  const payload = {
    clientName: form.clientName.value.trim(),
    dateOfIncident: form.dateOfIncident.value,
    narrativeText: form.narrativeText.value.trim(),
    product: "",
    issue: "",
  };

  try {
    const created = await api("/api/cases", {
      method: "POST",
      body: JSON.stringify(payload),
    });

    refId.textContent = padCaseId(created.id);
    formView.classList.add("hidden");
    successView.classList.remove("hidden");
  } catch (error) {
    showMessage(formMessage, error.message, "info");
  }
});
