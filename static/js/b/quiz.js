const app = document.getElementById("app");
const quizId = app.dataset.quizId;

verumRequest("GET", `/api/academy/quizzes/${quizId}/`)
  .then((quiz) => {
    clear(app);
    document.title = `${quiz.title} · VERUM`;
    app.append(el("p", "Квіз", "kicker"), el("h1", quiz.title));
    if (quiz.description) app.append(el("p", quiz.description, "lede"));
    const form = el("form", null, "quiz-form");
    quiz.questions.forEach((question, index) => {
      const field = el("fieldset", null, "letter");
      const legend = el("legend", `${index + 1}. ${question.text}`);
      field.append(legend);
      question.options.forEach((option, optionIndex) => {
        const label = el("label", "", "check");
        const input = document.createElement("input");
        input.type = "radio";
        input.name = `q-${question.id}`;
        input.value = String(optionIndex);
        label.append(input, document.createTextNode(option));
        field.append(label);
      });
      form.append(field);
    });
    const button = el("button", "Перевірити");
    button.type = "submit";
    form.append(button);
    form.addEventListener("submit", (event) => submitQuiz(event, quiz, form));
    app.append(form);
  })
  .catch((error) => showError(app, error));

async function submitQuiz(event, quiz, form) {
  event.preventDefault();
  const answers = {};
  quiz.questions.forEach((question) => {
    const chosen = form.querySelector(`input[name="q-${question.id}"]:checked`);
    if (chosen) answers[String(question.id)] = Number(chosen.value);
  });
  const button = form.querySelector("button");
  button.disabled = true;
  try {
    const result = await verumRequest(
      "POST",
      `/api/academy/quizzes/${quiz.id}/submit/`,
      { answers },
      false,
    );
    paintResult(result);
  } catch (error) {
    showError(app, error);
  }
}

function paintResult(result) {
  const box = el("section", null, "result");
  box.append(el("h2", `${result.score} з ${result.total}`));
  result.details.forEach((detail) => {
    const row = el("p", null, detail.correct ? "level-low" : "level-high");
    row.textContent = detail.correct
      ? `Питання ${detail.question_id}: вірно. ${detail.explanation}`
      : `Питання ${detail.question_id}: ні. ${detail.explanation}`;
    box.append(row);
  });
  app.append(box);
}
