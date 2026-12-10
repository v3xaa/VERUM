const form = document.getElementById("check-form");
const report = document.getElementById("report");
const LEVELS = { low: "низький", medium: "середній", high: "високий" };

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = form.querySelector("button");
  button.disabled = true;
  clear(report);
  report.append(el("p", "Дивлюся на адресу…", "muted"));
  try {
    const data = await verumRequest("POST", "/api/url-check/", {
      url: document.getElementById("url").value,
      use_external: document.getElementById("use-external").checked,
    });
    paint(data);
  } catch (error) {
    showError(report, error);
  } finally {
    button.disabled = false;
  }
});

function paint(data) {
  clear(report);
  const level = el("p", `Рівень: ${LEVELS[data.level] || data.level}`, `level level-${data.level}`);
  report.append(level, el("p", `Оцінка ${data.score} зі 100. Більше — підозріліше.`));
  if (data.level === "low" && (!data.findings || !data.findings.length)) {
    report.append(el("p", "Явних ознак фішингу не знайдено"));
  }
  (data.findings || []).forEach((finding) => {
    const row = el("p", `${finding.message} (+${finding.weight})`);
    report.append(row);
  });
  if (data.external) {
    report.append(el("p", data.external.message, "muted"));
  }
  report.append(el("p", data.disclaimer, "muted"));
}
