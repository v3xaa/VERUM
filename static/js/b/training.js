const app = document.getElementById("app");
const STORAGE_KEY = "verum.training.attempt";
let ownerId;

currentUser().then((user) => {
  const role = roleOf(user);
  if (role !== "employee") {
    clear(app);
    app.append(el("p", "Скринька відкрита лише співробітнику компанії.", "muted"));
    const link = el("a", "Увійти");
    link.href = "/login/";
    app.append(link);
    return;
  }
  ownerId = user.id;
  const saved = readAttempt();
  if (saved) paintAttempt(saved);
  else paintStart();
});

function readAttempt() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY) || "null");
    if (saved?.ownerId === ownerId) return saved.attempt;
  } catch (error) {
    // An invalid or legacy entry cannot be resumed.
  }
  sessionStorage.removeItem(STORAGE_KEY);
  return null;
}

function saveAttempt(attempt) {
  sessionStorage.setItem(STORAGE_KEY, JSON.stringify({ ownerId, attempt }));
}

function paintStart() {
  clear(app);
  const button = el("button", "Почати спробу");
  button.type = "button";
  button.addEventListener("click", startAttempt);
  app.append(button);
}

async function startAttempt() {
  clear(app);
  app.append(el("p", "Збираю вісім листів…", "muted"));
  try {
    const data = await verumRequest("POST", "/api/training/attempts/", {}, true);
    const attempt = {
      id: data.attempt_id,
      emails: data.emails,
      index: 0,
      answers: {},
    };
    saveAttempt(attempt);
    paintAttempt(attempt);
  } catch (error) {
    showError(app, error);
  }
}

function paintAttempt(attempt) {
  clear(app);
  const email = attempt.emails[attempt.index];
  if (!email) {
    app.append(el("p", "Листів у спробі немає.", "muted"));
    return;
  }
  const known = attempt.answers[String(email.id)];
  app.append(el("p", `${attempt.index + 1} з ${attempt.emails.length}`, "kicker"));
  const card = el("article", null, "letter");
  card.append(el("h2", email.subject));
  card.append(el("p", `${email.sender_name} · ${email.sender_address}`, "muted"));
  card.append(el("div", email.body, "letter-body"));
  if (email.link_label || email.link_display_url) {
    const preview = el("div", null, "link-preview");
    preview.append(el("span", email.link_label || "Посилання"));
    preview.append(el("span", email.link_display_url));
    card.append(preview);
  }
  app.append(card);
  if (known) {
    paintVerdict(known, attempt);
    return;
  }
  const row = el("div", null, "choice-row");
  row.append(choiceButton(attempt, email, true, "Фішинг"), choiceButton(attempt, email, false, "Справжній лист"));
  app.append(row);
}

function choiceButton(attempt, email, isPhishing, label) {
  const button = el("button", label);
  button.type = "button";
  button.className = isPhishing ? "" : "ghost";
  button.addEventListener("click", () => answer(attempt, email, isPhishing, button));
  return button;
}

async function answer(attempt, email, isPhishing, button) {
  button.disabled = true;
  try {
    const result = await verumRequest(
      "POST",
      `/api/training/attempts/${attempt.id}/answers/`,
      { email_id: email.id, is_phishing: isPhishing },
      true,
    );
    attempt.answers[String(email.id)] = result;
    saveAttempt(attempt);
    paintAttempt(attempt);
  } catch (error) {
    showError(app, error);
  }
}

function paintVerdict(result, attempt) {
  const box = el("section", null, result.is_correct ? "result is-correct" : "result is-wrong");
  box.append(el("h2", result.is_correct ? "Вірно" : "Не вірно"));
  box.append(el("p", result.correct_answer ? "Це був фішинг." : "Це був справжній лист."));
  box.append(el("p", result.explanation));
  box.append(el("p", result.points_awarded ? `+${result.points_awarded} балів` : "Бали не нараховано"));
  app.append(box);
  if (result.attempt_finished || attempt.index + 1 >= attempt.emails.length) {
    const summary = result.summary;
    if (summary) {
      app.append(el("p", `Спроба завершена: ${summary.correct} з ${summary.total}.`));
    }
    const link = el("a", "До результатів");
    link.href = "/my-results/";
    app.append(link);
    sessionStorage.removeItem(STORAGE_KEY);
    return;
  }
  const next = el("button", "Наступний лист");
  next.type = "button";
  next.addEventListener("click", () => {
    attempt.index += 1;
    saveAttempt(attempt);
    paintAttempt(attempt);
  });
  app.append(next);
}
