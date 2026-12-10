const app = document.getElementById("app");

verumRequest("GET", "/api/academy/articles/")
  .then((articles) => {
    clear(app);
    if (!articles.length) {
      app.append(el("p", "Опублікованих статей ще немає.", "muted"));
      return;
    }
    articles.forEach((article) => {
      const link = el("a", "", "card");
      link.href = `/academy/${article.slug}/`;
      link.append(el("h2", article.title), el("p", article.summary));
      app.append(link);
    });
  })
  .catch((error) => showError(app, error));
