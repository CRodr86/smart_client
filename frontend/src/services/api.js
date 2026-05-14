import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://localhost:5000",
  headers: { "Content-Type": "application/json" },
});

// Attach JWT token to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("sfp_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Redirect to login on 401
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem("sfp_token");
      localStorage.removeItem("sfp_user");
      window.location.href = "/login";
    }
    return Promise.reject(err);
  }
);

// ── Auth ──────────────────────────────────────────────────────────────────────

export const registerUser = (data) => api.post("/api/auth/register", data);
export const loginUser = (data) => api.post("/api/auth/login", data);

// ── Wallet ────────────────────────────────────────────────────────────────────

export const getBalances = () => api.get("/api/wallet/balances");
export const getTransactions = () => api.get("/api/wallet/transactions");
export const getProfile = () => api.get("/api/wallet/me");
export const syncPending = () => api.post("/api/wallet/sync-pending");
export const syncTransaction = (id) =>
  api.post(`/api/wallet/transactions/${id}/sync`);

// ── Pay-in ────────────────────────────────────────────────────────────────────

export const createCheckout = (data) => api.post("/api/payin/checkout", data);

// ── Pay-out ───────────────────────────────────────────────────────────────────

export const requestPayout = (data) => api.post("/api/payout/", data);

export default api;
