const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(error.detail || "Request failed");
  }

  return response.json();
}

export const api = {
  accounts: () => request("/accounts"),
  instruments: () => request("/instruments"),
  orders: () => request("/orders"),
  trades: () => request("/trades"),
  events: () => request("/events"),
  portfolio: (accountId) => request(`/portfolio/${accountId}`),
  depth: (symbol) => request(`/market-depth/${symbol}`),
  submitOrder: (payload) =>
    request("/orders", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  cancelOrder: (orderId) => request(`/orders/${orderId}/cancel`, { method: "POST" }),
};

