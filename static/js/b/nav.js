const LINKS = [
  { href: "/", label: "Головна" },
  { href: "/academy/", label: "Академія" },
  { href: "/quizzes/", label: "Квізи" },
  { href: "/url-checker/", label: "Адреса" },
];

const ROLE_LINKS = {
  employee: [
    { href: "/training/", label: "Скринька" },
    { href: "/my-results/", label: "Результати" },
  ],
  company_admin: [
    { href: "/dashboard/", label: "Огляд" },
    { href: "/employees/", label: "Люди" },
    { href: "/campaigns/", label: "Кампанії" },
    { href: "/analytics/", label: "Аналітика" },
  ],
  platform_admin: [{ href: "/admin/", label: "Адмінка" }],
};

function roleOf(payload) {
  if (!payload) return null;
  if (payload.role) return payload.role;
  if (payload.user && payload.user.role) return payload.user.role;
  return null;
}

function paintNav(role) {
  const nav = document.getElementById("nav");
  if (!nav) return;
  clear(nav);
  const items = LINKS.concat(ROLE_LINKS[role] || []);
  if (!role) {
    items.push({ href: "/login/", label: "Вхід" }, { href: "/register/", label: "Компанія" });
  }
  const path = window.location.pathname;
  items.forEach((item) => {
    const link = el("a", item.label);
    link.href = item.href;
    if (path === item.href) link.setAttribute("aria-current", "page");
    nav.append(link);
  });
  if (role) {
    const logout = el("button", "Вийти", "ghost");
    logout.type = "button";
    logout.addEventListener("click", () => {
      Api.logout();
      paintNav(null);
      window.location.assign("/");
    });
    nav.append(logout);
  }
}

async function currentUser() {
  if (!window.Api || typeof Api.me !== "function") return null;
  try {
    return await Api.me();
  } catch (error) {
    return null;
  }
}

paintNav(null);
currentUser().then((user) => paintNav(roleOf(user)));

window.addEventListener("pageshow", (event) => {
  if (event.persisted) window.location.reload();
});
