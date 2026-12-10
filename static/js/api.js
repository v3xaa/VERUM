(() => {
    if (window.Api) return;

    const tokenKeys = { access: "verum.access", refresh: "verum.refresh" };
    let refreshPromise;

    function logout() {
        Object.values(tokenKeys).forEach(key => localStorage.removeItem(key));
        sessionStorage.removeItem('verum.training.attempt');
    }

    function storeTokens(tokens) {
        localStorage.setItem(tokenKeys.access, tokens.access);
        if (tokens.refresh) localStorage.setItem(tokenKeys.refresh, tokens.refresh);
    }

    async function send(method, url, body, access) {
        const headers = { Accept: "application/json" };
        const options = { method, headers };
        if (body !== undefined && !["GET", "HEAD"].includes(method.toUpperCase())) {
            headers["Content-Type"] = "application/json";
            options.body = JSON.stringify(body);
        }
        if (access) headers.Authorization = "Bearer " + access;
        return fetch(url, options);
    }

    async function parse(response) {
        if (response.status === 204) return null;
        const data = await response.json().catch(() => null);
        if (response.ok) return data;
        const message = data?.detail || Object.values(data || {}).flat().join(" ");
        const error = new Error(message || "Не вдалося виконати запит.");
        error.status = response.status;
        error.data = data;
        throw error;
    }

    async function refresh() {
        if (!refreshPromise) {
            const refreshToken = localStorage.getItem(tokenKeys.refresh);
            refreshPromise = (async () => {
                try {
                    const tokens = await parse(await send("POST", "/api/auth/refresh/", { refresh: refreshToken }));
                    if (localStorage.getItem(tokenKeys.refresh) !== refreshToken) return null;
                    storeTokens(tokens);
                    return tokens.access;
                } catch (error) {
                    if (error.status === 401 && localStorage.getItem(tokenKeys.refresh) === refreshToken) logout();
                    throw error;
                } finally {
                    refreshPromise = null;
                }
            })();
        }
        return refreshPromise;
    }

    async function request(method, url, body, { auth = true } = {}) {
        if (new URL(url, window.location.href).origin !== window.location.origin) {
            throw new Error("Запит має вести до VERUM.");
        }
        const access = auth ? localStorage.getItem(tokenKeys.access) : null;
        let response = await send(method, url, body, access);
        if (auth && response.status === 401 && localStorage.getItem(tokenKeys.refresh)) {
            const current = localStorage.getItem(tokenKeys.access);
            const next = current && current !== access ? current : await refresh();
            if (next) response = await send(method, url, body, next);
        }
        return parse(response);
    }

    async function login(username, password) {
        const data = await request("POST", "/api/auth/login/", { username, password }, { auth: false });
        storeTokens(data);
        return data.user;
    }

    async function me() {
        if (!localStorage.getItem(tokenKeys.access) && !localStorage.getItem(tokenKeys.refresh)) return null;
        try {
            return await request("GET", "/api/auth/me/");
        } catch (error) {
            if (error.status !== 401) throw error;
            logout();
            return null;
        }
    }

    async function requireRole(roles) {
        const user = await me();
        if (user && roles.includes(user.role)) return user;
        window.location.assign("/login/");
        return null;
    }

    window.Api = { request, login, logout, me, requireRole };
})();
