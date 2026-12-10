const app = document.getElementById("app");
const slug = app.dataset.slug;

verumRequest("GET", `/api/academy/articles/${slug}/`)
  .then((article) => {
    clear(app);
    document.title = `${article.title} · VERUM`;
    app.append(el("p", "Академія", "kicker"));
    app.append(el("h1", article.title));
    app.append(el("div", article.body, "letter-body"));
    if (article.quizzes && article.quizzes.length) {
      app.append(el("h2", "Квізи до тексту"));
      article.quizzes.forEach((quiz) => {
        const link = el("a", "", "card");
        link.href = `/quizzes/${quiz.id}/`;
        link.append(el("h2", quiz.title), el("p", quiz.description));
        app.append(link);
      });
    }
  })
  .catch((error) => showError(app, error));
