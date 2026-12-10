const app = document.getElementById("app");

currentUser().then(async (user) => {
  if (roleOf(user) !== "employee") {
    clear(app);
    app.append(el("p", "Результати бачить лише співробітник.", "muted"));
    return;
  }
  try {
    const [me, attempts] = await Promise.all([
      verumRequest("GET", "/api/training/me/", null, true),
      verumRequest("GET", "/api/training/attempts/", null, true),
    ]);
    paint(me, attempts);
  } catch (error) {
    showError(app, error);
  }
});

function paint(me, attempts) {
  clear(app);
  const percent = Math.round((me.accuracy || 0) * 100);
  app.append(el("p", `${me.points} балів на рахунку`));
  app.append(el("p", `${me.correct} вірних із ${me.answered}. Точність ${percent}%.`, "muted"));
  const badges = el("div", null, "badge-row");
  if (me.badges && me.badges.length) {
    me.badges.forEach((badge) => badges.append(el("span", badge.title, "badge")));
  } else {
    badges.append(el("span", "Відзнак поки немає", "muted"));
  }
  app.append(badges);
  const list = el("ul", null, "history");
  (attempts || []).forEach((attempt) => {
    const item = el("li");
    const state = attempt.finished_at ? `${attempt.correct} з ${attempt.total}` : "не завершено";
    item.append(el("span", `Спроба ${attempt.id}`), el("span", state));
    list.append(item);
  });
  app.append(list);
}
