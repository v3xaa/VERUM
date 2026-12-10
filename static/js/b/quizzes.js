const app = document.getElementById("app");

verumRequest("GET", "/api/academy/quizzes/")
  .then((quizzes) => {
    clear(app);
    if (!quizzes.length) {
      app.append(el("p", "Квізів ще немає.", "muted"));
      return;
    }
    quizzes.forEach((quiz) => {
      const link = el("a", "", "card");
      link.href = `/quizzes/${quiz.id}/`;
      link.append(el("h2", quiz.title), el("p", quiz.description));
      app.append(link);
    });
  })
  .catch((error) => showError(app, error));
