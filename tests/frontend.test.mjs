import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { Script, createContext } from "node:vm";

const source = path => new Script(readFileSync(new URL("../" + path, import.meta.url), "utf8"), {
    filename: path,
});
const api = source("static/js/api.js");
const nav = source("static/js/b/nav.js");
const training = source("static/js/b/training.js");
source("static/js/a/pages.js");

function storage() {
    const entries = new Map();
    return {
        getItem: key => entries.get(key) ?? null,
        setItem: (key, value) => entries.set(key, value),
        removeItem: key => entries.delete(key),
    };
}

function element(tag, text) {
    return {
        tag, text, children: [],
        append(...children) { this.children.push(...children); },
        addEventListener(event, callback) { this[event] = callback; },
        setAttribute(name, value) { this[name] = value; },
    };
}

test("shared API omits GET and HEAD bodies, preserves POST JSON, and clears session on logout", async () => {
    const localStorage = storage();
    const sessionStorage = storage();
    const location = new URL("http://localhost/");
    const window = { location };
    const sent = [];
    const fetch = async (path, options) => {
        const request = new Request(new URL(path, location), options);
        sent.push(request);
        return new Response("{}", { status: 200 });
    };
    const context = createContext({ window, localStorage, sessionStorage, URL, fetch });
    api.runInContext(context);
    localStorage.setItem("verum.access", "synthetic-access");
    localStorage.setItem("verum.refresh", "synthetic-refresh");
    sessionStorage.setItem("verum.training.attempt", "{}");

    await window.Api.request("GET", "/api/training/me/", null, { auth: true });
    await window.Api.request("head", "/api/auth/me/", { ignored: true });
    await window.Api.request("POST", "/api/training/attempts/", {}, { auth: true });
    assert.equal(sent[0].body, null);
    assert.equal(sent[1].body, null);
    assert.equal(sent[0].headers.get("content-type"), null);
    assert.equal(sent[0].headers.get("authorization"), "Bearer synthetic-access");
    assert.deepEqual(await sent[2].json(), {});

    window.Api.logout();
    assert.equal(localStorage.getItem("verum.access"), null);
    assert.equal(localStorage.getItem("verum.refresh"), null);
    assert.equal(sessionStorage.getItem("verum.training.attempt"), null);
});

test("navigation shows role-specific links and returns to guest links on logout", async () => {
    const container = element("nav");
    let logoutCount = 0;
    let redirected;
    const window = {
        location: { pathname: "/", assign: path => { redirected = path; } },
        addEventListener() {},
    };
    const Api = {
        me: async () => null,
        logout: () => { logoutCount += 1; },
    };
    window.Api = Api;
    const context = createContext({
        window, Api, el: element, clear: node => { node.children = []; },
        document: { getElementById: () => container },
    });
    nav.runInContext(context);
    await new Promise(resolve => setImmediate(resolve));

    const hrefs = () => container.children.filter(node => node.tag === "a").map(node => node.href);
    const shared = ["/", "/academy/", "/quizzes/", "/url-checker/"];
    assert.deepEqual(hrefs(), [...shared, "/login/", "/register/"]);
    for (const [role, links] of [
        ["employee", ["/training/", "/my-results/"]],
        ["company_admin", ["/dashboard/", "/employees/", "/campaigns/", "/analytics/"]],
        ["platform_admin", ["/admin/"]],
    ]) {
        new Script(`paintNav(${JSON.stringify(role)})`).runInContext(context);
        assert.deepEqual(hrefs(), [...shared, ...links]);
    }

    const logout = container.children.find(node => node.tag === "button");
    assert.equal(logout.text, "Вийти");
    logout.click();
    assert.equal(logoutCount, 1);
    assert.equal(redirected, "/");
    assert.deepEqual(hrefs(), [...shared, "/login/", "/register/"]);
});

test("Mode B resumes only the signed-in employee's attempt", async () => {
    const sessionStorage = storage();
    const key = "verum.training.attempt";
    const app = element("main");
    const context = createContext({
        sessionStorage, document: { getElementById: () => app },
        currentUser: async () => ({ id: 42, role: "employee" }),
        roleOf: user => user.role,
        el: element, clear: node => { node.children = []; },
    });
    sessionStorage.setItem(key, JSON.stringify({ ownerId: 7, attempt: { id: 14, emails: [] } }));
    training.runInContext(context);
    await new Promise(resolve => setImmediate(resolve));

    assert.equal(app.children[0].text, "Почати спробу");
    assert.equal(sessionStorage.getItem(key), null);
    new Script("saveAttempt({ id: 15 });").runInContext(context);
    assert.deepEqual(JSON.parse(sessionStorage.getItem(key)), { ownerId: 42, attempt: { id: 15 } });
    assert.equal(new Script("readAttempt().id").runInContext(context), 15);
});
