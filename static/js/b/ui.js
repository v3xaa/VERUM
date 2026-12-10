function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function clear(node) {
  while (node.firstChild) node.removeChild(node.firstChild);
}

async function verumRequest(method, url, body, auth) {
  if (window.Api && typeof Api.request === "function") {
    const result = await Api.request(method, url, body, { auth: Boolean(auth) });
    if (result && typeof result.json === "function") {
      if (!result.ok) {
        const error = new Error("request failed");
        error.status = result.status;
        error.data = await result.json().catch(() => null);
        throw error;
      }
      return result.json();
    }
    return result;
  }

  const options = { method, headers: { Accept: "application/json" } };
  if (body !== undefined && body !== null) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const response = await fetch(url, options);
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = new Error("request failed");
    error.status = response.status;
    error.data = data;
    throw error;
  }
  return data;
}

function showError(node, error) {
  clear(node);
  const detail = error && error.data && error.data.detail;
  node.append(el("p", detail || "Не вдалося завантажити дані.", "muted"));
}
