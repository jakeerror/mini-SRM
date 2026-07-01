import { apiFetch } from "./client";
import type {
  Material,
  NewRequestItem,
  PurchaseOrder,
  PurchaseRequest,
  RequestStatus,
  Supplier,
  TokenResponse,
  User,
} from "./types";

// --- Auth ---
export const authApi = {
  login: (email: string, password: string) =>
    apiFetch<TokenResponse>("/auth/login", {
      method: "POST",
      body: { email, password },
      auth: false,
    }),
  me: () => apiFetch<User>("/auth/me"),
};

// --- Materials ---
export const materialsApi = {
  list: (params: { category?: string; q?: string } = {}) =>
    apiFetch<Material[]>(`/materials${buildQuery(params)}`),
  create: (body: Omit<Material, "id">) =>
    apiFetch<Material>("/materials", { method: "POST", body }),
};

// --- Suppliers ---
export const suppliersApi = {
  list: (params: { q?: string } = {}) =>
    apiFetch<Supplier[]>(`/suppliers${buildQuery(params)}`),
  create: (body: Omit<Supplier, "id">) =>
    apiFetch<Supplier>("/suppliers", { method: "POST", body }),
};

// --- Requests ---
export interface TransitionPayload {
  action: string;
  supplier_id?: number;
  rejection_reason?: string;
}

export const requestsApi = {
  list: (params: { status?: RequestStatus | ""; q?: string } = {}) =>
    apiFetch<PurchaseRequest[]>(`/requests${buildQuery(params)}`),
  get: (id: number) => apiFetch<PurchaseRequest>(`/requests/${id}`),
  create: (body: { comment?: string; items: NewRequestItem[] }) =>
    apiFetch<PurchaseRequest>("/requests", { method: "POST", body }),
  remove: (id: number) =>
    apiFetch<void>(`/requests/${id}`, { method: "DELETE" }),
  transition: (id: number, payload: TransitionPayload) =>
    apiFetch<PurchaseRequest>(`/requests/${id}/transition`, {
      method: "POST",
      body: payload,
    }),
};

// --- Orders ---
export const ordersApi = {
  list: () => apiFetch<PurchaseOrder[]>("/orders"),
};

function buildQuery(params: Record<string, string | undefined>): string {
  const entries = Object.entries(params).filter(
    ([, v]) => v !== undefined && v !== "",
  ) as [string, string][];
  if (entries.length === 0) return "";
  return "?" + new URLSearchParams(entries).toString();
}
