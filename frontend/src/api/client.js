const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export function getStoredToken() {
  return localStorage.getItem("pt_token");
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem("pt_token", token);
  } else {
    localStorage.removeItem("pt_token");
  }
}

async function request(path, options = {}) {
  const token = getStoredToken();
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {})
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers
  });

  if (response.status === 204) {
    return null;
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message =
      data?.error?.message || data?.detail || `Request failed (${response.status})`;
    throw new Error(message);
  }
  return data;
}

export const api = {
  register: (payload) =>
    request("/api/auth/register", { method: "POST", body: JSON.stringify(payload) }),
  login: (payload) =>
    request("/api/auth/login", { method: "POST", body: JSON.stringify(payload) }),
  me: () => request("/api/auth/me"),
  listPortfolios: () => request("/api/portfolios"),
  createPortfolio: (payload) =>
    request("/api/portfolios", { method: "POST", body: JSON.stringify(payload) }),
  getPortfolioValuation: (id) => request(`/api/portfolios/${id}`),
  deletePortfolio: (id) => request(`/api/portfolios/${id}`, { method: "DELETE" }),
  listTransactions: (id) => request(`/api/portfolios/${id}/transactions`),
  createTransaction: (id, payload) =>
    request(`/api/portfolios/${id}/transactions`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  getMarketPrice: (symbol) =>
    request(`/api/market/price/${encodeURIComponent(symbol.trim().toUpperCase())}`)
};
