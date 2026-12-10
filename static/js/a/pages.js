(() => {
    const page = document.querySelector("[data-page]")?.dataset.page;
    const byId = id => document.getElementById(id);
    const get = url => Api.request("GET", url);
    const post = (url, data) => Api.request("POST", url, data);
    const formData = form => Object.fromEntries(new FormData(form));
    const format = value => value == null ? "—" : new Intl.NumberFormat("uk", { maximumFractionDigits: 2 }).format(value);
    const percent = value => value == null ? "—" : format(value * 100) + "%";
    const levels = { low: "низький", medium: "середній", high: "високий", no_data: "немає даних" };
    const statuses = { draft: "чернетка", pending: "очікує", sent: "запущено", clicked: "переглянуто", reported: "повідомлено" };

    function node(tag, text) {
        const element = document.createElement(tag);
        if (text !== undefined) element.textContent = text;
        return element;
    }

    function link(url, text) {
        const element = node("a", text);
        element.href = url;
        return element;
    }

    async function run(action) {
        byId("feedback").textContent = "";
        try {
            await action();
        } catch (error) {
            byId("feedback").textContent = error.message;
        }
    }

    function onSubmit(id, action) {
        byId(id).addEventListener("submit", event => {
            event.preventDefault();
            const form = event.currentTarget;
            const submit = form.querySelector("button:not([type=reset])");
            submit.disabled = true;
            void run(() => action(form)).finally(() => { submit.disabled = false; });
        });
    }

    function auth() {
        onSubmit("form", async form => {
            const values = formData(form);
            if (page === "register") {
                await Api.request("POST", "/api/auth/register-company/", values, { auth: false });
                window.location.assign("/login/");
                return;
            }
            const user = await Api.login(values.username, values.password);
            const destinations = { company_admin: "/dashboard/", employee: "/training/", platform_admin: "/admin/" };
            window.location.assign(destinations[user.role]);
        });
    }

    async function employees() {
        const form = byId("employee-form");
        let editing = null;
        const title = byId("form-title");

        function clear() {
            editing = null;
            title.textContent = "Додати співробітника";
            form.elements.password.required = true;
            form.elements.password.disabled = false;
            form.elements.email.readOnly = false;
        }

        async function load() {
            const list = byId("employees");
            list.replaceChildren();
            for (const user of await get("/api/employees/")) {
                const edit = node("button", "Редагувати");
                const remove = node("button", "Видалити");
                edit.onclick = () => {
                    editing = user.id;
                    title.textContent = "Редагувати співробітника";
                    for (const field of ["email", "first_name", "last_name", "position"]) {
                        form.elements[field].value = user[field];
                    }
                    form.elements.password.value = "";
                    form.elements.password.required = false;
                    form.elements.password.disabled = user.is_demo;
                    form.elements.email.readOnly = user.is_demo;
                    form.elements.first_name.focus();
                };
                remove.onclick = () => void run(async () => {
                    if (!window.confirm("Видалити цей акаунт співробітника?")) return;
                    await Api.request("DELETE", "/api/employees/" + user.id + "/");
                    if (editing === user.id) form.reset();
                    await load();
                });
                const item = node("li");
                const label = user.first_name + " " + user.last_name + " · " + user.email;
                item.append(label + (user.is_demo ? " (демо) " : " "), edit, " ", remove);
                list.append(item);
            }
            if (!list.children.length) list.append(node("li", "Співробітників ще немає."));
        }

        form.addEventListener("reset", clear);
        onSubmit("employee-form", async current => {
            const data = formData(current);
            if (!data.password) delete data.password;
            if (editing) await Api.request("PATCH", "/api/employees/" + editing + "/", data);
            else await post("/api/employees/", data);
            current.reset();
            await load();
        });
        onSubmit("demo-form", async current => {
            await post("/api/employees/generate-demo/", { count: Number(current.elements.count.value) });
            await load();
        });
        await load();
    }

    async function campaignList() {
        const list = byId("campaigns");
        for (const campaign of await get("/api/campaigns/")) {
            const item = node("li");
            item.append(link("/campaigns/" + campaign.id + "/", campaign.name), " · " + statuses[campaign.status]);
            list.append(item);
        }
        if (!list.children.length) list.append(node("li", "Кампаній ще немає."));
    }

    async function campaignNew() {
        const [templates, users] = await Promise.all([get("/api/templates/"), get("/api/employees/")]);
        const submit = byId("form").querySelector("button");
        for (const template of templates) {
            const option = node("option", template.name);
            option.value = template.id;
            byId("templates").append(option);
        }
        const demoUsers = users.filter(user => user.is_demo);
        for (const user of demoUsers) {
            const label = node("label");
            const field = node("input");
            field.type = "checkbox";
            field.name = "employee_ids";
            field.value = user.id;
            label.append(field, user.first_name + " " + user.last_name + " · " + user.email);
            byId("targets").append(label, node("br"));
        }
        if (!demoUsers.length) byId("targets").append(link("/employees/", "Створіть демо-акаунти"));
        if (!templates.length) byId("feedback").textContent = "Навчальних шаблонів ще немає.";
        submit.disabled = !templates.length || !demoUsers.length;
        onSubmit("form", async form => {
            const data = new FormData(form);
            const campaign = await post("/api/campaigns/", {
                name: data.get("name"), template_id: Number(data.get("template_id")),
                employee_ids: data.getAll("employee_ids").map(Number),
            });
            window.location.assign("/campaigns/" + campaign.id + "/");
        });
    }

    function counts(element, totals) {
        element.append(node("p", "Запущено: " + totals.targets_sent + " · Переглянуто: " + totals.clicked +
            " · Повідомлено: " + totals.reported + " · Без дії: " + totals.ignored));
    }

    async function campaignDetail() {
        const id = window.location.pathname.split("/")[2];
        const url = "/api/campaigns/" + id + "/";
        const button = byId("send");

        async function load() {
            const campaign = await get(url);
            const overview = byId("overview");
            overview.replaceChildren(node("h2", campaign.name), node("p", statuses[campaign.status]));
            counts(overview, campaign.counts);
            button.hidden = campaign.status !== "draft";
            const targets = byId("targets");
            targets.replaceChildren();
            for (const target of campaign.targets) {
                const item = node("article");
                item.className = "letter";
                item.append(node("h3", target.name), node("p", target.status === "sent" ? "Без дії" : statuses[target.status]));
                if (target.click_url) {
                    const message = node("p", target.rendered_body);
                    message.className = "letter-body";
                    item.append(node("strong", target.rendered_subject), message,
                        link(target.click_url, "Переглянути приклад"), " · ",
                        link(target.report_url, "Змоделювати повідомлення"));
                }
                targets.append(item);
            }
        }

        button.onclick = () => {
            button.disabled = true;
            void run(async () => {
                await post(url + "send/");
                await load();
            }).finally(() => { button.disabled = false; });
        };
        window.addEventListener("pageshow", event => { if (event.persisted) void run(load); });
        await load();
    }

    async function analytics() {
        const overview = byId("overview");
        const data = await get("/api/analytics/overview/");
        const risk = data.company_risk;
        overview.append(node("p", "Ризик компанії: " + format(risk.score) + " (" + levels[risk.level] + ")"),
            node("p", "Є дані для " + risk.coverage.with_data + " із " + risk.coverage.total + " співробітників."));
        counts(overview, data.campaigns);
        overview.append(node("p", "Частка переглядів: " + percent(data.campaigns.click_rate)),
            node("p", "Завершені тренування мають " + data.training.employees_with_attempts +
                " співробітників. Середня точність: " + percent(data.training.avg_accuracy)));
        if (page !== "analytics") return;
        const table = node("table");
        const header = table.createTHead().insertRow();
        for (const title of ["Ім’я", "Посада", "Mode A", "Mode B", "Ризик", "Рівень", "Бали"]) {
            const cell = node("th", title);
            cell.scope = "col";
            header.append(cell);
        }
        const body = table.createTBody();
        for (const row of await get("/api/analytics/employees/")) {
            const line = body.insertRow();
            for (const value of [row.name, row.position, format(row.r_a), format(row.r_b),
                format(row.risk_score), levels[row.level], row.points]) line.insertCell().textContent = value;
        }
        byId("employee-risk").append(table);
    }

    if (page === "login" || page === "register") auth();
    else if (page) void run(async () => {
        if (!await Api.requireRole(["company_admin"])) return;
        const handlers = { employees, campaigns: campaignList, campaign_new: campaignNew,
            campaign_detail: campaignDetail, analytics, dashboard: analytics };
        await handlers[page]();
    });
})();
